//! Real supervised owner and native witness failures, using synthetic fixtures.
//! Legacy proposal inputs below exercise routing/rejection, not native admission
//! success, an independent external outcome, or changed-model adoption.

use super::*;
use crate::SharedTerminalParameterPlasticityV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support as native;
use codex_hepta_learning_ledger::DurableLedgerError;
use codex_hepta_learning_ledger::ProductionLedgerError;

fn parameter_bytes(files: &RuntimeFiles) -> (Vec<u8>, Vec<u8>) {
    (
        fs::read(&files.parameter_registry).expect("registry"),
        fs::read(&files.parameter_anchor).expect("anchor"),
    )
}

fn proposal_fixture(
    root: &Path,
) -> (
    RuntimeFiles,
    ParameterPlasticityProductRequestV1,
    SharedTerminalParameterPlasticityV1,
    (Vec<u8>, Vec<u8>),
) {
    let files = runtime_files(root);
    let objective = digest("plasticity-objective");
    let mut ledger = DurableLedger::create(new_file(&files.ledger), digest("input-ledger"), 32)
        .expect("qualification input ledger");
    ledger
        .append_qualification(Digest32::ZERO, ledger_decision(objective))
        .expect("qualification Decision");
    let sources = build_owner_sources(
        root,
        &ledger,
        objective,
        digest("selected-artifact:lifetime"),
    );
    let signing = SigningFixture::new();
    let request = signed_request(&sources, &ledger, &signing, &signing.verifier(objective));
    let (writer, anchor) = bootstrap_agentd_plasticity_writer_v1(
        new_file(&files.parameter_registry),
        new_file(&files.parameter_anchor),
        digest("shared-parameter-scope"),
        32,
    )
    .expect("original proposal writer and independent anchor");
    // Snapshot the complete original files between owner lifetimes. Windows
    // excludes reads through another handle while these owners hold their locks.
    drop(writer);
    drop(anchor);
    let before = parameter_bytes(&files);
    let (writer, anchor) = crate::plasticity_host::resume_agentd_plasticity_writer_v1(
        existing_file(&files.parameter_registry),
        existing_file(&files.parameter_anchor),
        digest("shared-parameter-scope"),
        32,
    )
    .expect("resume the same unacknowledged fixture generation");
    let resources = SharedTerminalParameterPlasticityV1::new(
        Box::new(resolver(&sources)),
        sources.owner_policy,
        writer,
        anchor,
    );
    (files, request, resources, before)
}

#[tokio::test]
async fn shared_parameter_producer_uses_live_witness_and_artifact_owner() {
    for mode in [native::WitnessMode::Writable, native::WitnessMode::ReadOnly] {
        let read_only = matches!(mode, native::WitnessMode::ReadOnly);
        let input_root = tempfile::tempdir().expect("input root");
        let (files, request, resources, proposal_before) = proposal_fixture(input_root.path());
        let mut fixture = native::Fixture::with_bootstrap(mode, |bootstrap| {
            bootstrap
                .with_parameter_plasticity(resources)
                .expect("explicit opt-in")
        })
        .await;
        fixture.state.mark_app_server_ready().expect("ready");
        assert!(matches!(
            fixture
                .state
                .submit_parameter_plasticity_v1(request.clone(), 50)
                .await,
            Err(crate::PlasticityRuntimeCallErrorV1::Closed)
        ));
        let task = fixture.start();
        let decision = native::decision("shared-parameter");
        let evidence = fixture.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &codex_hepta_learning_ledger::decision_signing_payload_v2(&decision)
                .expect("native Decision payload"),
        );
        let appended = fixture
            .handle
            .call(Request::Decision {
                predecessor: Digest32::ZERO,
                decision: Box::new(decision),
                evidence: Box::new(evidence),
            })
            .await;
        if read_only {
            assert!(matches!(appended, Err(Error::Ledger(
                codex_hepta_learning_ledger::ProductionLedgerError::IndeterminateAfterLedgerCommit { .. }
            ))));
        } else {
            assert!(matches!(appended, Ok(Reply::Append(_))));
        }
        let Reply::Snapshot(before) = fixture
            .handle
            .call(Request::Snapshot)
            .await
            .expect("same native ledger")
        else {
            panic!("snapshot")
        };
        assert_eq!(before.records().len(), 1);
        let error = fixture
            .state
            .submit_parameter_plasticity_v1(request, 50)
            .await
            .expect_err("native current evidence rejects unrelated legacy input");
        let crate::PlasticityRuntimeCallErrorV1::SharedParameter(error) = error else {
            panic!("request did not reach the shared producer")
        };
        if read_only {
            // The original witness becomes poisoned on failed durable advance;
            // its exact typed error must survive the producer boundary.
            assert!(matches!(
                error.as_ref(),
                Error::Ledger(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
            ));
        } else {
            assert!(matches!(*error, Error::ArtifactOwner(_)));
        }
        let Reply::Snapshot(after) = fixture
            .handle
            .call(Request::Snapshot)
            .await
            .expect("readback")
        else {
            panic!("snapshot")
        };
        assert_eq!(after, before);
        fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        drop(fixture);
        assert_eq!(parameter_bytes(&files), proposal_before);
    }
}

#[tokio::test]
async fn shared_parameter_bounds_reject_before_an_unstarted_queue() {
    let root = tempfile::tempdir().expect("input root");
    let (_, mut request, resources, _) = proposal_fixture(root.path());
    let fixture = native::Fixture::with_bootstrap(native::WitnessMode::Writable, |bootstrap| {
        bootstrap
            .with_parameter_plasticity(resources)
            .expect("explicit opt-in")
    })
    .await;
    request
        .generator_profile
        .signals
        .resize(4097, request.generator_profile.signals[0].clone());
    let result = tokio::time::timeout(
        std::time::Duration::from_secs(1),
        fixture.handle.call(Request::ProposeParameter {
            request: Box::new(request),
        }),
    )
    .await
    .expect("bounds checked before waiting on the unstarted owner");
    assert!(matches!(
        result,
        Err(Error::Binding("parameter proposal bounds"))
    ));
}

#[path = "plasticity_shared_parameter_history_tests.rs"]
mod history_tests;
