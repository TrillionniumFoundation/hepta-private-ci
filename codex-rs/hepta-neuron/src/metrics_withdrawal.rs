//! A distinct withdrawal frame in the existing scope/generation metrics journal.
//! A successfully synced disposition preserves the original numerical terminal.
//! It does not publish a checkpoint or confer permission for another dispatch.
use super::*;
use codex_hepta_types::StableId;

pub(super) const BODY_LEN: usize = 336;
const DOMAIN: &[u8] = b"hepta.neuron.metrics.withdrawn-terminal.v2\0";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NeuronWithdrawnTerminalV1 {
    pub request_key: Digest32,
    pub input_digest: Digest32,
    pub plan_digest: Digest32,
    pub execution_digest: Digest32,
    pub terminal_sequence: u64,
    pub terminal_head: Digest32,
    pub manifest_digest: Digest32,
    pub dataset_digest: Digest32,
    pub withdrawal_event: Digest32,
    pub withdrawal_frontier: Digest32,
}

impl NeuronWithdrawnTerminalV1 {
    /// Bind the stable ID and its actual canonical input across scheduling reservations.
    pub fn request_key(
        scope: Digest32,
        generation: Generation,
        request: &StableId,
        input: Digest32,
    ) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.neuron.withdrawn-request.v2\0",
            scope.as_array(),
            &generation.get().to_be_bytes(),
            input.as_array(),
            request.as_str().as_bytes(),
        ])
    }
    fn validate(&self, plans: &BTreeMap<Digest32, PlanRecord>) -> Result<(), NeuronMetricsErrorV1> {
        if [
            self.request_key,
            self.input_digest,
            self.plan_digest,
            self.execution_digest,
            self.terminal_head,
            self.manifest_digest,
            self.dataset_digest,
            self.withdrawal_event,
            self.withdrawal_frontier,
        ]
        .iter()
        .any(|digest| digest.is_zero())
            || self.terminal_sequence == 0
            || plans.get(&self.plan_digest)
                != Some(&PlanRecord::Complete {
                    execution: self.execution_digest,
                    sequence: self.terminal_sequence,
                    head: self.terminal_head,
                })
        {
            return Err(NeuronMetricsErrorV1::InvalidEvent);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RecordedNeuronWithdrawalV1 {
    event: NeuronWithdrawnTerminalV1,
    sequence: u64,
    chain_digest: Digest32,
}
impl RecordedNeuronWithdrawalV1 {
    pub fn event(&self) -> &NeuronWithdrawnTerminalV1 {
        &self.event
    }
    pub fn sequence(&self) -> u64 {
        self.sequence
    }
    pub fn chain_digest(&self) -> Digest32 {
        self.chain_digest
    }
}

fn body(e: &NeuronWithdrawnTerminalV1, sequence: u64, previous: Digest32) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(BODY_LEN);
    bytes.extend_from_slice(&sequence.to_be_bytes());
    for value in [previous, e.request_key, e.plan_digest, e.execution_digest] {
        bytes.extend_from_slice(value.as_array());
    }
    bytes.extend_from_slice(&e.terminal_sequence.to_be_bytes());
    for value in [
        e.terminal_head,
        e.manifest_digest,
        e.dataset_digest,
        e.withdrawal_event,
        e.withdrawal_frontier,
        e.input_digest,
    ] {
        bytes.extend_from_slice(value.as_array());
    }
    bytes
}

pub(super) fn recover(
    frame: &[u8],
    prior_sequence: u64,
    prior: Digest32,
    plans: &BTreeMap<Digest32, PlanRecord>,
    retired: &BTreeMap<Digest32, RecordedNeuronWithdrawalV1>,
) -> Result<RecordedNeuronWithdrawalV1, NeuronMetricsErrorV1> {
    let bad = NeuronMetricsErrorV1::Corrupt;
    if frame.len() != BODY_LEN + 32 {
        return Err(bad);
    }
    let d = |start| -> Result<Digest32, NeuronMetricsErrorV1> {
        Ok(Digest32::from_array(
            frame[start..start + 32].try_into().map_err(|_| bad)?,
        ))
    };
    let seq = |start| -> Result<u64, NeuronMetricsErrorV1> {
        Ok(u64::from_be_bytes(
            frame[start..start + 8].try_into().map_err(|_| bad)?,
        ))
    };
    let sequence = seq(/*start*/ 0)?;
    let checksum = Digest32::of_parts(&[DOMAIN, &frame[..BODY_LEN]]);
    let event = NeuronWithdrawnTerminalV1 {
        request_key: d(/*start*/ 40)?,
        plan_digest: d(/*start*/ 72)?,
        execution_digest: d(/*start*/ 104)?,
        terminal_sequence: seq(/*start*/ 136)?,
        terminal_head: d(/*start*/ 144)?,
        manifest_digest: d(/*start*/ 176)?,
        dataset_digest: d(/*start*/ 208)?,
        withdrawal_event: d(/*start*/ 240)?,
        withdrawal_frontier: d(/*start*/ 272)?,
        input_digest: d(/*start*/ 304)?,
    };
    if sequence != prior_sequence.checked_add(1).ok_or(bad)?
        || d(/*start*/ 8)? != prior
        || checksum != d(BODY_LEN)?
        || retired.contains_key(&event.request_key)
    {
        return Err(bad);
    }
    event.validate(plans).map_err(|_| bad)?;
    Ok(RecordedNeuronWithdrawalV1 {
        event,
        sequence,
        chain_digest: checksum,
    })
}

/// A read-only index rebuilt from the original WAL or updated after a sync.
#[derive(Clone)]
pub struct NeuronRetiredRequestViewV1 {
    scope: Digest32,
    generation: Generation,
    index: std::sync::Arc<std::sync::RwLock<BTreeMap<Digest32, RecordedNeuronWithdrawalV1>>>,
}
impl NeuronRetiredRequestViewV1 {
    pub fn request_retired(
        &self,
        request: &StableId,
        input: Digest32,
    ) -> Result<bool, NeuronMetricsErrorV1> {
        let key =
            NeuronWithdrawnTerminalV1::request_key(self.scope, self.generation, request, input);
        Ok(self
            .index
            .try_read()
            .map_err(|_| NeuronMetricsErrorV1::Busy)?
            .contains_key(&key))
    }
    pub fn contains(
        &self,
        record: &RecordedNeuronWithdrawalV1,
    ) -> Result<bool, NeuronMetricsErrorV1> {
        Ok(self
            .index
            .try_read()
            .map_err(|_| NeuronMetricsErrorV1::Busy)?
            .get(&record.event.request_key)
            == Some(record))
    }
    pub fn belongs_to(&self, writer: &NeuronMetricsGroupCommitWriterV1) -> bool {
        std::sync::Arc::ptr_eq(&self.index, &writer.retired)
    }
}
impl NeuronMetricsGroupCommitWriterV1 {
    pub fn retired_requests(&self) -> NeuronRetiredRequestViewV1 {
        NeuronRetiredRequestViewV1 {
            scope: self.scope_digest,
            generation: self.generation,
            index: std::sync::Arc::clone(&self.retired),
        }
    }
    /// The owning host supplies its observed withdrawal facts. This writer
    /// verifies the exact original terminal and syncs only the disposition.
    pub fn record_withdrawn_terminal(
        &mut self,
        event: NeuronWithdrawnTerminalV1,
    ) -> Result<RecordedNeuronWithdrawalV1, NeuronMetricsErrorV1> {
        if self.poisoned {
            return Err(NeuronMetricsErrorV1::Poisoned);
        }
        event.validate(&self.plans)?;
        let mut retired = self
            .retired
            .try_write()
            .map_err(|_| NeuronMetricsErrorV1::Busy)?;
        if let Some(prior) = retired.get(&event.request_key) {
            return if prior.event == event {
                Ok(*prior)
            } else {
                Err(NeuronMetricsErrorV1::DuplicatePlan)
            };
        }
        let sequence = self
            .sequence
            .checked_add(1)
            .ok_or(NeuronMetricsErrorV1::Capacity)?;
        let bytes = body(&event, sequence, self.head);
        if bytes.len() != BODY_LEN {
            return Err(NeuronMetricsErrorV1::InvalidEvent);
        }
        let end = self
            .length
            .checked_add(4 + BODY_LEN + 32)
            .filter(|end| *end <= MAX_LEDGER_BYTES)
            .ok_or(NeuronMetricsErrorV1::Capacity)?;
        let checksum = Digest32::of_parts(&[DOMAIN, &bytes]);
        let mut frame = Vec::with_capacity(4 + BODY_LEN + 32);
        frame.extend_from_slice(&(BODY_LEN as u32).to_be_bytes());
        frame.extend_from_slice(&bytes);
        frame.extend_from_slice(checksum.as_array());
        let synced = (|| -> std::io::Result<()> {
            if self.file.metadata()?.len() != self.length as u64 {
                return Err(std::io::Error::other("metrics length drift"));
            }
            self.file.write_all(&frame)?;
            self.file.sync_data()
        })();
        if synced.is_err() {
            self.poisoned = true;
            return Err(NeuronMetricsErrorV1::Poisoned);
        }
        let record = RecordedNeuronWithdrawalV1 {
            event,
            sequence,
            chain_digest: checksum,
        };
        self.head = checksum;
        self.sequence = sequence;
        self.length = end;
        retired.insert(event.request_key, record);
        Ok(record)
    }
}
