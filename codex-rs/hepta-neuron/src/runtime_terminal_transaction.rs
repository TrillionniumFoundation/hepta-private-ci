//! Complete post-journal terminal publication for the opt-in calibrated owner.
//! Default publication and its measurement cut remain in runtime_transaction.

use super::super::PendingWitness;
use super::super::transaction::PreparedOutput;
use super::super::transaction::PreparedPublication;
use super::validate_terminal_output;
use crate::AnchorWitnessStore;
use crate::JournalAnchor;
use crate::NeuronRuntimeConfigV1;
use crate::NeuronRuntimeError;
use crate::NeuronRuntimeOutputV1;
use crate::NeuronTerminalStoreErrorV1;
use crate::SparseJournal;
use crate::terminal_store::NeuronTerminalRecordV1;
use crate::terminal_store::NeuronTerminalStore;

pub(in crate::runtime) fn publish_terminal<W: AnchorWitnessStore>(
    config: &NeuronRuntimeConfigV1,
    journal: &mut SparseJournal,
    witness: &mut W,
    pending: &mut Option<PendingWitness>,
    terminals: &mut NeuronTerminalStore,
    prepared: PreparedPublication<NeuronRuntimeOutputV1>,
) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
    let receipt = journal.commit(prepared.input.checkpoint_digest, &prepared.tick)?;
    let mut output = prepared.output;
    // Same immutable cut as default: through journal commit, before terminal I/O
    // and witness CAS. End-to-end transport latency is a separate observation.
    let elapsed = u64::try_from(prepared.started.elapsed().as_micros()).unwrap_or(u64::MAX);
    output.add_publication_micros(elapsed, prepared.p99_latency_micros);
    let next = JournalAnchor {
        sequence: prepared.input.logical_sequence,
        checkpoint_digest: receipt.checkpoint_after,
    };
    let record = NeuronTerminalRecordV1 {
        tick_id: prepared.input.tick_id.clone(),
        input: prepared.input,
        input_digest: prepared.input_digest,
        expected: prepared.expected_anchor,
        next,
        sparse_tick: prepared.tick,
        output: output.clone(),
    };
    let validation = journal
        .current()
        .map_err(NeuronRuntimeError::from)
        .and_then(|checkpoint| {
            let checkpoint = checkpoint.ok_or(NeuronTerminalStoreErrorV1::Corrupt)?;
            validate_terminal_output(config, &record, checkpoint, &receipt)
        });
    if validation.is_err() {
        terminals.poison();
        return Err(NeuronRuntimeError::TerminalAfterCommit {
            anchor: next,
            error: NeuronTerminalStoreErrorV1::Corrupt,
        });
    }
    if let Err(error) = terminals.append_after_commit(record) {
        return Err(NeuronRuntimeError::TerminalAfterCommit {
            anchor: next,
            error,
        });
    }
    if let Err(error) = witness.compare_and_swap(prepared.expected_anchor, next) {
        *pending = Some(PendingWitness {
            input_digest: prepared.input_digest,
            expected: prepared.expected_anchor,
            next,
            output,
        });
        return Err(NeuronRuntimeError::WitnessAfterCommit {
            anchor: next,
            error,
        });
    }
    Ok(output)
}
