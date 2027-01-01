//! The seed is an original signed legacy NoAdmissibleUpdate proposal.
//! Only its historical readback traverses the native shared owner; this does not
//! qualify a successful native proposal or changed-model adoption.

use super::*;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::PlasticityAnchorCommitterV1;
use codex_hepta_plasticity::HistoricalParameterProposalV1;
use codex_hepta_plasticity::ParameterProposalHistoryQueryV1;

fn seeded_history(
    root: &Path,
    configure_anchor: impl FnOnce(AgentdPlasticityAnchorStoreV1) -> AgentdPlasticityAnchorStoreV1,
) -> (
    RuntimeFiles,
    ParameterPlasticityProductReceiptV1,
    SharedTerminalParameterPlasticityV1,
    (Vec<u8>, Vec<u8>),
) {
    let files = runtime_files(root);
    let objective = digest("plasticity-objective");
    let mut ledger = DurableLedger::create(new_file(&files.ledger), digest("input-ledger"), 32)
        .expect("qualification ledger");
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
    let verifier = signing.verifier(objective);
    let request = signed_request(&sources, &ledger, &signing, &verifier);
    let (mut writer, mut anchor) = bootstrap_agentd_plasticity_writer_v1(
        new_file(&files.parameter_registry),
        new_file(&files.parameter_anchor),
        digest("shared-parameter-scope"),
        32,
    )
    .expect("original writer and anchor");
    let receipt = crate::propose_agentd_plasticity_v1(
        request,
        &sources.artifacts,
        &ledger,
        &resolver(&sources),
        &sources.owner_policy,
        &verifier,
        &mut writer,
        &mut anchor,
        50,
    )
    .expect("legacy signed no-change proposal");
    assert_eq!(
        receipt.disposition,
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate
    );
    // Retain the exact bytes only after closing these original owner handles,
    // then reopen against the independently committed anchor without a new fence.
    drop(writer);
    drop(anchor);
    let before = parameter_bytes(&files);
    let (writer, anchor) = reopen_agentd_plasticity_writer_v1(
        existing_file(&files.parameter_registry),
        existing_file(&files.parameter_anchor),
        digest("shared-parameter-scope"),
        32,
    )
    .expect("reopen the same acknowledged fixture generation");
    let resources = SharedTerminalParameterPlasticityV1::new(
        Box::new(resolver(&sources)),
        sources.owner_policy,
        writer,
        configure_anchor(anchor),
    );
    (files, receipt, resources, before)
}

#[tokio::test]
async fn shared_parameter_history_reads_original_frame_after_live_ledger_advance() {
    let input_root = tempfile::tempdir().expect("input root");
    let (files, original, resources, before) =
        seeded_history(input_root.path(), std::convert::identity);
    let mut fixture = native::Fixture::with_bootstrap(native::WitnessMode::Writable, |bootstrap| {
        bootstrap
            .with_parameter_plasticity(resources)
            .expect("opt-in")
    })
    .await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let decision = native::decision("history-after-advance");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &codex_hepta_learning_ledger::decision_signing_payload_v2(&decision)
            .expect("valid qualification Decision payload"),
    );
    assert!(matches!(
        fixture
            .handle
            .call(Request::Decision {
                predecessor: Digest32::ZERO,
                decision: Box::new(decision),
                evidence: Box::new(evidence),
            })
            .await
            .expect("live Decision"),
        Reply::Append(_)
    ));
    let query = ParameterProposalHistoryQueryV1 {
        registry_scope_digest: original.registry.registry_scope_digest,
        writer_fence: original.registry.writer_fence,
        proposal_id: original.proposal.proposal_id.clone(),
        proposal_digest: original.proposal.proposal_digest,
        predecessor_frame_digest: original.registry.predecessor_frame_digest,
    };
    let observed = fixture
        .handle
        .call(Request::HistoricalParameter {
            query: Box::new(query.clone()),
        })
        .await
        .expect("historical read");
    let Reply::HistoricalParameter(Some(observed)) = observed else {
        panic!("historical reply");
    };
    assert_eq!(
        *observed,
        HistoricalParameterProposalV1 {
            proposal: original.proposal,
            original_append: original.registry,
            checked_current_anchor: original.committed_registry_anchor,
        }
    );
    assert!(!observed.original_append.authority.grants_any());
    let missing = ParameterProposalHistoryQueryV1 {
        proposal_id: id("proposal:absent"),
        ..query
    };
    assert!(matches!(
        fixture
            .handle
            .call(Request::HistoricalParameter {
                query: Box::new(missing)
            })
            .await
            .expect("missing history"),
        Reply::HistoricalParameter(None)
    ));
    fixture.cancellation.cancel();
    task.await.expect("join owner").expect("clean shutdown");
    drop(fixture);
    assert_eq!(parameter_bytes(&files), before);
}

#[tokio::test]
async fn shared_parameter_history_rejects_matching_anchor_from_other_scope_or_fence() {
    for scope in [digest("other-scope"), digest("shared-parameter-scope")] {
        let root = tempfile::tempdir().expect("input root");
        let (_, original, resources, _) = seeded_history(root.path(), |original_anchor| {
            let anchor = original_anchor.anchor().expect("committed original anchor");
            let mut replacement = AgentdPlasticityAnchorStoreV1::open(
                new_file(&root.path().join("wrong-context-anchor")),
                scope,
            )
            .expect("different owner context");
            let fence = replacement.issue_next_fence().expect("first fence");
            assert!(replacement.persist_anchor(scope, fence, anchor));
            if scope == digest("shared-parameter-scope") {
                let fence = replacement.issue_next_fence().expect("different fence");
                assert!(replacement.persist_anchor(scope, fence, anchor));
            }
            assert_eq!(replacement.anchor(), Some(anchor));
            replacement
        });
        let mut fixture =
            native::Fixture::with_bootstrap(native::WitnessMode::Writable, |bootstrap| {
                bootstrap
                    .with_parameter_plasticity(resources)
                    .expect("opt-in")
            })
            .await;
        fixture.state.mark_app_server_ready().expect("ready");
        let task = fixture.start();
        let query = ParameterProposalHistoryQueryV1 {
            registry_scope_digest: original.registry.registry_scope_digest,
            writer_fence: original.registry.writer_fence,
            proposal_id: original.proposal.proposal_id,
            proposal_digest: original.proposal.proposal_digest,
            predecessor_frame_digest: original.registry.predecessor_frame_digest,
        };
        assert!(matches!(
            fixture
                .handle
                .call(Request::HistoricalParameter {
                    query: Box::new(query)
                })
                .await,
            Err(Error::Parameter(
                crate::AgentdPlasticityHostErrorV1::AnchorScopeMismatch
            ))
        ));
        fixture.cancellation.cancel();
        task.await.expect("join owner").expect("clean shutdown");
    }
}
