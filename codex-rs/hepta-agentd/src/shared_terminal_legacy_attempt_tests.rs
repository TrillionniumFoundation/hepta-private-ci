//! Run inside the real native signed-owner chain, after its base is loaded.
use super::*;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_contracts::Sha256Digest;
use crate::{SharedTerminalProcessBudgetV2, SharedTerminalProcessTrainingRequestV2, TerminalTableUpdateRequestV2};

pub(super) async fn exercise(
    fixture: &Fixture, model: &crate::SharedTerminalRuntimeModelV1,
    policy_id: &Sha256Digest, dataset: &codex_hepta_learning_ledger::DatasetSnapshotReceiptV3,
    profile: &TerminalCellProfileV1, bindings: &[SignedDecisionReplayBindingV1],
) {
    let automatic = fixture.identity.layout.agent_root().join("terminal-attempt-facts-v1");
    let paths = if automatic.join("journal").is_file() {
        [automatic.join("journal"), automatic.join("witness")]
    } else {
        [fixture.root.path().join("terminal-attempt-journal"), fixture.root.path().join("terminal-attempt-witness")]
    };
    let before = paths.each_ref().map(|p| std::fs::read(p).unwrap());
    let snapshot = fixture.learning.with_writer(|w| w.snapshot()).unwrap().unwrap();
    let plan = DatasetFreezePlanV2 { snapshot_id:id("native-frozen-dataset"),
        objective_digest:digest("native-objective"), inclusion_policy_digest:digest("native-qualified-terminal-episodes") };
    let evidence = fixture.signing.sign(LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).unwrap());
    let request = |kind| {
        let control = WorkControlV1::new(60_000, 4).unwrap().0;
        match kind {
            0 => Request::Train { policy_id:policy_id.clone(), dataset:Box::new(dataset.clone()), profile:profile.clone() },
            1 => Request::TrainBound { policy_id:policy_id.clone(), dataset:Box::new(dataset.clone()),
                profile:profile.clone(), source_bindings:bindings.to_vec() },
            2 => Request::TrainBoundObserved { policy_id:policy_id.clone(), dataset:Box::new(dataset.clone()),
                profile:profile.clone(), source_bindings:bindings.to_vec(), control },
            3 => Request::TrainBoundProcessObservedV2(Box::new(SharedTerminalProcessTrainingRequestV2 {
                policy_id:policy_id.clone(), dataset:Box::new(dataset.clone()), profile:profile.clone(),
                source_bindings:bindings.to_vec(), control, process_budget:SharedTerminalProcessBudgetV2::new(u64::MAX).unwrap(),
            })),
            _ => Request::TrainTerminalTableV2(Box::new(TerminalTableUpdateRequestV2 {
                base:model.clone(), dataset_plan:plan.clone(), dataset_evidence:Box::new(evidence.clone()),
                profile:profile.clone(), source_bindings:bindings.to_vec(), control,
                process_budget:SharedTerminalProcessBudgetV2::new(u64::MAX).unwrap(),
            })),
        }
    };
    for kind in 0..5 {
        assert!(matches!(fixture.handle.call(request(kind)).await,
            Err(Error::Binding("explicit training attempt ID required"))));
    }
    for inner in [Request::Snapshot, Request::TrainWithAttemptV2 {
        attempt_id:id("nested-inner"), request:Box::new(request(0)),
    }] {
        assert!(matches!(fixture.handle.call(Request::TrainWithAttemptV2 {
            attempt_id:id("invalid-envelope"), request:Box::new(inner),
        }).await, Err(Error::Binding("only five existing training operations"))));
    }
    let Reply::TerminalAttemptReadbackV1(absent) = fixture.handle.call(Request::ReadTerminalAttemptV1 {
        attempt_id:id("invalid-envelope"),
    }).await.unwrap() else { panic!("query") };
    assert_eq!(absent.state(), "not_started");
    assert_eq!(paths.each_ref().map(|p| std::fs::read(p).unwrap()), before);
    assert_eq!(fixture.learning.with_writer(|w| w.snapshot()).unwrap().unwrap(), snapshot);
}
