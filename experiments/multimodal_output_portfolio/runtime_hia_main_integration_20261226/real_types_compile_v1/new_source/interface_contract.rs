//! Descriptor and receipt fixtures only. No worker, model, filesystem resolver,
//! transport adapter, or execution authority is implemented by these tests.

use codex_hepta_ndu_research_bridge_proposal::research_contract::{
    ArtifactRef, ContractError, F64TensorRef, InitialMode, ModelVariant,
    ParameterRef, ResearchRequest, ResourceLimits,
};
use codex_hepta_ndu_research_bridge_proposal::{
    EnvelopeError, Invocation, PreparedRequest, ResultReferences,
    join_terminal_return, prepare,
};
use codex_hepta_types::{
    AuthorityPosture, Digest32, ExecutionContractError, ExecutionReceiptV1,
    ExecutionStatusV1, Generation, RecoveryDispositionV1, RuntimeReceiptV1,
    StableId, ToolOutcomeV1,
};

// Explicit public ABI fixture, independent of the proposal's private layout.
const BLOCKS: [(&str, &[u32]); 22] = [
    ("stem_w", &[4, 4, 768]), ("stem_b", &[4, 4]),
    ("fusion_w", &[5, 20]), ("fusion_b", &[5]),
    ("head_w0", &[16448, 16]), ("head_b0", &[16448]),
    ("head_w1", &[3072, 16]), ("head_b1", &[3072]),
    ("head_w2", &[16000, 16]), ("head_b2", &[16000]),
    ("head_w3", &[12288, 16]), ("head_b3", &[12288]),
    ("body", &[76]), ("adapter", &[8, 6]), ("driver_raw", &[2, 5]),
    ("actor_w", &[15, 3]), ("actor_b", &[3]),
    ("initial_gain", &[8, 49]), ("initial_bias", &[8, 49]),
    ("initial_mix", &[8]), ("readout_potentials", &[8, 8, 49]),
    ("readout_mix", &[8]),
];

