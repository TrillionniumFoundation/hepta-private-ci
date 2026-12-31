//! Actual signed-owner consumption of the real directly constructed head.
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy::shared_terminal_runtime_tests::support::digest;
use crate::intuition_policy::shared_terminal_runtime_tests::support::id;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[path = "hcsn_lattice_test_support.rs"]
mod support;

#[tokio::test]
async fn lattice_real_model_and_parameter_payloads_are_consumed_without_ledger_append() {
    for kind in [ArtifactKind::Model, ArtifactKind::Parameters] {
        let mut f = Fixture::new(WitnessMode::Writable).await;
        let p = support::publish(&mut f, kind, |_| {});
        f.state.mark_app_server_ready().expect("ready");
        let task = f.start();
        let Reply::Snapshot(before) = f.handle.call(Request::Snapshot).await.expect("snapshot")
        else {
            panic!("snapshot");
        };
        let Reply::Loaded(model) = f
            .handle
            .call(p.request())
            .await
            .expect("registered actual head")
        else {
            panic!("model");
        };
        for state in 0..9 {
            let Reply::LatticePrediction(output) = f
                .handle
                .call(Request::PredictLattice {
                    model: model.clone(),
                    belief_state: state,
                })
                .await
                .expect("actual integer query")
            else {
                panic!("prediction");
            };
            assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(output.artifact_id, p.manifest.artifact_id);
            assert_eq!(
                output.prediction.head_digest,
                Digest32::of_bytes(support::HEAD)
            );
            assert_eq!(output.prediction.state, state);
            assert_eq!(
                output.prediction.value,
                [
                    [2160, 2077, 2000, 1965, 2000, 2077, 2160, 2240, 2240][usize::from(state)],
                    2240
                ]
            );
        }
        let Reply::Snapshot(after) = f.handle.call(Request::Snapshot).await.expect("snapshot")
        else {
            panic!("snapshot");
        };
        assert_eq!(before, after);
        assert!(
            f.handle
                .call(Request::PredictLattice {
                    model: model.clone(),
                    belief_state: 9
                })
                .await
                .is_err()
        );
        assert!(matches!(
            f.handle
                .call(Request::PredictLattice {
                    model,
                    belief_state: 3
                })
                .await,
            Err(Error::Binding("model is not resident"))
        ));
        f.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn lattice_current_corruption_and_cross_owner_use_cannot_reuse_a_cached_head() {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let p = support::publish(&mut f, ArtifactKind::Model, |_| {});
    f.state.mark_app_server_ready().expect("ready");
    let task = f.start();
    let Reply::Loaded(model) = f.handle.call(p.request()).await.expect("load") else {
        panic!("model");
    };
    assert!(matches!(
        f.handle
            .call(Request::PredictLattice {
                model: model.clone(),
                belief_state: 3
            })
            .await,
        Ok(Reply::LatticePrediction(_))
    ));
    let mut other = Fixture::new(WitnessMode::Writable).await;
    other.state.mark_app_server_ready().expect("ready");
    let other_task = other.start();
    assert!(matches!(
        other
            .handle
            .call(Request::PredictLattice {
                model: model.clone(),
                belief_state: 3
            })
            .await,
        Err(Error::Binding("model runtime owner"))
    ));
    let original = std::fs::read(&p.snapshot).expect("snapshot");
    std::fs::write(&p.snapshot, b"corrupted original registry").expect("fixture corruption");
    assert!(
        f.handle
            .call(Request::PredictLattice {
                model: model.clone(),
                belief_state: 3
            })
            .await
            .is_err()
    );
    std::fs::write(&p.snapshot, original).expect("restore exact fixture");
    assert!(matches!(
        f.handle
            .call(Request::PredictLattice {
                model,
                belief_state: 3
            })
            .await,
        Err(Error::Binding("model is not resident"))
    ));
    assert!(matches!(
        f.handle.call(p.request()).await,
        Ok(Reply::Loaded(_))
    ));
    other.cancellation.cancel();
    other_task.await.expect("join").expect("shutdown");
    f.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn lattice_full_profile_and_no_dataset_provenance_are_not_optional() {
    for field in 0..9 {
        let mut f = Fixture::new(WitnessMode::Writable).await;
        let p = support::publish(&mut f, ArtifactKind::Model, |m| match field {
            0 => m.runtime_tuple_digest = digest("different-runtime"),
            1 => m.device_profile_digest = digest("different-device"),
            2 => m.objective_class_digest = digest("different-objective-clock"),
            3 => m.compatibility_digest = digest("different-belief-domain"),
            4 => m.normalization_digest = digest("different-normalization"),
            5 => m.training_code_digest = digest("invented-bp-code"),
            6 => m.lineage_digests = vec![digest("different-theory")],
            7 => m.kind = ArtifactKind::Policy,
            8 => {
                m.provenance_mode =
                    codex_hepta_learning_artifacts::ProvenanceModeV1::DatasetDerived;
                m.source_dataset_digests = vec![digest("unrelated-dataset")];
            }
            _ => unreachable!(),
        });
        f.state.mark_app_server_ready().expect("ready");
        let task = f.start();
        assert!(f.handle.call(p.request()).await.is_err());
        f.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[cfg(unix)]
#[path = "hcsn_lattice_cli_tests.rs"]
mod cli;

#[cfg(unix)]
#[path = "hcsn_lattice_lifecycle_tests.rs"]
mod lifecycle;

#[path = "hcsn_stopping_pair_tests.rs"]
mod comparison;

#[path = "hcsn_authored_stopping_tests.rs"]
mod authored;
