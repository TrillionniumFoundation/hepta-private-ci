use super::*;
use crate::cell_head_dual_update::material as row_material;
use crate::cell_head_training::CellHeadTrainingAuthorizationReadbackV1 as Observation;
use crate::cell_head_training::tests::support::Temp;
use codex_hepta_types::Generation;
use serde::Deserialize;
use serde::Serialize;
use std::path::PathBuf;

pub(super) fn owners(f: &numerical::Fixture) -> TestResult<CellHeadDualTrainingOwnerBindingV1> {
    let mut sources = Vec::new();
    for (index, group) in f.groups.iter().enumerate() {
        let context =
            row_material::context(&group.supervision, &f.binding, &f.data.scope, &f.parent)?;
        let rows = [
            (CellHeadSourceGrantRowKindV1::Training, &group.training_rows),
            (
                CellHeadSourceGrantRowKindV1::Retention,
                &group.retention_rows,
            ),
        ]
        .into_iter()
        .flat_map(|(kind, rows)| {
            rows.iter().map(move |row| CellHeadSourceGrantRowV1 {
                kind,
                row_id: *row,
                context_digest: context,
            })
        })
        .collect();
        sources.push(CellHeadSourceGrantBindingV1 {
            owner_id: StableId::new(format!("dual-original-source:{index}"))?,
            authorization_id: StableId::new(format!("dual-original-grant:{index}"))?,
            frozen_frontier: Digest32::of_bytes(
                format!("dual-original-frontier:{index}").as_bytes(),
            ),
            rows,
        });
    }
    Ok(CellHeadDualTrainingOwnerBindingV1 {
        budget: CellHeadDualTrainingBudgetV1 {
            maximum_material_bytes: 1_048_576,
            maximum_frame_payload_bytes: 16 * 1_048_576,
        },
        training_owner_id: StableId::new("dual-original-training-owner")?,
        attempt_id: StableId::new("attempt:dual-strict-test")?,
        sources,
        update_owner_id: StableId::new("dual-original-model-owner")?,
        update_authorization_id: StableId::new("dual-original-model-grant")?,
    }
    .canonicalize()?)
}
pub(super) fn witness(
    temp: &Temp,
    owners: &CellHeadDualTrainingOwnerBindingV1,
) -> TestResult<FileAnchorWitnessStore> {
    Ok(FileAnchorWitnessStore::open(
        temp.file("dual-witness")?,
        JournalScope {
            scope_digest: Digest32::of_bytes(&codec::owners_bytes(owners)?),
            objective_digest: Digest32::of_bytes(b"dual-original-fixture-attempt"),
        },
        Generation::new(1)?,
        /*max_records*/ 2,
    )?)
}
pub(super) fn open(
    temp: &Temp,
    owners: CellHeadDualTrainingOwnerBindingV1,
) -> TestResult<CellHeadDualTrainingJournalV1<FileAnchorWitnessStore>> {
    Ok(CellHeadDualTrainingJournalV1::open(
        temp.file("dual-training")?,
        witness(temp, &owners)?,
        owners,
    )?)
}
#[derive(Clone, Copy, Debug)]
pub(super) enum Mode {
    Active,
    ChangeAt {
        round: usize,
        index: usize,
        revision: u64,
    },
    EntryClosed,
    ExitRevokes,
}
#[derive(Serialize, Deserialize)]
struct Policy {
    complete_use: [u8; 32],
    owners: [u8; 32],
    revision: u64,
}

