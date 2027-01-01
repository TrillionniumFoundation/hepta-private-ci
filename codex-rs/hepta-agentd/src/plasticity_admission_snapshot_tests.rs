//! Qualification of the preserved admission algorithm over a native snapshot.
//! The legacy fixture is not an external outcome or changed-model adoption.

use super::*;
use crate::plasticity_host::propose_agentd_plasticity_from_snapshot_v1;

#[test]
fn native_snapshot_proposal_rejects_an_advanced_owner_frontier_before_another_commit() {
    let root = tempfile::tempdir().expect("root");
    let files = runtime_files(root.path());
    let objective = digest("plasticity-objective");
    let mut ledger = DurableLedger::create(new_file(&files.ledger), digest("snapshot-ledger"), 32)
        .expect("native durable ledger");
    ledger
        .append_qualification(Digest32::ZERO, ledger_decision(objective))
        .expect("original qualification fixture");
    let sources = build_owner_sources(
        root.path(),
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
        digest("snapshot-parameter-scope"),
        32,
    )
    .expect("original writer and independent anchor");
    let owner = resolver(&sources);
    let before = ledger.snapshot().expect("original snapshot");
    let first = propose_agentd_plasticity_from_snapshot_v1(
        request.clone(),
        &sources.artifacts,
        &before,
        &owner,
        &sources.owner_policy,
        &verifier,
        &mut writer,
        &mut anchor,
        50,
    )
    .expect("unchanged signed admission through snapshot core");
    let LedgerEvent::Decision(mut advanced) = ledger_decision(objective) else {
        panic!("expected Decision fixture")
    };
    advanced.record_id = id("decision:next-frontier");
    advanced.episode_id = id("episode:next-frontier");
    ledger
        .append_qualification(before.head_digest, LedgerEvent::Decision(advanced))
        .expect("advance the same original ledger");
    assert!(
        propose_agentd_plasticity_from_snapshot_v1(
            request,
            &sources.artifacts,
            &ledger.snapshot().expect("current original snapshot"),
            &owner,
            &sources.owner_policy,
            &verifier,
            &mut writer,
            &mut anchor,
            50,
        )
        .is_err()
    );
    assert_eq!(writer.record_count().expect("records"), 1);
    assert_eq!(
        writer.current_anchor().expect("current proposal anchor"),
        Some(first.committed_registry_anchor)
    );
}

#[path = "plasticity_context_revalidation_tests.rs"]
mod context_revalidation_tests;
