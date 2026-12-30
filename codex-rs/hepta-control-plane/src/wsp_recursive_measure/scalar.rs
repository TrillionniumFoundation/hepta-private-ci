//! Actual Rust scalar reference, exact HIA wire codec, and retained pair evidence.
//! Native execution belongs to the supplied host-owned port; reference bytes
//! are never evidence that this port or an HIA artifact was executed.
use super::binding::put_digest;
use super::binding::require_digest;
use super::owner::ResolvedRecursiveContextV1;
use super::types::HIA_RECURSIVE_INPUT_MAGIC_V1;
use super::types::HIA_RECURSIVE_OUTPUT_MAGIC_V1;
use super::types::MAX_RECURSIVE_EVENTS_PER_PATH_V1;
use super::types::PreparedRecursiveMeasureV1;
use super::types::RecursiveExecutionPolicyV1;
use super::types::RecursiveHiaKernelV1;
use super::types::RecursiveHiaTargetV1;
use super::types::RecursiveMeasureErrorV1;
use codex_hepta_ndu::RecursiveUtilityPath;
use codex_hepta_ndu::evaluate_recursive_utility;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

/// Canonical input identity only; not a scalar validity or owner proof.
/// Reference evaluation separately invokes the existing full path validator.
pub fn recursive_path_input_digest_v1(
    path: &RecursiveUtilityPath,
) -> Result<Digest32, RecursiveMeasureErrorV1> {
    if path.events.is_empty() || path.events.len() > MAX_RECURSIVE_EVENTS_PER_PATH_V1 {
        return Err(RecursiveMeasureErrorV1::LimitExceeded("path events"));
    }
    let mut bytes = b"hepta.wsp.recursive-path-input.v1\0".to_vec();
    for digest in [
        path.objective_digest,
        path.episode_digest,
        path.coefficient_digest,
        path.units_digest,
        path.terminal_outcome_digest,
    ] {
        put_digest(&mut bytes, digest);
    }
    for value in [path.terminal, path.lower, path.upper] {
        bytes.extend_from_slice(&value.raw().to_be_bytes());
    }
    bytes.extend_from_slice(&(path.events.len() as u64).to_be_bytes());
    for event in &path.events {
        bytes.extend_from_slice(&event.sequence.to_be_bytes());
        put_digest(&mut bytes, event.event_digest);
        put_digest(&mut bytes, event.preference_digest);
        bytes.extend_from_slice(&event.instant.raw().to_be_bytes());
        bytes.extend_from_slice(&event.discount.raw().to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HiaRecursiveRequestV1 {
    kernel: RecursiveHiaKernelV1,
    input: Vec<u8>,
    initial_output: Vec<u8>,
    request_digest: Digest32,
}
impl HiaRecursiveRequestV1 {
    pub fn input(&self) -> &[u8] {
        &self.input
    }
    pub fn initial_output(&self) -> &[u8] {
        &self.initial_output
    }
    pub fn output_length(&self) -> usize {
        self.initial_output.len()
    }
    pub const fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
    pub const fn entrypoint(&self) -> &'static str {
        self.kernel.entrypoint()
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursiveScalarReferenceV1 {
    pub(super) input_digest: Digest32,
    pub(super) ndu_receipt_digest: Digest32,
    pub(super) values: Vec<FixedQ32>,
    pub(super) projection_count: u32,
    pub(super) request: HiaRecursiveRequestV1,
    pub(super) expected_output: Vec<u8>,
}
impl RecursiveScalarReferenceV1 {
    pub const fn input_digest(&self) -> Digest32 {
        self.input_digest
    }
    pub const fn ndu_receipt_digest(&self) -> Digest32 {
        self.ndu_receipt_digest
    }
    pub fn values(&self) -> &[FixedQ32] {
        &self.values
    }
    pub const fn projection_count(&self) -> u32 {
        self.projection_count
    }
    pub fn hia_request(&self) -> &HiaRecursiveRequestV1 {
        &self.request
    }
    /// Reference bytes, never evidence that native execution occurred.
    pub fn expected_output(&self) -> &[u8] {
        &self.expected_output
    }
}

/// Existing scalar Rust kernel only: no neural network, DP, solver, experiment
/// window, or external execution occurs in this function.
pub fn reference_recursive_scalar_v1(
    path: &RecursiveUtilityPath,
) -> Result<RecursiveScalarReferenceV1, RecursiveMeasureErrorV1> {
    reference_scalar_for_kernel(path, RecursiveHiaKernelV1::FullPathQ32V1)
}

/// Separate acyclic n=1 qualification. It cannot represent a long native path.
pub fn reference_recursive_single_step_v1(
    path: &RecursiveUtilityPath,
) -> Result<RecursiveScalarReferenceV1, RecursiveMeasureErrorV1> {
    if path.events.len() != 1 {
        return Err(RecursiveMeasureErrorV1::LimitExceeded(
            "single-step horizon",
        ));
    }
    reference_scalar_for_kernel(path, RecursiveHiaKernelV1::SingleStepQ32V1)
}

fn reference_scalar_for_kernel(
    path: &RecursiveUtilityPath,
    kernel: RecursiveHiaKernelV1,
) -> Result<RecursiveScalarReferenceV1, RecursiveMeasureErrorV1> {
    let receipt = evaluate_recursive_utility(path).map_err(RecursiveMeasureErrorV1::ScalarPath)?;
    let n = path.events.len();
    let mut input = Vec::with_capacity(64 + 24 * n);
    input.extend_from_slice(&HIA_RECURSIVE_INPUT_MAGIC_V1);
    for value in [
        1_u64,
        n as u64,
        path.lower.raw() as u64,
        path.upper.raw() as u64,
        path.terminal.raw() as u64,
        0,
        0,
    ] {
        input.extend_from_slice(&value.to_le_bytes());
    }
    for event in &path.events {
        for value in [
            event.sequence,
            event.instant.raw() as u64,
            event.discount.raw() as u64,
        ] {
            input.extend_from_slice(&value.to_le_bytes());
        }
    }
    let mut expected_output = Vec::with_capacity(64 + 8 * (n + 1));
    expected_output.extend_from_slice(&HIA_RECURSIVE_OUTPUT_MAGIC_V1);
    for value in [
        1_u64,
        n as u64,
        u64::from(receipt.projection_count),
        0,
        0,
        0,
        0,
    ] {
        expected_output.extend_from_slice(&value.to_le_bytes());
    }
    for value in &receipt.values {
        expected_output.extend_from_slice(&value.raw().to_le_bytes());
    }
    let initial_output = vec![0xa5; expected_output.len()];
    let mut request_bytes = b"hepta.wsp.hia-recursive-request.v1\0".to_vec();
    request_bytes.extend_from_slice(kernel.entrypoint().as_bytes());
    request_bytes.push(0);
    request_bytes.extend_from_slice(&(input.len() as u64).to_be_bytes());
    request_bytes.extend_from_slice(&input);
    request_bytes.extend_from_slice(&(initial_output.len() as u64).to_be_bytes());
    request_bytes.extend_from_slice(&initial_output);
    Ok(RecursiveScalarReferenceV1 {
        input_digest: recursive_path_input_digest_v1(path)?,
        ndu_receipt_digest: receipt.evidence_digest,
        values: receipt.values,
        projection_count: receipt.projection_count,
        request: HiaRecursiveRequestV1 {
            kernel,
            input,
            initial_output,
            request_digest: Digest32::of_bytes(&request_bytes),
        },
        expected_output,
    })
}

/// Existing ABI: failure 1..6 must preserve the full output preimage.
/// This check does not authenticate an owner or the fact of native execution.
pub fn check_hia_recursive_numeric_output_v1(
    reference: &RecursiveScalarReferenceV1,
    status: u32,
    output: &[u8],
) -> Result<(), RecursiveMeasureErrorV1> {
    if output.len() != reference.request.initial_output.len() || status > 6 {
        return Err(RecursiveMeasureErrorV1::InvalidHiaBytes);
    }
    if status != 0 {
        if output != reference.request.initial_output.as_slice() {
            return Err(RecursiveMeasureErrorV1::InvalidHiaBytes);
        }
        return Err(RecursiveMeasureErrorV1::HiaStatus(status));
    }
    if output != reference.expected_output.as_slice() {
        return Err(RecursiveMeasureErrorV1::HiaOutputMismatch);
    }
    Ok(())
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HiaRecursiveObservationV1 {
    pub target: RecursiveHiaTargetV1,
    pub request_digest: Digest32,
    pub execution_receipt_digest: Digest32,
    pub status: u32,
    pub output: Vec<u8>,
}

/// Actual HIA execution belongs to the host-owned implementation. A mock
/// establishes only a scalar contract test and must be labelled accordingly.
pub trait RecursiveHiaOwnerPortV1 {
    fn execute_recursive_scalar(
        &mut self,
        request: &HiaRecursiveRequestV1,
    ) -> Result<HiaRecursiveObservationV1, RecursiveMeasureErrorV1>;
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursivePathPairInputV1 {
    pub root_id: StableId,
    pub path_pair_id: StableId,
    pub baseline: RecursiveUtilityPath,
    pub candidate: RecursiveUtilityPath,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RecursivePairReceiptV1 {
    pub(super) binding_digest: Digest32,
    pub(super) root_index: usize,
    pub(super) pair_index: usize,
    pub(super) mass: u64,
    pub(super) baseline: RecursiveScalarReferenceV1,
    pub(super) candidate: RecursiveScalarReferenceV1,
    pub(super) owner_context_receipt: Option<Digest32>,
    pub(super) hia_observations: Option<[HiaRecursiveObservationV1; 2]>,
    pub(super) receipt_digest: Digest32,
}
impl RecursivePairReceiptV1 {
    pub fn baseline(&self) -> &RecursiveScalarReferenceV1 {
        &self.baseline
    }
    pub fn candidate(&self) -> &RecursiveScalarReferenceV1 {
        &self.candidate
    }
    pub const fn receipt_digest(&self) -> Digest32 {
        self.receipt_digest
    }
    pub fn hia_observations(&self) -> Option<&[HiaRecursiveObservationV1; 2]> {
        self.hia_observations.as_ref()
    }
}
pub(super) fn pair_digest(value: &RecursivePairReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.wsp.recursive-pair.v1\0".to_vec();
    put_digest(&mut bytes, value.binding_digest);
    bytes.extend_from_slice(&(value.root_index as u64).to_be_bytes());
    bytes.extend_from_slice(&(value.pair_index as u64).to_be_bytes());
    bytes.extend_from_slice(&value.mass.to_be_bytes());
    for reference in [&value.baseline, &value.candidate] {
        put_digest(&mut bytes, reference.input_digest);
        put_digest(&mut bytes, reference.ndu_receipt_digest);
        put_digest(&mut bytes, reference.request.request_digest);
        put_digest(&mut bytes, Digest32::of_bytes(&reference.expected_output));
    }
    match (&value.owner_context_receipt, &value.hia_observations) {
        (Some(context), Some(observations)) => {
            bytes.push(1);
            put_digest(&mut bytes, *context);
            for observation in observations {
                put_digest(&mut bytes, observation.request_digest);
                put_digest(&mut bytes, observation.execution_receipt_digest);
                bytes.extend_from_slice(&observation.status.to_be_bytes());
                put_digest(&mut bytes, Digest32::of_bytes(&observation.output));
            }
        }
        _ => bytes.push(0),
    }
    Digest32::of_bytes(&bytes)
}

/// Only precommitted path inputs are evaluated. Different event lengths are
/// allowed; shared pair mass binds a coupling, not identical realized histories.
pub fn evaluate_recursive_path_pair_reference_v1(
    prepared: &PreparedRecursiveMeasureV1,
    input: &RecursivePathPairInputV1,
) -> Result<RecursivePairReceiptV1, RecursiveMeasureErrorV1> {
    let root_index = prepared
        .spec
        .roots
        .binary_search_by(|root| root.root_id.cmp(&input.root_id))
        .map_err(|_| RecursiveMeasureErrorV1::UnknownRoot)?;
    let root = &prepared.spec.roots[root_index];
    let pair_index = root
        .path_pairs
        .binary_search_by(|pair| pair.path_pair_id.cmp(&input.path_pair_id))
        .map_err(|_| RecursiveMeasureErrorV1::UnknownPathPair)?;
    let expected = &root.path_pairs[pair_index];
    let context = &prepared.spec.context;
    for (path, digest, count) in [
        (
            &input.baseline,
            expected.baseline_input_digest,
            expected.baseline_event_count,
        ),
        (
            &input.candidate,
            expected.candidate_input_digest,
            expected.candidate_event_count,
        ),
    ] {
        if path.objective_digest != context.objective_digest
            || path.coefficient_digest != context.coefficient_digest
            || path.units_digest != context.units_digest
            || path.lower != context.lower
            || path.upper != context.upper
            || path.events.len() != usize::from(count)
            || recursive_path_input_digest_v1(path)? != digest
        {
            return Err(RecursiveMeasureErrorV1::BindingMismatch);
        }
    }
    let single_step = prepared.spec.execution_policy
        == RecursiveExecutionPolicyV1::RequireHiaOwnerPortAgreement
        && context
            .hia_target
            .as_ref()
            .is_some_and(|target| target.kernel == RecursiveHiaKernelV1::SingleStepQ32V1);
    let reference_path: fn(
        &RecursiveUtilityPath,
    ) -> Result<RecursiveScalarReferenceV1, RecursiveMeasureErrorV1> = if single_step {
        reference_recursive_single_step_v1
    } else {
        reference_recursive_scalar_v1
    };
    let mut receipt = RecursivePairReceiptV1 {
        binding_digest: prepared.binding_digest,
        root_index,
        pair_index,
        mass: expected.mass,
        baseline: reference_path(&input.baseline)?,
        candidate: reference_path(&input.candidate)?,
        owner_context_receipt: None,
        hia_observations: None,
        receipt_digest: Digest32::of_bytes(b"uninitialized recursive pair"),
    };
    receipt.receipt_digest = pair_digest(&receipt);
    Ok(receipt)
}

/// Registers byte-exact agreement reported by the HIA owner port. Digests
/// themselves do not prove the authenticity of an execution receipt.
pub fn bind_hia_recursive_pair_v1(
    prepared: &PreparedRecursiveMeasureV1,
    context: &ResolvedRecursiveContextV1,
    mut pair: RecursivePairReceiptV1,
    observations: [HiaRecursiveObservationV1; 2],
) -> Result<RecursivePairReceiptV1, RecursiveMeasureErrorV1> {
    if pair.binding_digest != prepared.binding_digest
        || context.binding_digest != prepared.binding_digest
        || prepared.spec.execution_policy
            != RecursiveExecutionPolicyV1::RequireHiaOwnerPortAgreement
        || pair.hia_observations.is_some()
    {
        return Err(RecursiveMeasureErrorV1::BindingMismatch);
    }
    let target = prepared
        .spec
        .context
        .hia_target
        .as_ref()
        .ok_or(RecursiveMeasureErrorV1::UnknownHiaOwner)?;
    for (reference, observation) in [&pair.baseline, &pair.candidate].iter().zip(&observations) {
        if &observation.target != target {
            return Err(RecursiveMeasureErrorV1::UnknownHiaOwner);
        }
        if observation.request_digest != reference.request.request_digest {
            return Err(RecursiveMeasureErrorV1::BindingMismatch);
        }
        require_digest(
            observation.execution_receipt_digest,
            "hia execution receipt",
        )?;
        check_hia_recursive_numeric_output_v1(reference, observation.status, &observation.output)?;
    }
    pair.owner_context_receipt = Some(context.receipt_digest);
    pair.hia_observations = Some(observations);
    pair.receipt_digest = pair_digest(&pair);
    Ok(pair)
}
