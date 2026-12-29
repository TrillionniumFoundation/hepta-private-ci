//! Research storage profile for the sibling temporal_trace_v2 kernel.
//!
//! HTP2 stores both bounded Q24 channels as signed i32. Every i128 state
//! coordinate and the canonical HTR2 checkpoint identity survive exactly.
//! The profile and effective weights are bound by a new configuration, so
//! old owner definitions, receipts and CJ03 files remain on their old path.
//! The read-only transfer helper never installs or publishes a checkpoint.

use codex_hepta_types::Digest32;

use crate::CellCheckpointV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellExecutionError::IncompatibleBundle;
use crate::CellExecutionError::StateTransitionRejected;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::CellOwnerSnapshotV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_kernel::sealed;
use crate::temporal_trace_v2::TemporalTraceCheckpointV2;
use crate::temporal_trace_v2::TemporalTraceConfigV2;

const HEADER: usize = 5 + 7 * 32 + 3 * 8;
const PROFILE: usize = 32;
const MAGIC: &[u8; 4] = b"HTP2";

/// Reservation is for encoded checkpoint bytes only. Storage, memory and
/// inference receipt charges continue to have their own independent limits.
pub fn required_bytes(width: usize) -> Option<usize> {
    if !(1..=256).contains(&width) {
        return None;
    }
    Some(HEADER + PROFILE + 24 * width + 32)
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PackedTraceConfig {
    pub trace: TemporalTraceConfigV2,
    pub weights_digest: Digest32,
}

/// The owner retains the actual packed wire. Digest and sequence are cached
/// metadata, both present on the wire and checked during reconstruction.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PackedTraceCheckpoint {
    wire: Box<[u8]>,
    canonical: Digest32,
    sequence: u64,
}

impl PackedTraceCheckpoint {
    pub fn encoded(&self) -> &[u8] {
        &self.wire
    }
}

impl sealed::Checkpoint for PackedTraceCheckpoint {}

impl CellCheckpointV1 for PackedTraceCheckpoint {
    fn digest(&self) -> Digest32 {
        self.canonical
    }

    fn sequence(&self) -> u64 {
        self.sequence
    }

    fn bounded_encoded_bytes(&self) -> usize {
        self.wire.len()
    }
}

impl PackedTraceConfig {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if self.weights_digest.is_zero() {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut profile = b"hepta.cell.temporal-trace.htp2.config.v1".to_vec();
        profile.extend_from_slice(self.trace.digest()?.as_array());
        profile.extend_from_slice(self.weights_digest.as_array());
        Ok(Digest32::of_bytes(&profile))
    }

    fn pack(
        &self,
        state: &TemporalTraceCheckpointV2,
    ) -> Result<PackedTraceCheckpoint, CellExecutionError> {
        let width = self.trace.width;
        let size = required_bytes(width).ok_or(IncompatibleBundle)?;
        let raw = state.encode();
        if raw.len() != HEADER + 32 * width + 32
            || &raw[..4] != b"HTR2"
            || &raw[5..37] != self.trace.digest()?.as_array()
        {
            return Err(IncompatibleBundle);
        }
        let mut bytes = Vec::with_capacity(size);
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(self.digest()?.as_array());
        bytes.extend_from_slice(&raw[4..HEADER]);
        let tail = HEADER + 16 * width;
        for word in raw[HEADER..tail].chunks_exact(8) {
            let n = i64::from_be_bytes(word.try_into().map_err(|_| StateTransitionRejected)?);
            let small = i32::try_from(n).map_err(|_| StateTransitionRejected)?;
            bytes.extend_from_slice(&small.to_be_bytes());
        }
        bytes.extend_from_slice(&raw[tail..]);
        if bytes.len() != size {
            return Err(StateTransitionRejected);
        }
        Ok(PackedTraceCheckpoint {
            wire: bytes.into_boxed_slice(),
            canonical: state.digest(),
            sequence: state.sequence(),
        })
    }