/// A dependency-injected file policy fixture for journal semantics. It is not
/// the production Memory/AuthorityLease adapter; D3/D4 test those separately.
pub(super) struct Authority {
    root: PathBuf,
    pub round: usize,
    pub reads: [u32; 3],
    pub entries: u32,
    pub mode: Mode,
}
impl Authority {
    pub fn install(temp: &Temp, preview: &CellHeadDualTrainingPreviewV1) -> TestResult<Self> {
        let policy = Policy {
            complete_use: preview.digest().into_array(),
            owners: Digest32::of_bytes(&codec::owners_bytes(preview.owners())?).into_array(),
            revision: 1,
        };
        for index in 0..3 {
            temp.write(
                &format!("dual-policy-{index}"),
                &serde_json::to_vec(&policy)?,
            )?;
        }
        Ok(Self {
            root: temp.0.clone(),
            round: 0,
            reads: [0; 3],
            entries: 0,
            mode: Mode::Active,
        })
    }
    pub fn change(&self, index: usize, revision: u64) -> Result<(), E> {
        let path = self.root.join(format!("dual-policy-{index}"));
        let mut policy: Policy =
            serde_json::from_slice(&std::fs::read(&path).map_err(|_| E::AuthorizationUnavailable)?)
                .map_err(|_| E::AuthorizationUnavailable)?;
        policy.revision = revision;
        std::fs::write(
            path,
            serde_json::to_vec(&policy).map_err(|_| E::AuthorizationUnavailable)?,
        )
        .map_err(|_| E::AuthorizationUnavailable)
    }
    fn observe(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
        index: usize,
    ) -> Result<Observation, E> {
        self.reads[index] += 1;
        let bytes = std::fs::read(self.root.join(format!("dual-policy-{index}")))
            .map_err(|_| E::AuthorizationUnavailable)?;
        let policy: Policy =
            serde_json::from_slice(&bytes).map_err(|_| E::AuthorizationUnavailable)?;
        if policy.revision == 0 {
            return Err(if index < 2 {
                E::SourceUseDenied
            } else {
                E::ModelUpdateDenied
            });
        }
        if policy.complete_use != usage.digest().into_array()
            || policy.owners
                != Digest32::of_bytes(&codec::owners_bytes(usage.owners())?).into_array()
        {
            return Err(E::AuthorizationChanged);
        }
        let (owner, authorization, frontier) = if index < 2 {
            let source = &usage.owners().sources[index];
            (
                source.owner_id.clone(),
                source.authorization_id.clone(),
                source.frozen_frontier,
            )
        } else {
            (
                usage.owners().update_owner_id.clone(),
                usage.owners().update_authorization_id.clone(),
                Digest32::of_bytes(b"dual-model-current"),
            )
        };
        Ok(Observation {
            owner_id: owner,
            authorization_id: authorization,
            revision: policy.revision,
            current_frontier: frontier,
            use_digest: usage.digest(),
            authorization_digest: Digest32::of_parts(&[
                b"dual-fixture-observed-grant-v1",
                &(index as u64).to_be_bytes(),
                &policy.complete_use,
                &policy.owners,
                &policy.revision.to_be_bytes(),
            ]),
        })
    }
}
impl CellHeadDualTrainingCurrentGuardV1 for Authority {
    fn observe_all(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
    ) -> CellHeadDualTrainingCurrentObservationsV1 {
        self.round += 1;
        let change = match self.mode {
            Mode::ChangeAt {
                round,
                index,
                revision,
            } if round == self.round => self.change(index, revision),
            Mode::Active | Mode::ChangeAt { .. } | Mode::EntryClosed | Mode::ExitRevokes => Ok(()),
        };
        let sources = (0..2).map(|index| self.observe(usage, index)).collect();
        let model_update = self.observe(usage, 2);
        let model_update = change.and(model_update);
        CellHeadDualTrainingCurrentObservationsV1 {
            sources,
            model_update,
        }
    }
}
impl CellHeadDualTrainingAuthorizationOwnerV1 for Authority {
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadDualTrainingUseV1<'_>,
        consume: impl FnOnce(Observation, &mut dyn CellHeadDualTrainingCurrentGuardV1) -> T,
    ) -> Result<T, E> {
        let observed = self.observe(usage, 2)?;
        if matches!(self.mode, Mode::EntryClosed) {
            return Err(E::ModelUpdateDenied);
        }
        self.entries += 1;
        let value = consume(observed, self);
        if matches!(self.mode, Mode::ExitRevokes) {
            self.change(/*index*/ 2, /*revision*/ 0)?;
            self.observe(usage, 2)?;
        }
        Ok(value)
    }
}
#[derive(Clone, Copy)]
pub(super) enum WitnessFault {
    BeforeOutcomeAck,
    AfterOutcomeAck,
}
pub(super) struct FaultWitness {
    pub inner: FileAnchorWitnessStore,
    pub fault: WitnessFault,
}
impl AnchorWitnessStore for FaultWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }
    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if next.sequence == 2 && matches!(self.fault, WitnessFault::BeforeOutcomeAck) {
            return Err(WitnessStoreError::Indeterminate);
        }
        self.inner.compare_and_swap(expected, next)?;
        if next.sequence == 2 && matches!(self.fault, WitnessFault::AfterOutcomeAck) {
            return Err(WitnessStoreError::Indeterminate);
        }
        Ok(())
    }
}
