//! Existing signed native fixture, explicit V3 management and actual observed fits.
use super::*;
use codex_hepta_bellman_operator::WorkControlV1;
use crate::{TerminalAttemptCheckpointV3, TerminalAttemptHistoryV3, TerminalAttemptOpenV1};
use std::fs::OpenOptions;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

fn request(name: &str, policy: &codex_hepta_contracts::Sha256Digest,
    dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3,
    profile: &TerminalCellProfileV1, bindings: &[SignedDecisionReplayBindingV1]) -> Request {
    let (control,_)=WorkControlV1::new(60_000,4).unwrap();
    let mut next=profile.clone(); next.artifact_id=id(name);
    Request::TrainBoundObserved { policy_id:policy.clone(),dataset:Box::new(dataset.clone()),
        profile:next,source_bindings:bindings.to_vec(),control }
}
async fn summary(handle: &crate::SharedTerminalRuntimeHandleV1) -> TerminalAttemptHistoryV3 {
    let Reply::TerminalAttemptHistoryV3(h)=handle.call(Request::ReadTerminalAttemptStoreV3).await.unwrap()
        else { panic!("store history") }; *h
}
pub(super) async fn exercise(fixture: &Fixture, policy: &codex_hepta_contracts::Sha256Digest,
    dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3,
    profile: &TerminalCellProfileV1, bindings: &[SignedDecisionReplayBindingV1]) -> TerminalAttemptCheckpointV3 {
    let initial=summary(&fixture.handle).await;
    assert_eq!((initial.version(),initial.total_completed()),(3,14));
    let before=fixture.learning.with_writer(|w|w.snapshot()).unwrap().unwrap();
    for name in ["v3-fill-14","v3-fill-15"] {
        let Reply::TrainingAttempt(a)=fixture.train(id(name),request(name,policy,dataset,profile,bindings)).await.unwrap()
            else { panic!("actual observed fit") };
        assert!(a.outcome().is_ok());
        let work=a.fit_work().unwrap(); assert_eq!((work.completed_sample_units(),work.completed_cell_units()),(2,2));
    }
    let expected=summary(&fixture.handle).await.checkpoint().clone();
    assert!(fixture.train(id("v3-no-roll"),request("v3-no-roll",policy,dataset,profile,bindings)).await.is_err());
    let Reply::TerminalAttemptHistoryV3(h)=fixture.handle.call(Request::RollTerminalAttemptSegmentV3 {
        expected:Box::new(expected.clone()),
    }).await.unwrap() else { panic!("explicit boundary") };
    assert_eq!((h.event(),h.segment(),h.total_completed()),("rolled",1,16));
    let after=h.checkpoint().clone();
    let Reply::TerminalAttemptHistoryV3(retry)=fixture.handle.call(Request::RollTerminalAttemptSegmentV3 {
        expected:Box::new(expected.clone()),
    }).await.unwrap() else { panic!("historical boundary") };
    assert_eq!(retry.event(),"already_rolled"); assert_eq!(retry.checkpoint(),&after);
    let Reply::TrainingAttempt(a)=fixture.train(id("v3-new-segment"),
        request("v3-new-segment",policy,dataset,profile,bindings)).await.unwrap() else { panic!("new actual fit") };
    assert!(a.outcome().is_ok()); assert_eq!(summary(&fixture.handle).await.total_completed(),17);
    assert_eq!(fixture.learning.with_writer(|w|w.snapshot()).unwrap().unwrap(),before);
    expected
}
pub(super) async fn recover_and_continue(fixture: &Fixture, policy: &codex_hepta_contracts::Sha256Digest,
    dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3,
    profile: &TerminalCellProfileV1, bindings: &[SignedDecisionReplayBindingV1],
    old_boundary: TerminalAttemptCheckpointV3) {
    let root=fixture.identity.layout.agent_root().join("terminal-attempt-facts-v1");
    let open=|name| OpenOptions::new().read(true).write(true).open(root.join(name)).unwrap();
    let replay=crate::AgentdSharedReplayHostV1::new(Arc::clone(&fixture.source),
        FederationConsumerAccess::new(fixture.identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&fixture.identity.workspace)),
        crate::terminal_table_full_mean_scope_v2(&profile.sensor_id,&profile.action_ids).unwrap(),
        fixture.identity.agent_id.clone()).unwrap();
    let (bootstrap,handle)=crate::SharedTerminalRuntimeBootstrapV1::new(
        fixture.identity.agent_id.clone(),fixture.identity.spawn_generation,replay,Arc::clone(&fixture.learning),
        super::super::support::reopen_artifact_owner(&fixture.root.path().join("artifacts"),fixture.signing.now),1).unwrap();
    let mut owner=bootstrap.with_terminal_attempt_settlement_v1(&fixture.identity,open("journal"),open("witness"),
        TerminalAttemptOpenV1::RecoverVersionedV3).unwrap().into_owner();
    // Actual owner transform used after final admission; no fitted result is fabricated.
    let Reply::TerminalAttemptHistoryV3(h)=owner.read_terminal_attempt_store_v3().unwrap() else { panic!("history") };
    owner.manage_terminal_attempt_v3(h.checkpoint(),false).unwrap();
    let Err(Error::TerminalAttemptManagementV3{original,history})=
        owner.finish_terminal_management_v3(Err(Error::NotReady)) else { panic!("final admission preserves failure") };
    assert!(matches!(*original,Error::NotReady)); assert!(!history.writable());
    let cancellation=CancellationToken::new();
    let task=tokio::spawn(owner.run(Arc::clone(&fixture.state),cancellation.clone()));
    assert!(!summary(&handle).await.writable());
    let Reply::TerminalAttemptReadbackV1(prior)=handle.call(Request::ReadTerminalAttemptV1 {
        attempt_id:id("v3-new-segment"),
    }).await.unwrap() else { panic!("old facts") };
    let prior=serde_json::to_value(prior).unwrap();
    assert!(handle.call(Request::TrainWithAttemptV2 { attempt_id:id("v3-before-resume"),
        request:Box::new(request("v3-before-resume",policy,dataset,profile,bindings)),
    }).await.is_err());
    let Reply::TerminalAttemptHistoryV3(h)=handle.call(Request::RollTerminalAttemptSegmentV3 {
        expected:Box::new(old_boundary),
    }).await.unwrap() else { panic!("lost boundary reply query") };
    assert_eq!(h.event(),"already_rolled"); assert!(!h.writable()); assert_eq!(h.total_completed(),17);
    let expected=h.checkpoint().clone();
    let Reply::TerminalAttemptHistoryV3(h)=handle.call(Request::ResumeTerminalAttemptsV3 {
        expected:Box::new(expected),
    }).await.unwrap() else { panic!("explicit current resume") };
    assert!(h.writable()); assert_eq!(h.event(),"resumed");
    let Reply::LegacyTrainingSettledV2{outcome,receipt}=handle.call(Request::TrainWithAttemptV2 {
        attempt_id:id("v3-after-resume"),request:Box::new(request("v3-after-resume",policy,dataset,profile,bindings)),
    }).await.unwrap() else { panic!("actual new fit and final") };
    let Reply::TrainingAttempt(a)=outcome.into_result().unwrap() else { panic!("actual observed result") };
    assert!(a.outcome().is_ok()); assert_eq!(a.fit_work().unwrap().completed_cell_units(),2);
    assert!(receipt.final_witnessed()); assert!(receipt.final_observation().unwrap()["settlement_io_cost"].is_null());
    assert_eq!(summary(&handle).await.total_completed(),18);
    let Reply::TerminalAttemptReadbackV1(old)=handle.call(Request::ReadTerminalAttemptV1 {
        attempt_id:id("v3-new-segment"),
    }).await.unwrap() else { panic!("retained old facts") };
    assert_eq!(serde_json::to_value(old).unwrap(),prior);
    cancellation.cancel(); task.await.unwrap().unwrap();
}