    fn expand(
        &self,
        bytes: &[u8],
        expected: Digest32,
    ) -> Result<TemporalTraceCheckpointV2, CellExecutionError> {
        let width = self.trace.width;
        if Some(bytes.len()) != required_bytes(width)
            || &bytes[..4] != MAGIC
            || &bytes[4..36] != self.digest()?.as_array()
        {
            return Err(IncompatibleBundle);
        }
        let mut raw = Vec::with_capacity(HEADER + 32 * width + 32);
        raw.extend_from_slice(b"HTR2");
        raw.extend_from_slice(&bytes[36..HEADER + PROFILE]);
        let tail = HEADER + PROFILE + 8 * width;
        for word in bytes[HEADER + PROFILE..tail].chunks_exact(4) {
            let n = i32::from_be_bytes(word.try_into().map_err(|_| StateTransitionRejected)?);
            raw.extend_from_slice(&i64::from(n).to_be_bytes());
        }
        raw.extend_from_slice(&bytes[tail..]);
        self.trace.restore(&raw, expected)
    }

    pub fn restore(
        &self,
        bytes: &[u8],
        expected: Digest32,
    ) -> Result<PackedTraceCheckpoint, CellExecutionError> {
        let decoded = self.expand(bytes, expected)?;
        let checkpoint = self.pack(&decoded)?;
        if checkpoint.encoded() != bytes {
            return Err(StateTransitionRejected);
        }
        Ok(checkpoint)
    }

    pub fn unpack(
        &self,
        state: &PackedTraceCheckpoint,
    ) -> Result<TemporalTraceCheckpointV2, CellExecutionError> {
        let decoded = self.expand(state.encoded(), state.digest())?;
        if decoded.sequence() != state.sequence() {
            return Err(StateTransitionRejected);
        }
        Ok(decoded)
    }

    /// Source is assumed to be a checked owner snapshot. Returning None
    /// means keep the old owner and checkpoint. No model, generation, rule,
    /// width or weights conversion is implemented here. The original budget
    /// remains an upper bound even if the destination offers more space.
    pub fn stage(
        &self,
        source: &CellDefinitionV1<TemporalTraceConfigV2>,
        snapshot: &CellOwnerSnapshotV1<TemporalTraceConfigV2>,
        available_bytes: u64,
    ) -> Result<Option<PackedTraceCheckpoint>, CellExecutionError> {
        let cap = available_bytes.min(source.runtime.resource_envelope.checkpoint_bytes);
        let Some(size) = required_bytes(self.trace.width) else {
            return Ok(None);
        };
        if size as u64 > cap || source.native != self.trace
            || source.runtime.weights_digest != self.weights_digest
        {
            return Ok(None);
        }
        if source.semantic_digest()? != snapshot.definition_digest
            || source.cell_id != snapshot.scope.cell_id
        {
            return Err(IncompatibleBundle);
        }
        let Some(original) = snapshot.checkpoint.as_ref() else {
            return Ok(None);
        };
        let raw = original.encode();
        if raw.len() < HEADER
            || &raw[69..101] != snapshot.scope.digest().as_array()
            || &raw[133..165] != source.bundle_digest.as_array()
        {
            return Err(IncompatibleBundle);
        }
        let candidate = self.pack(original)?;
        if self.unpack(&candidate)?.encode() != raw {
            return Err(StateTransitionRejected);
        }
        Ok(Some(candidate))
    }
}

impl sealed::Kernel for PackedTraceConfig {}

impl CellKernelV1 for PackedTraceConfig {
    type Checkpoint = PackedTraceCheckpoint;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        if runtime.weights_digest != self.weights_digest {
            return Err(IncompatibleBundle);
        }
        runtime
            .validate_kernel_binding(
                self.trace.generation,
                self.trace.model_digest,
                self.trace.normalization_digest,
                Ok(self.digest()?),
                self.trace.width,
            )
            .map_err(|_| CellExecutionError::InvalidDefinition)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        let prior = previous.map(|p| self.unpack(p)).transpose()?;
        self.trace.validate_frontier(frontier, prior.as_ref())
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
        let prior = previous.map(|p| self.unpack(p)).transpose()?;
        let (state, signal) = self.trace.step(input, prior.as_ref())?;
        Ok((self.pack(&state)?, signal))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cell_test_support::checked;
    use crate::cell_test_support::d;
    use crate::cell_test_support::definition;
    use crate::cell_test_support::id;
    use crate::cell_test_support::input;
    use crate::cell_test_support::scope;
    use crate::temporal_trace_v2::TraceRuleV2;
    use crate::*;
    use codex_hepta_infer_core::NeuronFeatureObservationV1;
    use codex_hepta_infer_core::NeuronFeatureReceiptV1;
    use codex_hepta_infer_core::NeuronFeatureRequestV1;
    use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
    use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
    use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
    use codex_hepta_types::AuthorityPosture;
    use codex_hepta_types::Generation;
    use std::fs;
    use std::fs::OpenOptions;

