//! Private, bounded file layout. This is separate from all existing signing
//! encodings: a digest of a bundle or partition cannot restore its typed fields.
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactStorageError as Error;
use crate::CellBundleComponentsV1;
use crate::CellCompatibilityBundleV1;
use crate::CellStatePartitionV1;
use crate::CellTrainingLineageV1;
use crate::IterationEnvelopeV1;
use crate::learning_iteration_types::*;

pub(super) const MAX_BYTES: usize = 64 * 1024;
// Seven stages plus the separately recorded local decision before Selection.
pub(super) const MAX_RECEIPTS: usize = 8;
const MAGIC: &[u8] = b"hepta.learning.iteration-file.v1\0";

type Result<T> = std::result::Result<T, Error>;

pub(super) fn encode(snapshot: &LearningIterationSnapshotV1, scope: Digest32) -> Result<Vec<u8>> {
    if snapshot.receipts.len() > MAX_RECEIPTS {
        return Err(Error::Capacity);
    }
    let mut bytes = MAGIC.to_vec();
    scope.put(&mut bytes);
    snapshot.request.put(&mut bytes);
    snapshot.owners.put(&mut bytes);
    bytes.push(u8::try_from(snapshot.receipts.len()).map_err(|_| Error::Capacity)?);
    for receipt in &snapshot.receipts {
        receipt.put(&mut bytes);
    }
    snapshot.head_digest.put(&mut bytes);
    if bytes.len() > MAX_BYTES {
        return Err(Error::Capacity);
    }
    Ok(bytes)
}

pub(super) fn decode(mut input: &[u8], scope: Digest32) -> Result<LearningIterationSnapshotV1> {
    if input.len() > MAX_BYTES || take(&mut input, MAGIC.len())? != MAGIC {
        return Err(Error::Corrupt);
    }
    if Digest32::get_field(&mut input)? != scope {
        return Err(Error::ScopeMismatch);
    }
    let request = LearningIterationRequestV1::get_field(&mut input)?;
    let owners = LearningIterationOwnersV1::get_field(&mut input)?;
    let count = usize::from(u8::get_field(&mut input)?);
    if count > MAX_RECEIPTS {
        return Err(Error::Capacity);
    }
    let mut receipts = Vec::with_capacity(count);
    for _ in 0..count {
        receipts.push(LearningIterationReceiptV1::get_field(&mut input)?);
    }
    let head_digest = Digest32::get_field(&mut input)?;
    if !input.is_empty() {
        return Err(Error::Corrupt);
    }
    Ok(LearningIterationSnapshotV1 {
        request,
        owners,
        receipts,
        head_digest,
    })
}

fn take<'a>(input: &mut &'a [u8], count: usize) -> Result<&'a [u8]> {
    let (value, tail) = input.split_at_checked(count).ok_or(Error::Corrupt)?;
    *input = tail;
    Ok(value)
}

trait Field: Sized {
    fn put(&self, out: &mut Vec<u8>);
    fn get_field(input: &mut &[u8]) -> Result<Self>;
}

macro_rules! integer {
    ($ty:ty) => {
        impl Field for $ty {
            fn put(&self, out: &mut Vec<u8>) {
                out.extend_from_slice(&self.to_be_bytes());
            }
            fn get_field(input: &mut &[u8]) -> Result<Self> {
                let bytes = take(input, size_of::<Self>())?;
                Ok(Self::from_be_bytes(
                    bytes.try_into().map_err(|_| Error::Corrupt)?,
                ))
            }
        }
    };
}
integer!(u8);
integer!(u16);
integer!(u32);
integer!(u64);

impl Field for Digest32 {
    fn put(&self, out: &mut Vec<u8>) {
        out.extend_from_slice(self.as_array());
    }
    fn get_field(input: &mut &[u8]) -> Result<Self> {
        Ok(Self::from_array(
            take(input, 32)?.try_into().map_err(|_| Error::Corrupt)?,
        ))
    }
}

impl Field for Generation {
    fn put(&self, out: &mut Vec<u8>) {
        self.get().put(out);
    }
    fn get_field(input: &mut &[u8]) -> Result<Self> {
        Self::new(u64::get_field(input)?).map_err(|_| Error::Corrupt)
    }
}

impl Field for StableId {
    fn put(&self, out: &mut Vec<u8>) {
        crate::cell_bundle::append_id(out, self);
    }
    fn get_field(input: &mut &[u8]) -> Result<Self> {
        let n = usize::try_from(u32::get_field(input)?).map_err(|_| Error::Corrupt)?;
        let value = std::str::from_utf8(take(input, n)?).map_err(|_| Error::Corrupt)?;
        Self::new(value).map_err(|_| Error::Corrupt)
    }
}

impl<T: Field> Field for Option<T> {
    fn put(&self, out: &mut Vec<u8>) {
        out.push(u8::from(self.is_some()));
        if let Some(value) = self {
            value.put(out);
        }
    }
    fn get_field(input: &mut &[u8]) -> Result<Self> {
        match u8::get_field(input)? {
            0 => Ok(None),
            1 => Ok(Some(T::get_field(input)?)),
            _ => Err(Error::Corrupt),
        }
    }
}