fn id(s: &str) -> StableId { StableId::new(s).expect("literal stable ID") }
fn digest(s: &str) -> Digest32 { Digest32::of_bytes(s.as_bytes()) }
fn artifact(s: &str, bytes: u64) -> ArtifactRef {
    ArtifactRef { bytes, digest: digest(s) }
}
fn tensor(s: &str, shape: &[u32]) -> F64TensorRef {
    F64TensorRef {
        shape: shape.to_vec(),
        artifact: artifact(s, shape.iter().map(|x| u64::from(*x)).product::<u64>() * 8),
    }
}
fn request(variant: ModelVariant) -> ResearchRequest {
    let mut parameters: Vec<_> = BLOCKS.iter().map(|(name, shape)| ParameterRef {
        name: name.to_string(), tensor: tensor(name, shape),
    }).collect();
    if variant == ModelVariant::AdaptiveActor23 {
        parameters.push(ParameterRef {
            name: "actor_mass".into(), tensor: tensor("actor_mass", &[8, 3]),
        });
    }
    ResearchRequest {
        variant, initial_mode: InitialMode::TrainableMixture, batch: 2,
        source_manifest: digest("fixture-source"),
        environment_manifest: digest("fixture-environment"),
        numerical_profile: digest("fixture-profile"),
        prior_qualification: digest("fixture-qualification"),
        owner_identity: digest("fixture-owner"), encoder_model: digest("fixture-encoder"),
        encoder_environment: digest("fixture-encoder-environment"),
        encoder_return_and_conversion: digest("fixture-encoder-conversion"),
        visible_input_manifest: digest("fixture-visible"), parameters,
        visible_packets: (0..2).map(|row| std::array::from_fn(|m| {
            artifact(&format!("fixture-row-{row}-tiav-{m}"), 16)
        })).collect(),
        embedding: tensor("fixture-embedding", &[2, 4, 768]),
        missing: tensor("fixture-missing", &[2, 4]),
        kernel_weight: tensor("fixture-kernel-weight", &[15, 2]),
        kernel_bias: tensor("fixture-kernel-bias", &[2]),
        retained_leaf_diagnostic: artifact("fixture-leaf", 1024),
        qualification_initial_fee: tensor("fixture-initial-fee", &[2]),
        resources: ResourceLimits {
            wall_millis: 30_000, cpu_millis: 20_000,
            memory_bytes: 64 * 1024 * 1024, retained_bytes: 128 * 1024 * 1024,
        },
    }
}
fn invocation() -> Invocation {
    Invocation {
        operation_id: id("operation.fixture.1"), cell_id: id("cell.fixture.1"),
        organ_id: id("organ.fixture.1"), generation: Generation::new(1).expect("generation"),
        tool_id: id("tool.fixture.1"), idempotency_key: id("request.fixture.1"),
        host_scope: id("host.fixture.1"), payload_kind: id("payload.fixture.1"),
        deadline_ms: 123_456,
    }
}
fn prepared() -> PreparedRequest {
    prepare(&request(ModelVariant::Learned22), invocation()).expect("descriptor fixture")
}
fn receipt(p: &PreparedRequest, stdout: &[u8], stderr: &[u8]) -> RuntimeReceiptV1 {
    let tool_outcome = ToolOutcomeV1 {
        terminal_observed: true, exit_code: Some(0),
        stdout_digest: Some(Digest32::of_bytes(stdout)),
        stderr_digest: Some(Digest32::of_bytes(stderr)), retryable: false,
    };
    RuntimeReceiptV1 {
        execution: ExecutionReceiptV1 {
            operation_id: p.intent().cell.operation_id.clone(),
            intent_digest: p.intent().cell.intent_digest(),
            generation: p.intent().cell.generation,
            final_payload_digest: p.intent().cell.final_payload.clone(),
            outcome_digest: Some(tool_outcome.outcome_digest()),
            status: ExecutionStatusV1::Completed, recovery: RecoveryDispositionV1::None,
            authority: AuthorityPosture::DENY_ALL,
        },
        tool_outcome,
    }
}
fn references(p: &PreparedRequest) -> ResultReferences {
    ResultReferences {
        operation_id: p.intent().cell.operation_id.clone(),
        generation: p.intent().cell.generation, request_digest: p.request_digest(),
        source_after: artifact("fixture-source-after", 1),
        scientific_result: artifact("fixture-result", 1),
        return_index: artifact("fixture-return-index", 1),
        group_close: artifact("fixture-close", 1),
        readback_checkpoint: artifact("fixture-readback", 1),
        archive_receipt: artifact("fixture-archive", 1),
        normal_terminal: artifact("fixture-terminal", 1),
    }
}

#[test]
fn learned22_prepares_a_real_native_intent() {
    let r = request(ModelVariant::Learned22);
    assert_eq!(r.parameters.iter().map(|p| p.tensor.artifact.bytes / 8).sum::<u64>(), 829_263);
    let bytes = r.canonical_bytes().expect("canonical descriptor");
    let p = prepare(&r, invocation()).expect("native envelope");
    assert_eq!(p.request_digest(), Digest32::of_bytes(&bytes));
    assert_eq!(p.intent().arguments_digest, Digest32::of_bytes(p.payload()));
    assert_eq!(p.intent().cell.final_payload.digest, p.intent().arguments_digest);
    assert_eq!(p.intent().validate(), Ok(()));
    assert_eq!(p, prepare(&r, invocation()).expect("repeat descriptor only"));
    println!("fixture learned22 request={} payload={} descriptor_bytes={} envelope_bytes={}",
        p.request_digest(), p.intent().arguments_digest, bytes.len(), p.payload().len());
}