    const Q: i64 = 1 << 24;
    const RULES: [TraceRuleV2; 2] = [TraceRuleV2::Truncate37, TraceRuleV2::NearestEven48];

    fn source(rule: TraceRuleV2, width: usize) -> CellDefinitionV1<TemporalTraceConfigV2> {
        let base = definition();
        let native = TemporalTraceConfigV2 {
            model_digest: base.native.model_digest,
            normalization_digest: base.native.normalization_digest,
            generation: base.native.generation,
            width,
            time_constant_micros: 10,
            rule,
        };
        let mut runtime = base.runtime;
        runtime.native_config_digest = checked(native.digest());
        runtime.state_width = width;
        assert_eq!(runtime.resource_envelope.checkpoint_bytes, 8192);
        CellDefinitionV1 {
            cell_id: base.cell_id,
            bundle_digest: d("trace-test-bundle"),
            state_schema_digest: d("htr2-test-schema"),
            runtime,
            native,
            candidates: base.candidates,
            max_input_bytes: base.max_input_bytes,
            max_queue_age_micros: base.max_queue_age_micros,
            max_resident_bytes: base.max_resident_bytes,
        }
    }

    fn packed(source: &CellDefinitionV1<TemporalTraceConfigV2>) -> CellDefinitionV1<PackedTraceConfig> {
        let mut runtime = source.runtime.clone();
        let native = PackedTraceConfig {
            trace: source.native.clone(),
            weights_digest: runtime.weights_digest,
        };
        runtime.native_config_digest = checked(native.digest());
        CellDefinitionV1 {
            cell_id: source.cell_id.clone(),
            bundle_digest: d("packed-trace-test-bundle"),
            state_schema_digest: d("htp2-test-schema"),
            runtime,
            native,
            candidates: source.candidates.clone(),
            max_input_bytes: source.max_input_bytes,
            max_queue_age_micros: source.max_queue_age_micros,
            max_resident_bytes: source.max_resident_bytes,
        }
    }

    struct Encoder;

    impl<K: CellKernelV1> CellInputEncoderV1<K> for Encoder {
        fn encode(
            &self,
            request: &CellEncodingRequestV1<'_, K>,
        ) -> Result<CellEncodedInputV1, CellExecutionError> {
            Ok(CellEncodedInputV1 {
                encoder_digest: request.encoder_digest,
                feature_vector_q24: vec![Q, Q / 2],
                consumed_bytes: request.observation.len(),
                truncated_bytes: 0,
            })
        }
    }

    // A synthetic, deterministic pair of observations with both Q24 endpoints.
    // Exactly 32 positive coordinates keep the original calibration in range.
    #[derive(Default)]
    struct Control {
        calls: usize,
    }

    impl NeuronInferenceControlPort for Control {
        fn execute_feature(
            &mut self,
            request: &NeuronFeatureRequestV1,
        ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
            assert_eq!(request.weights_digest, d("weights"));
            assert_eq!(request.head_digest, d("head"));
            let mut drive = vec![0; request.expected_output_width as usize];
            drive[..32].fill(Q);
            drive[0] += self.calls as i64;
            drive[31] = 8 * Q;
            drive[32] = -8 * Q;
            self.calls += 1;
            build_neuron_feature_receipt_v1(
                request,
                NeuronModelRuntimeTupleV1 {
                    model_id: request.model_id.clone(),
                    model_manifest_digest: d("manifest"),
                    weights_digest: request.weights_digest,
                    tokenizer_digest: d("tokenizer"),
                    preprocessor_digest: d("preprocessor"),
                    quantization_digest: d("quantization"),
                    runtime_digest: d("runtime"),
                    device_digest: d("device"),
                },
                NeuronFeatureObservationV1 {
                    encoder_digest: request.encoder_digest,
                    head_digest: request.head_digest,
                    prediction_q24: drive.clone(),
                    drive_q24: drive,
                    queue_age_micros: 3,
                    latency_micros: 20,
                    observed_memory_bytes: 4096,
                    transient_allocation_bytes: 4096,
                    status: NeuronFeatureTerminalStatusV1::Succeeded,
                },
            )
            .map_err(|_| NeuronModelError::Rejected)
        }
    }