impl Field for Box<CellCompatibilityBundleV1> {
    fn put(&self, out: &mut Vec<u8>) {
        self.as_ref().put(out);
    }
    fn get_field(input: &mut &[u8]) -> Result<Self> {
        Ok(Self::new(CellCompatibilityBundleV1::get_field(input)?))
    }
}

// One field list for both directions. The exhaustive patterns make schema
// additions a compile-time decision rather than silently losing new data.
macro_rules! record {
    ($ty:ident { $($field:ident),+ $(,)? }) => {
        impl Field for $ty {
            fn put(&self, out: &mut Vec<u8>) {
                let Self { $($field),+ } = self;
                $($field.put(out);)+
            }
            fn get_field(input: &mut &[u8]) -> Result<Self> {
                Ok(Self { $($field: Field::get_field(input)?),+ })
            }
        }
    };
}

macro_rules! tagged {
    ($ty:ident { $($tag:literal => $case:ident $( { $($field:ident),+ $(,)? } )? $( ( $payload:ident ) )?),+ $(,)? }) => {
        impl Field for $ty {
            fn put(&self, out: &mut Vec<u8>) {
                match self {
                    $(Self::$case $( { $($field),+ } )? $( ( $payload ) )? => {
                        out.push($tag);
                        $($( $field.put(out); )+)?
                        $( $payload.put(out); )?
                    }),+
                }
            }
            fn get_field(input: &mut &[u8]) -> Result<Self> {
                match u8::get_field(input)? {
                    $($tag => {
                        $( let $payload = Field::get_field(input)?; )?
                        Ok(Self::$case $( { $($field: Field::get_field(input)?),+ } )? $( ( $payload ) )?)
                    },)+
                    _ => Err(Error::Corrupt),
                }
            }
        }
    };
}

record!(LearningIterationRequestV1 {
    operation_id,
    principal_id,
    agent_id,
    cell_id,
    source_run_id,
    completed_task_receipt,
    selected_artifact_digest,
    evaluation_profile,
    selected_bundle,
    envelope,
    budget,
});
record!(IterationEnvelopeV1 {
    envelope_id,
    base_commit,
    base_tree,
    objective_digest,
    grammar_digest,
    maximum_files,
    maximum_diff_bytes,
    maximum_candidates,
    maximum_parallel_sandboxes,
    expiry_unix_seconds,
});
record!(LearningIterationBudgetV1 {
    maximum_dataset_rows,
    maximum_dataset_bytes,
    maximum_training_steps,
    maximum_training_milliseconds,
    maximum_artifact_bytes,
});
record!(LearningIterationOwnersV1 {
    evidence_trust_digest,
    experience,
    dataset,
    trainer,
    evaluator,
    proposal,
    selector,
    next_use_observer,
});
record!(CellCompatibilityBundleV1 {
    artifact_id,
    generation,
    components,
    training_lineage,
    rollback_predecessor,
});
record!(CellBundleComponentsV1 {
    base,
    organ_adapter,
    cell_adapter,
    heads,
    composition,
    encoder,
    tokenizer,
    normalizer,
    calibration,
    numeric_profile,
    output_schema,
    state_schema,
    state_semantics,
});
record!(CellTrainingLineageV1 {
    source_bundle,
    dataset,
    update_rule,
    evaluation_profile,
});
record!(CellStatePartitionV1 {
    principal_id,
    agent_id,
    cell_id,
    run_id
});
record!(LearningIterationReceiptV1 {
    operation_id,
    predecessor,
    actor_id,
    evidence_digest,
    observed_unix_seconds,
    observation,
});
record!(LearningTrainingNoUpdateV2 {
    retained_bundle,
    dataset,
    update_rule,
    steps,
    milliseconds,
    reason,
});
record!(LearningLocalDecisionV2 {
    proposal_head,
    candidate_bundle,
    selected_bundle,
    policy_digest,
    reason_digest,
    disposition,
});
tagged!(LearningTrainingNoUpdateReasonV2 { 0 => QuantizedWeightsUnchanged });
tagged!(LearningLocalDispositionV2 { 0 => AdoptCandidate, 1 => DeferCandidate, 2 => RetainParent });
tagged!(LearningEvaluationDispositionV1 { 0 => Qualified, 1 => NoUpdate });
tagged!(LearningProposalDispositionV1 { 0 => UpdateCandidates, 1 => NoAdmissibleUpdate });
tagged!(LearningIterationObservationV1 {
    0 => Experience { episode_digest, completed_task_receipt },
    1 => Dataset { snapshot_digest, episode_digest, withdrawal_frontier, rows, bytes },
    2 => Training { candidate, steps, milliseconds, artifact_bytes },
    3 => Evaluation { candidate_bundle, evaluation_profile, disposition },
    4 => Proposal { candidate_bundle, proposal_id, composition_digest, disposition },
    5 => Selection { candidate_bundle, selection_digest },
    6 => NextUse {
        candidate_bundle, state_partition, checkpoint_digest, selection_digest,
        committed_step_receipt, state_cutover_receipt,
    },
    7 => RetainedModelNextUse {
        retained_bundle, state_partition, checkpoint_digest, selection_digest,
        committed_step_receipt, task_owner_publication,
    },
    8 => TrainingNoUpdateV2(outcome),
    9 => LocalDecisionV2(decision),
});
