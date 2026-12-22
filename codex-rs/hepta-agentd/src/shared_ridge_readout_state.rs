//! Deterministic journal transitions and exact native output encoding.
use super::RidgeReadoutBindingV1;
use super::RidgeReadoutErrorV1 as Error;
use super::RidgeReadoutReceiptV1;
use super::RidgeReadoutRecordKindV1 as Kind;
use crate::shared_ridge_restore_codec::Reader;
use crate::shared_ridge_restore_codec::Wire;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::collections::BTreeMap;
use std::sync::Arc;

macro_rules! wire_struct {
    ($ty:ty { $($field:ident),+ $(,)? }) => {
        impl Wire for $ty {
            fn put(&self, bytes: &mut Vec<u8>) -> Result<(), crate::SharedRidgeRestoreErrorV1> {
                $(self.$field.put(bytes)?;)+ Ok(())
            }
            fn get(input: &mut Reader<'_>) -> Result<Self, crate::SharedRidgeRestoreErrorV1> {
                Ok(Self { $($field: Wire::get(input)?,)+ })
            }
        }
    };
}
wire_struct!(RidgeReadoutBindingV1 {
    slot_id,
    cell_id,
    artifact_id,
    manifest_digest,
    payload_digest,
    head_digest,
    exact_parent_digest,
    memory_owner_domain,
    original_objective_digest,
    running_g2_source_frontier,
    feature_width,
    action_width
});
impl RidgeReadoutBindingV1 {
    pub(super) fn digest(&self) -> Result<Digest32, Error> {
        let mut bytes = Vec::new();
        self.put(&mut bytes)?;
        Ok(Digest32::of_parts(&[
            b"hepta.ridge-readout.g2-binding.v1",
            &bytes,
        ]))
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Query {
    pub(super) operation_id: StableId,
    pub(super) request_id: StableId,
    pub(super) features: Vec<i64>,
}
wire_struct!(Query {
    operation_id,
    request_id,
    features
});
impl Query {
    pub(super) fn digest(&self) -> Result<Digest32, Error> {
        let mut bytes = Vec::new();
        self.put(&mut bytes)?;
        Ok(Digest32::of_parts(&[
            b"hepta.ridge-readout.request.v1",
            &bytes,
        ]))
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Output {
    cell_id: StableId,
    head_digest: Digest32,
    action_digest: Digest32,
    logits: Vec<i64>,
    value: i64,
    uncertainty: i64,
    abstain: u8,
}
wire_struct!(Output {
    cell_id,
    head_digest,
    action_digest,
    logits,
    value,
    uncertainty,
    abstain
});
impl From<CellHeadOutputV1> for Output {
    fn from(v: CellHeadOutputV1) -> Self {
        Self {
            cell_id: v.cell_id,
            head_digest: v.head_digest,
            action_digest: v.action_digest,
            logits: v.action_logits_q24.to_vec(),
            value: v.value_q24,
            uncertainty: v.uncertainty_q24,
            abstain: u8::from(v.abstain),
        }
    }
}
impl Output {
    pub(super) fn native(&self) -> CellHeadOutputV1 {
        CellHeadOutputV1 {
            cell_id: self.cell_id.clone(),
            head_digest: self.head_digest,
            action_digest: self.action_digest,
            action_logits_q24: Arc::from(self.logits.clone()),
            value_q24: self.value,
            uncertainty_q24: self.uncertainty,
            abstain: self.abstain == 1,
        }
    }
    fn validate(&self, binding: &RidgeReadoutBindingV1) -> Result<(), Error> {
        let limit = 8_i64 << 24;
        if self.cell_id != binding.cell_id
            || self.head_digest != binding.head_digest
            || self.action_digest.is_zero()
            || self.logits.len() != binding.action_width
            || self
                .logits
                .iter()
                .chain([&self.value, &self.uncertainty])
                .any(|v| !(-limit..=limit).contains(v))
            || self.uncertainty < 0
            || self.abstain > 1
        {
            return Err(Error::Binding("recorded output binding/range"));
        }
        Ok(())
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) enum Event {
    Bootstrap,
    EpochAdvance,
    Begin(Query),
    Complete(StableId, Output),
    Aborted(StableId),
}
impl Event {
    pub(super) fn put(&self, bytes: &mut Vec<u8>) -> Result<(), Error> {
        match self {
            Self::Bootstrap => 0_u8.put(bytes)?,
            Self::EpochAdvance => 1_u8.put(bytes)?,
            Self::Begin(q) => {
                2_u8.put(bytes)?;
                q.put(bytes)?;
            }
            Self::Complete(id, out) => {
                3_u8.put(bytes)?;
                id.put(bytes)?;
                out.put(bytes)?;
            }
            Self::Aborted(id) => {
                4_u8.put(bytes)?;
                id.put(bytes)?;
            }
        }
        Ok(())
    }
    pub(super) fn get(input: &mut Reader<'_>) -> Result<Self, Error> {
        Ok(match u8::get(input)? {
            0 => Self::Bootstrap,
            1 => Self::EpochAdvance,
            2 => Self::Begin(Query::get(input)?),
            3 => Self::Complete(StableId::get(input)?, Output::get(input)?),
            4 => Self::Aborted(StableId::get(input)?),
            _ => return Err(Error::Binding("journal event tag")),
        })
    }
}
#[derive(Clone)]
pub(super) struct Pending {
    pub(super) query: Query,
    pub(super) anchor: JournalAnchor,
}
#[derive(Clone)]
pub(super) struct Operation {
    pub(super) query: Query,
    pub(super) completion: Option<(Output, RidgeReadoutReceiptV1)>,
    pub(super) aborted: bool,
}
#[derive(Clone, Default)]
pub(super) struct State {
    pub(super) epoch: u64,
    pub(super) pending: Option<Pending>,
    pub(super) operations: BTreeMap<StableId, Operation>,
    pub(super) receipts: Vec<RidgeReadoutReceiptV1>,
}
impl State {
    pub(super) fn apply(
        &mut self,
        event: Event,
        epoch: u64,
        anchor: JournalAnchor,
        binding: &RidgeReadoutBindingV1,
    ) -> Result<(), Error> {
        let (kind, operation_id) = match &event {
            Event::Bootstrap => (Kind::Bootstrap, None),
            Event::EpochAdvance => (Kind::EpochAdvance, None),
            Event::Begin(q) => (Kind::Begin, Some(q.operation_id.clone())),
            Event::Complete(id, _) => (Kind::Complete, Some(id.clone())),
            Event::Aborted(id) => (Kind::Aborted, Some(id.clone())),
        };
        let receipt = RidgeReadoutReceiptV1 {
            sequence: anchor.sequence,
            checkpoint_digest: anchor.checkpoint_digest,
            epoch,
            operation_id,
            kind,
        };
        match event {
            Event::Bootstrap if self.epoch == 0 && epoch == 1 && anchor.sequence == 1 => {
                self.epoch = 1
            }
            Event::EpochAdvance
                if self.epoch > 0
                    && self.pending.is_none()
                    && self.epoch.checked_add(1) == Some(epoch) =>
            {
                self.epoch = epoch
            }
            Event::Begin(query)
                if self.epoch > 0
                    && epoch == self.epoch
                    && self.pending.is_none()
                    && query.features.len() == binding.feature_width
                    && !self.operations.contains_key(&query.operation_id) =>
            {
                self.operations.insert(
                    query.operation_id.clone(),
                    Operation {
                        query: query.clone(),
                        completion: None,
                        aborted: false,
                    },
                );
                self.pending = Some(Pending { query, anchor });
            }
            Event::Complete(id, output)
                if epoch == self.epoch
                    && self
                        .pending
                        .as_ref()
                        .is_some_and(|p| p.query.operation_id == id) =>
            {
                output.validate(binding)?;
                self.operations
                    .get_mut(&id)
                    .ok_or(Error::Binding("missing operation"))?
                    .completion = Some((output, receipt.clone()));
                self.pending = None;
            }
            Event::Aborted(id)
                if epoch == self.epoch
                    && self
                        .pending
                        .as_ref()
                        .is_some_and(|p| p.query.operation_id == id) =>
            {
                self.operations
                    .get_mut(&id)
                    .ok_or(Error::Binding("missing operation"))?
                    .aborted = true;
                self.pending = None;
            }
            _ => return Err(Error::Binding("journal transition")),
        }
        self.receipts.push(receipt);
        Ok(())
    }
}