    fn memory<K: CellKernelV1>(spec: &CellDefinitionV1<K>) -> CellPartitionOwnerV1<K> {
        let mut owner = checked(CellPartitionOwnerV1::new(1, 4));
        checked(owner.admit(scope("run1"), spec, d("frontier"), 1));
        owner
    }

    fn transact<K: CellKernelV1>(
        spec: &CellDefinitionV1<K>,
        owner: &mut impl CellStateOwnerV1<K>,
        model: &mut Control,
        index: u64,
    ) -> CellDecisionReceiptV1 {
        let time = 10 * index;
        let mut request = input("run1");
        request.operation_id = id(if index == 1 { "first" } else { "second" });
        request.monotonic_micros = time;
        let prepared = checked(prepare_cell_step(spec, owner, &Encoder, request, time));
        let inferred = checked(infer_cell(prepared, owner, model, time + 1));
        let proposal = checked(decide_cell(inferred, time + 2));
        let receipt = checked(commit_cell_step(owner, proposal, time + 3));
        assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
        assert!(!receipt.deadline_exceeded);
        assert_eq!(receipt.confidence_ppm, 1_000_000);
        assert_eq!(receipt.ood_ppm, 0);
        receipt
    }

    #[test]
    fn full_width_owner_decisions() {
        for rule in RULES {
            for width in [247, 248, 256] {
                let ordinary = source(rule, width);
                let compact = packed(&ordinary);
                assert_eq!(compact.runtime.weights_digest, ordinary.runtime.weights_digest);
                assert_eq!(compact.runtime.calibration, ordinary.runtime.calibration);
                assert_eq!(compact.runtime.resource_envelope, ordinary.runtime.resource_envelope);
                assert_ne!(checked(compact.semantic_digest()), checked(ordinary.semantic_digest()));
                let mut old_owner = memory(&ordinary);
                let mut new_owner = memory(&compact);
                let mut old_control = Control::default();
                let mut new_control = Control::default();
                for index in 1..=2 {
                    let a = transact(&ordinary, &mut old_owner, &mut old_control, index);
                    let b = transact(&compact, &mut new_owner, &mut new_control, index);
                    assert_eq!(a.representation, b.representation);
                    assert_eq!(a.model_output_digest, b.model_output_digest);
                    assert_eq!(a.cost.checkpoint_bytes, (285 + 32 * width) as u64);
                    assert_eq!(b.cost.checkpoint_bytes, (317 + 24 * width) as u64);
                    assert_eq!(a.selected_candidate, id(if width == 247 { "a" } else { "abstain" }));
                    assert_eq!(b.selected_candidate, id("a"));
                    let old = checked(old_owner.snapshot(&scope("run1")));
                    let new = checked(new_owner.snapshot(&scope("run1")));
                    assert_eq!(old.revision, index);
                    assert_eq!(new.revision, index);
                    let wide = checked(old.checkpoint.ok_or("wide"));
                    let concise = checked(new.checkpoint.ok_or("packed"));
                    assert_eq!(wide.digest(), a.checkpoint_after);
                    assert_eq!(concise.digest(), b.checkpoint_after);
                    assert_eq!(concise.encoded().len() as u64, b.cost.checkpoint_bytes);
                    let decoded = checked(compact.native.unpack(&concise));
                    assert_eq!(wide.scaled(), decoded.scaled());
                    assert_eq!(wide.trace_q24(), decoded.trace_q24());
                }
                assert_eq!(old_control.calls, 2);
                assert_eq!(new_control.calls, 2);
            }
        }
    }