#[test]
fn actor23_is_an_explicit_distinct_descriptor_layout() {
    let r = request(ModelVariant::AdaptiveActor23);
    assert_eq!(r.parameters.len(), 23);
    assert_eq!(r.parameters.iter().map(|p| p.tensor.artifact.bytes / 8).sum::<u64>(), 829_287);
    let p = prepare(&r, invocation()).expect("actor descriptor only");
    assert_ne!(p.request_digest(), prepared().request_digest());
    assert_eq!(p.intent().validate(), Ok(()));
    let mut missing = r.clone(); missing.parameters.pop();
    assert_eq!(missing.canonical_bytes(), Err(ContractError::ParameterLayout));
}

#[test]
fn tensor_and_parameter_layout_drift_rejects() {
    let mut r = request(ModelVariant::Learned22);
    r.embedding.shape.swap(1, 2);
    assert_eq!(r.canonical_bytes(), Err(ContractError::Shape));
    let mut r = request(ModelVariant::Learned22);
    r.parameters[0].tensor.artifact.bytes -= 8;
    assert_eq!(r.canonical_bytes(), Err(ContractError::Shape));
    let mut r = request(ModelVariant::Learned22);
    r.parameters.swap(20, 21);
    assert_eq!(r.canonical_bytes(), Err(ContractError::ParameterLayout));
    let mut r = request(ModelVariant::Learned22);
    r.parameters[21].tensor.artifact.digest = Digest32::ZERO;
    assert_eq!(r.canonical_bytes(), Err(ContractError::Artifact));
}

#[test]
fn owner_input_order_initial_mode_and_parameter_identity_are_bound() {
    let base = request(ModelVariant::Learned22);
    let expected = base.canonical_bytes().expect("fixture");
    let mut changed = Vec::new();
    let mut r = base.clone(); r.owner_identity = digest("other-owner"); changed.push(r);
    let mut r = base.clone(); r.visible_packets[0].swap(0, 1); changed.push(r);
    let mut r = base.clone(); r.initial_mode = InitialMode::LegacyExact; changed.push(r);
    let mut r = base.clone(); r.parameters[21].tensor.artifact.digest = digest("other-words"); changed.push(r);
    let mut r = base; r.kernel_weight.artifact.digest = digest("other-kernel"); changed.push(r);
    for r in changed { assert_ne!(r.canonical_bytes().expect("changed descriptor"), expected); }
}

#[test]
fn outer_tool_route_and_operation_are_bound_in_exact_payload() {
    let r = request(ModelVariant::Learned22);
    let p = prepare(&r, invocation()).expect("fixture");
    let mut routes = Vec::new();
    let mut v = invocation(); v.tool_id = id("tool.fixture.2"); routes.push(v);
    let mut v = invocation(); v.host_scope = id("host.fixture.2"); routes.push(v);
    let mut v = invocation(); v.idempotency_key = id("request.fixture.2"); routes.push(v);
    let mut v = invocation(); v.operation_id = id("operation.fixture.2"); routes.push(v);
    for v in routes {
        let changed = prepare(&r, v).expect("changed route");
        assert_eq!(p.request_digest(), changed.request_digest());
        assert_ne!(p.payload(), changed.payload());
        assert_ne!(p.intent().cell.intent_digest(), changed.intent().cell.intent_digest());
    }
}

#[test]
fn unbounded_or_unidentified_requests_do_not_prepare() {
    let mut r = request(ModelVariant::Learned22); r.batch = 0;
    assert_eq!(r.canonical_bytes(), Err(ContractError::Batch));
    let mut r = request(ModelVariant::Learned22); r.resources.wall_millis = 900_001;
    assert_eq!(r.canonical_bytes(), Err(ContractError::ResourceBounds));
    let mut r = request(ModelVariant::Learned22); r.resources.cpu_millis = 30_001;
    assert_eq!(r.canonical_bytes(), Err(ContractError::ResourceBounds));
    let mut r = request(ModelVariant::Learned22); r.owner_identity = Digest32::ZERO;
    assert_eq!(r.canonical_bytes(), Err(ContractError::Identity));
    let mut v = invocation(); v.deadline_ms = 0;
    assert_eq!(prepare(&request(ModelVariant::Learned22), v), Err(EnvelopeError::Receipt));
}

