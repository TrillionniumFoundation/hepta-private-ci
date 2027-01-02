//! Real local-model readback through the existing canonical runner.
//!
//! The HMCELL3 weights, calibration and six other owner profiles are explicit
//! qualification fixtures. These tests do not activate a production model,
//! issue CURRENT/FinalUse authority or establish a hosted tokenizer identity.

use super::*;

use codex_hepta_neuron::NeuronProtocolError;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use pretty_assertions::assert_eq;

#[path = "intelligence_memory_test_support.rs"]
mod support;
use support::CalibrationFixture;
use support::ModelFixture;
use support::deadline;
use support::memory_inputs;
use support::port_input;

pub(super) fn retain_memory_fixture_for_canonical_request(
    request: &CanonicalIntelligenceRunRequestV1,
    inputs: AgentdIntelligenceOwnerInputsV1,
) -> (AgentdIntelligenceMemoryInputsV1, Box<dyn Send>) {
    let ndu = inputs.neural_tick.ndu_digest;
    let (files, mut owner) = ModelFixture::create(request, CalibrationFixture::InDomain);
    let tick = files.input(request, ndu, /*sequence*/ 1, Digest32::ZERO);
    let output = owner
        .tick_for_canonical(request, tick)
        .expect("real original MemoryCell tick");
    let inputs = memory_inputs(
        inputs,
        owner.canonical_source(),
        output.tick.checkpoint_after,
    );
    struct RetainedFixture {
        _owner: AgentdMemoryNeuronOwnerV1<support::WitnessProbe>,
        files: ModelFixture,
    }
    impl Drop for RetainedFixture {
        fn drop(&mut self) {
            self.files.close_probes();
        }
    }
    (
        inputs,
        Box::new(RetainedFixture {
            _owner: owner,
            files,
        }),
    )
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_memory_readback_uses_real_model_and_preserves_committed_files() {
    let (value, trust) = signed::signed_fixture();
    let ndu = value.inputs.neural_tick.ndu_digest;
    let (mut files, mut owner) = ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let input = files.input(&value.request, ndu, /*sequence*/ 1, Digest32::ZERO);
    let output = owner
        .tick_for_canonical(&value.request, input)
        .expect("actual original model, journal and witness");
    assert!(!output.tick.abstain);
    assert_eq!(output.signal.authority, AuthorityPosture::DENY_ALL);
    // HMCELL3 reserves at least five output channels even with two output bits.
    // The stored zero weights must produce an exact zero in every channel.
    assert_eq!(output.signal.signals_q24, vec![0; 5]);
    let source = owner.canonical_source();
    let anchor = owner.current_anchor().expect("committed anchor");
    let before = files.snapshot();

    let temp = tempfile::tempdir().expect("authority directory");
    let authority = temp.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        crate::intelligence_authority_test_support::fixture_runner(authority, authority_verifier())
            .expect("original runner")
            .with_evaluation_trust(trust)
            .expect("original fixture evaluator trust");
    let inputs = memory_inputs(value.inputs, source, output.tick.checkpoint_after);
    let coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_memory_for_composition(coordinator.composition(), value.request, inputs)
        .await
        .expect("whole existing seven-owner preparation with real model readback");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = outcome else {
        panic!("qualified in-domain fixture must prepare");
    };
    assert_eq!(
        prepared.envelope.neural_receipt_digest,
        output.tick.checkpoint_after
    );
    assert_eq!(prepared.envelope.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(owner.current_anchor().expect("same anchor"), anchor);
    assert_eq!(files.snapshot(), before);
    files.close_probes();
    drop(owner);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_memory_readback_preserves_original_runtime_abstention() {
    let value = fixture();
    let ndu = value.inputs.neural_tick.ndu_digest;
    let (mut files, mut owner) =
        ModelFixture::create(&value.request, CalibrationFixture::AlwaysAbstain);
    let input = files.input(&value.request, ndu, /*sequence*/ 1, Digest32::ZERO);
    let output = owner
        .tick_for_canonical(&value.request, input)
        .expect("real model tick");
    assert!(output.tick.abstain);
    assert!(output.signal.abstain);
    assert_eq!(output.signal.authority, AuthorityPosture::DENY_ALL);
    let anchor = owner.current_anchor().expect("committed abstaining tick");
    let before = files.snapshot();
    let temp = tempfile::tempdir().expect("authority directory");
    let authority = temp.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        crate::intelligence_authority_test_support::fixture_runner(authority, authority_verifier())
            .expect("original runner");
    let inputs = memory_inputs(
        value.inputs,
        owner.canonical_source(),
        output.tick.checkpoint_after,
    );
    let coordinator = product_test_coordinator();
    // Only Intuition may emit a canonical advisory decision. Preserve the
    // original Neural-stage rejection instead of fabricating that terminal.
    assert!(matches!(
        runner
            .prepare_memory_for_composition(coordinator.composition(), value.request, inputs)
            .await,
        Err(AgentdIntelligenceProductError::Canonical(
            CanonicalIntelligenceError::UnexpectedDecision
        ))
    ));
    assert_eq!(
        owner.current_anchor().expect("same abstaining anchor"),
        anchor
    );
    assert_eq!(files.snapshot(), before);
    files.close_probes();
    drop(owner);
}

#[test]
fn canonical_memory_readback_rejects_wrong_run_snapshot_objective_ndu_and_body() {
    let value = fixture();
    let ndu = value.inputs.neural_tick.ndu_digest;
    let (mut files, mut owner) = ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let tick = files.input(&value.request, ndu, /*sequence*/ 1, Digest32::ZERO);
    let output = owner
        .tick_for_canonical(&value.request, tick)
        .expect("real tick");
    let source = owner.canonical_source();
    let input = port_input(&value.request, ndu);
    let body = value.request.snapshot.body_generation().get();
    let expires = deadline(&value.request);
    let observed = source
        .observe(&input, body, expires)
        .expect("exact actual read");
    assert_eq!(observed.output(), &output);
    let before = files.snapshot();
    let mut mutations = Vec::new();
    let mut wrong = input.clone();
    wrong.run_id = id("different.run");
    mutations.push(wrong);
    let mut wrong = input.clone();
    wrong.snapshot_digest = digest("different.snapshot");
    mutations.push(wrong);
    let mut wrong = input.clone();
    wrong.objective_digest = digest("different.objective");
    mutations.push(wrong);
    let mut wrong = input.clone();
    wrong.predecessor_digest = digest("different.ndu");
    mutations.push(wrong);
    let mut wrong = input.clone();
    wrong.stage = CanonicalStageV1::UtilityEvaluated;
    mutations.push(wrong);
    for wrong in mutations {
        assert!(matches!(
            source.observe(&wrong, body, expires),
            Err(AgentdMemoryNeuronErrorV1::RunBinding)
        ));
    }
    assert!(matches!(
        source.observe(&input, body + 1, expires),
        Err(AgentdMemoryNeuronErrorV1::RunBinding)
    ));
    assert!(matches!(
        source.observe(&input, body, /*deadline_ms*/ 1),
        Err(AgentdMemoryNeuronErrorV1::Deadline)
    ));
    observed
        .revalidate()
        .expect("mismatched reads did not mutate the owner");
    assert_eq!(files.snapshot(), before);
    files.close_probes();
    drop(owner);
}

#[test]
fn canonical_memory_readback_invalidates_after_failed_attempt_and_owner_reopen() {
    let value = fixture();
    let ndu = value.inputs.neural_tick.ndu_digest;
    let (mut files, mut owner) = ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let input = files.input(&value.request, ndu, /*sequence*/ 1, Digest32::ZERO);
    let first = owner
        .tick_for_canonical(&value.request, input)
        .expect("first model tick");
    let source = owner.canonical_source();
    let port = port_input(&value.request, ndu);
    let body = value.request.snapshot.body_generation().get();
    let expires = deadline(&value.request);
    let observed = source.observe(&port, body, expires).expect("first read");
    let before = files.snapshot();
    let mut invalid = files.input(
        &value.request,
        ndu,
        /*sequence*/ 2,
        first.tick.checkpoint_after,
    );
    invalid.feature_vector_q24[0] = 2 * Q24;
    invalid.input_feature_digest = canonical_feature_vector_digest_v1(&invalid.feature_vector_q24);
    assert!(matches!(
        owner.tick_for_canonical(&value.request, invalid),
        Err(AgentdMemoryNeuronErrorV1::Runtime(
            NeuronRuntimeError::Model(_)
        ))
    ));
    assert!(matches!(
        observed.revalidate(),
        Err(AgentdMemoryNeuronErrorV1::MissingObservation)
    ));
    assert_eq!(files.snapshot(), before);

    let input = files.input(
        &value.request,
        ndu,
        /*sequence*/ 2,
        first.tick.checkpoint_after,
    );
    owner
        .tick_for_canonical(&value.request, input)
        .expect("actual next tick");
    assert!(matches!(
        observed.revalidate(),
        Err(AgentdMemoryNeuronErrorV1::ObservationAdvanced)
    ));
    let anchor = owner
        .current_anchor()
        .expect("actual second anchor")
        .expect("committed");
    let reopened_before = files.snapshot();
    files.close_probes();
    drop(owner);
    assert!(matches!(
        source.observe(&port, body, expires),
        Err(AgentdMemoryNeuronErrorV1::OwnerUnavailable)
    ));
    let reopened = files.reopen(anchor);
    assert_eq!(
        reopened.current_anchor().expect("actual recovered anchor"),
        Some(anchor)
    );
    assert!(matches!(
        reopened.canonical_source().observe(&port, body, expires),
        Err(AgentdMemoryNeuronErrorV1::MissingObservation)
    ));
    assert_eq!(files.snapshot(), reopened_before);
    files.close_probes();
    drop(reopened);
}

#[test]
fn canonical_memory_pending_publication_cannot_be_relabelled_to_another_run() {
    let value = fixture();
    let ndu = value.inputs.neural_tick.ndu_digest;
    let (mut files, mut owner) = ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let input = files.input(&value.request, ndu, /*sequence*/ 1, Digest32::ZERO);
    files.fail_cas();
    let error = owner
        .tick_for_canonical(&value.request, input.clone())
        .expect_err("CAS uncertainty");
    let AgentdMemoryNeuronErrorV1::Runtime(NeuronRuntimeError::WitnessAfterCommit {
        anchor,
        error: WitnessStoreError::Indeterminate,
    }) = error
    else {
        panic!("original uncertain-publication error required");
    };
    let partial = files.snapshot();
    let mut other_run = value.request.clone();
    other_run.run_id = id("different.run");
    assert!(matches!(
        owner.tick_for_canonical(&other_run, input.clone()),
        Err(AgentdMemoryNeuronErrorV1::RunBinding)
    ));
    assert_eq!(files.snapshot(), partial);
    files.restore_cas();
    let output = owner
        .tick_for_canonical(&value.request, input)
        .expect("original reconciliation");
    assert_eq!(output.tick.checkpoint_after, anchor.checkpoint_digest);
    let after = files.snapshot();
    assert_eq!(
        after[0], partial[0],
        "reconciliation must not append a journal frame"
    );
    assert_eq!(after[2], partial[2], "binding record must remain exact");
    assert_ne!(after[1], partial[1], "original witness CAS must finish");
    files.close_probes();
    drop(owner);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_memory_final_witness_fence_blocks_prepared_result_without_writes() {
    let (value, trust) = signed::signed_fixture();
    let ndu = value.inputs.neural_tick.ndu_digest;
    let (mut files, mut owner) = ModelFixture::create(&value.request, CalibrationFixture::InDomain);
    let input = files.input(&value.request, ndu, /*sequence*/ 1, Digest32::ZERO);
    let output = owner
        .tick_for_canonical(&value.request, input)
        .expect("real committed model");
    assert!(!output.tick.abstain);
    let before = files.snapshot();
    let temp = tempfile::tempdir().expect("authority directory");
    let authority = temp.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner =
        crate::intelligence_authority_test_support::fixture_runner(authority, authority_verifier())
            .expect("runner")
            .with_evaluation_trust(trust)
            .expect("fixture evaluator trust");
    let inputs = memory_inputs(
        value.inputs,
        owner.canonical_source(),
        output.tick.checkpoint_after,
    );
    // First read is the canonical neural stage; second is the post-await fence.
    // Only the witness read is faulted. The real model is not replaced.
    files.fail_second_read();
    let coordinator = product_test_coordinator();
    assert!(matches!(
        runner
            .prepare_memory_for_composition(coordinator.composition(), value.request, inputs)
            .await,
        Err(AgentdIntelligenceProductError::CurrentNeuron(
            AgentdMemoryNeuronErrorV1::Checkpoint(NeuronProtocolError::BindingMismatch("witness"))
        ))
    ));
    assert_eq!(files.snapshot(), before);
    files.close_probes();
    drop(owner);
}

#[path = "intelligence_memory_budget_tests.rs"]
mod budget_tests;

#[cfg(unix)]
#[path = "intelligence_ndu_owner_tests.rs"]
mod ndu_owner_tests;

#[path = "intelligence_memory_context_tests.rs"]
mod prompt_context_tests;