    #[test]
    fn lossless_transfer_keeps_source() {
        for rule in RULES {
            let original = source(rule, 256);
            let candidate = packed(&original);
            let config = &candidate.native;
            let mut owner = memory(&original);
            let mut control = Control::default();
            transact(&original, &mut owner, &mut control, 1);
            let last = transact(&original, &mut owner, &mut control, 2);
            let snapshot = checked(owner.snapshot(&scope("run1")));
            let old = checked(snapshot.checkpoint.as_ref().ok_or("source"));
            let mut too_wide = config.clone();
            too_wide.trace.width = 257;
            assert_eq!(checked(too_wide.stage(&original, &snapshot, 8192)), None);
            assert_eq!(checked(config.stage(&original, &snapshot, 6460)), None);
            assert_eq!(checked(owner.snapshot(&scope("run1"))), snapshot);
            let staged = checked(checked(config.stage(&original, &snapshot, 6461)).ok_or("stage"));
            assert_eq!(staged.digest(), last.checkpoint_after);
            assert_eq!(staged.sequence(), 2);
            assert_eq!(staged.encoded().len(), 6461);
            let restored = checked(config.restore(staged.encoded(), last.checkpoint_after));
            assert_eq!(restored, staged);
            assert_eq!(checked(config.unpack(&restored)).encode(), old.encode());
            let next = CellKernelTickV1 {
                scope_digest: snapshot.scope.digest(),
                objective_digest: input("run1").objective_digest,
                body_digest: original.bundle_digest,
                ndu_digest: d("ndu"),
                input_digest: d("third-frame"),
                sequence: 3,
                monotonic_micros: 31,
                drive_q24: vec![-8 * Q; 256],
                prediction_q24: vec![8 * Q; 256],
            };
            let (before, signal) = checked(original.native.step(&next, Some(old)));
            let (after, observed) = checked(config.step(&next, Some(&restored)));
            assert_eq!(signal, observed);
            assert_eq!(before.encode(), checked(config.unpack(&after)).encode());
            assert_eq!(before.digest(), after.digest());
            assert_eq!(checked(owner.snapshot(&scope("run1"))), snapshot);
            assert_eq!(control.calls, 2);
        }
    }

    #[test]
    fn new_journal_reopens_without_model() {
        let path = std::env::temp_dir().join(format!("hepta-htp2-{}", std::process::id()));
        checked(fs::create_dir(&path));
        let spec = packed(&source(TraceRuleV2::NearestEven48, 256));
        let file = |name: &str| {
            checked(
                OpenOptions::new()
                    .read(true)
                    .write(true)
                    .create(true)
                    .truncate(false)
                    .open(path.join(name)),
            )
        };
        let open = || {
            let witness = checked(FileAnchorWitnessStore::open(
                file("witness"),
                JournalScope {
                    scope_digest: d("htp2-owner-journal"),
                    objective_digest: d("htp2-journal-owner"),
                },
                checked(Generation::new(1)),
                64,
            ));
            checked(CellOwnerJournalV1::open(
                file("journal"),
                witness,
                vec![CellJournalPartitionV1 {
                    scope: scope("run1"),
                    definition: spec.clone(),
                    source_frontier: d("frontier"),
                    writer_epoch: 1,
                }],
                64,
            ))
        };
        let mut model = Control::default();
        let mut journal = open();
        for index in 1..=2 {
            let receipt = transact(&spec, &mut journal, &mut model, index);
            assert_eq!(receipt.cost.checkpoint_bytes, 6461);
            assert_eq!(receipt.selected_candidate, id("a"));
            let live = checked(journal.snapshot(&scope("run1")));
            drop(journal);
            journal = open();
            let replayed = checked(journal.snapshot(&scope("run1")));
            assert_eq!(replayed, live);
            let checkpoint = checked(replayed.checkpoint.ok_or("checkpoint"));
            assert_eq!(checkpoint.sequence(), index);
            assert_eq!(checkpoint.digest(), receipt.checkpoint_after);
            assert_eq!(
                checked(journal.lookup(
                    &scope("run1"),
                    &receipt.operation_id,
                    receipt.semantic_request_digest,
                )),
                Some(receipt)
            );
            assert_eq!(model.calls, index as usize);
        }
        drop(journal);
        checked(fs::remove_file(path.join("journal")));
        checked(fs::remove_file(path.join("witness")));
        checked(fs::remove_dir(&path));
    }
}