#[test]
fn complete_bound_fixture_receipt_is_only_advisory() {
    let p = prepared(); let stdout = b"synthetic fixture, not a worker result\n"; let stderr = b"";
    let r = receipt(&p, stdout, stderr);
    assert_eq!(r.validate_against(p.intent()), Ok(()));
    let got = join_terminal_return(&p, r, stdout, stderr, references(&p)).expect("bound fixture");
    assert_eq!(got.authority, AuthorityPosture::DENY_ALL);
    assert!(!got.authority.grants_any());
    assert!(AuthorityPosture::try_from_wire_bytes(&[1]).is_err());
}

#[test]
fn receipt_identity_and_outcome_mismatch_are_rejected_by_real_types() {
    let p = prepared(); let base = receipt(&p, b"ok", b"");
    let mut r = base.clone(); r.execution.operation_id = id("operation.other");
    assert_eq!(join_terminal_return(&p, r, b"ok", b"", references(&p)),
        Err(EnvelopeError::Native(ExecutionContractError::ReceiptBindingMismatch)));
    let mut r = base.clone(); r.execution.generation = Generation::new(2).expect("generation");
    assert_eq!(join_terminal_return(&p, r, b"ok", b"", references(&p)),
        Err(EnvelopeError::Native(ExecutionContractError::ReceiptBindingMismatch)));
    let mut r = base; r.execution.outcome_digest = Some(digest("unrelated-outcome"));
    assert_eq!(join_terminal_return(&p, r, b"ok", b"", references(&p)),
        Err(EnvelopeError::Native(ExecutionContractError::OutcomeDigestMismatch)));
}

#[test]
fn incomplete_streams_or_non_success_terminal_do_not_join() {
    let p = prepared(); let base = receipt(&p, b"complete-stream", b"");
    assert_eq!(join_terminal_return(&p, base.clone(), b"complete", b"", references(&p)), Err(EnvelopeError::Streams));
    let mut r = base.clone(); r.execution.status = ExecutionStatusV1::Failed;
    assert_eq!(join_terminal_return(&p, r, b"complete-stream", b"", references(&p)), Err(EnvelopeError::Receipt));
    let mut r = base.clone(); r.execution.status = ExecutionStatusV1::Indeterminate;
    r.execution.recovery = RecoveryDispositionV1::ReconcileSameOperation;
    assert_eq!(join_terminal_return(&p, r, b"complete-stream", b"", references(&p)), Err(EnvelopeError::Receipt));
    let mut r = base; r.tool_outcome.exit_code = None;
    r.execution.outcome_digest = Some(r.tool_outcome.outcome_digest());
    assert_eq!(join_terminal_return(&p, r, b"complete-stream", b"", references(&p)), Err(EnvelopeError::Receipt));
    let large = vec![0_u8; 1024 * 1024 + 1]; let r = receipt(&p, &large, b"");
    assert_eq!(join_terminal_return(&p, r, &large, b"", references(&p)), Err(EnvelopeError::Receipt));
}

#[test]
fn result_artifact_descriptors_stay_bound_to_original_request() {
    let p = prepared(); let r = receipt(&p, b"ok", b"");
    let mut refs = references(&p); refs.request_digest = digest("another-request");
    assert_eq!(join_terminal_return(&p, r.clone(), b"ok", b"", refs), Err(EnvelopeError::ResultBinding));
    let mut refs = references(&p); refs.operation_id = id("operation.another");
    assert_eq!(join_terminal_return(&p, r.clone(), b"ok", b"", refs), Err(EnvelopeError::ResultBinding));
    let mut refs = references(&p); refs.group_close.bytes = 0;
    assert_eq!(join_terminal_return(&p, r, b"ok", b"", refs), Err(EnvelopeError::Contract(ContractError::Artifact)));
}
