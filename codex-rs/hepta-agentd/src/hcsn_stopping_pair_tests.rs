//! Same live owner, two actual model families, no training or selection grant.
use super::Fixture;
use super::WitnessMode;
use super::digest;
use super::id;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde_json::json;

#[path = "hcsn_stopping_pair_test_support.rs"]
pub(super) mod support;

async fn handles(
    f: &Fixture,
    p: &support::Pair,
) -> (
    crate::SharedTerminalRuntimeModelV1,
    crate::SharedTerminalRuntimeModelV1,
) {
    let Reply::Loaded(c) = f
        .handle
        .call(p.candidate.candidate_request())
        .await
        .expect("current candidate")
    else {
        panic!("candidate");
    };
    let Reply::Loaded(b) = f
        .handle
        .call(p.baseline.baseline_request())
        .await
        .expect("current baseline")
    else {
        panic!("baseline");
    };
    (c, b)
}
#[tokio::test]
async fn stopping_pair_consumes_real_model_and_parameters_in_one_owner() {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let p = support::publish(&mut f, support::CANDIDATE);
    assert_eq!(
        p.candidate.manifest.objective_class_digest,
        p.baseline.manifest.objective_class_digest
    );
    f.state.mark_app_server_ready().expect("ready");
    let task = f.start();
    let Reply::Snapshot(before) = f.handle.call(Request::Snapshot).await.expect("snapshot") else {
        panic!("snapshot");
    };
    // The old profile must not silently consume this different clocked family.
    assert!(f.handle.call(p.baseline.candidate_request()).await.is_err());
    let (c, b) = handles(&f, &p).await;
    for clocked_state in 0..8 {
        let Reply::ThreeStepPrediction(output) = f
            .handle
            .call(Request::PredictThreeStep {
                model: b.clone(),
                clocked_state,
            })
            .await
            .expect("actual baseline")
        else {
            panic!("prediction");
        };
        assert_eq!(
            output.prediction.head_digest,
            Digest32::of_bytes(support::BASELINE)
        );
        assert_eq!(output.prediction.state, clocked_state);
        assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
    }
    let Reply::StoppingComparison(output) = f
        .handle
        .call(Request::CompareStopping {
            candidate: c,
            baseline: b,
        })
        .await
        .expect("same-owner comparison")
    else {
        panic!("comparison");
    };
    assert_eq!(output.difference, [253, 3584]);
    assert_eq!(
        output.candidate.prediction.head_digest,
        Digest32::of_bytes(support::CANDIDATE)
    );
    assert_eq!(
        output.baseline.prediction.head_digest,
        Digest32::of_bytes(support::BASELINE)
    );
    assert_eq!(
        output.candidate.validated_at_ms,
        output.baseline.validated_at_ms
    );
    assert_eq!(
        output.objective_digest,
        p.candidate.manifest.objective_class_digest
    );
    assert_eq!(output.authority, AuthorityPosture::DENY_ALL);
    let Reply::Snapshot(after) = f.handle.call(Request::Snapshot).await.expect("snapshot") else {
        panic!("snapshot");
    };
    assert_eq!(before.head_digest, after.head_digest);
    assert_eq!(before.records(), after.records());
    f.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
#[tokio::test]
async fn stopping_pair_rejects_a_valid_different_cost_and_destroys_both_handles() {
    let mut changed: serde_json::Value =
        serde_json::from_slice(support::CANDIDATE).expect("candidate");
    changed["objective"]["observation_cost"] = json!([1, 63]);
    changed["value"] =
        json!({"denominator":8820,"numerators":[8505,8173,7865,7725,7865,8173,8505,8820,8820]});
    let bytes = serde_json::to_vec(&changed).expect("different valid candidate");
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let p = support::publish(&mut f, &bytes);
    f.state.mark_app_server_ready().expect("ready");
    let task = f.start();
    let (c, b) = handles(&f, &p).await;
    assert!(matches!(
        f.handle
            .call(Request::CompareStopping {
                candidate: c.clone(),
                baseline: b.clone()
            })
            .await,
        Err(Error::Binding("comparison objective differs"))
    ));
    for request in [
        Request::PredictLattice {
            model: c,
            belief_state: 3,
        },
        Request::PredictThreeStep {
            model: b,
            clocked_state: 0,
        },
    ] {
        assert!(matches!(
            f.handle.call(request).await,
            Err(Error::Binding("model is not resident"))
        ));
    }
    f.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
#[tokio::test]
async fn stopping_pair_current_failure_clears_both_caches_after_a_positive_comparison() {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let p = support::publish(&mut f, support::CANDIDATE);
    let heads: Vec<_> = std::fs::read_dir(f.root.path().join("artifacts/heads"))
        .expect("heads")
        .map(|p| p.expect("entry").path())
        .filter(|p| p.extension().is_some_and(|e| e == "head"))
        .map(|p| {
            let bytes = std::fs::read(&p).expect("head bytes");
            (p, bytes)
        })
        .collect();
    assert_eq!(heads.len(), 2);
    f.state.mark_app_server_ready().expect("ready");
    let task = f.start();
    let (c, b) = handles(&f, &p).await;
    assert!(matches!(
        f.handle
            .call(Request::CompareStopping {
                candidate: c.clone(),
                baseline: b.clone()
            })
            .await,
        Ok(Reply::StoppingComparison(_))
    ));
    for (path, bytes) in &heads {
        let mut altered = bytes.clone();
        *altered.last_mut().expect("head") ^= 1;
        std::fs::write(path, altered).expect("alter");
    }
    assert!(
        f.handle
            .call(Request::CompareStopping {
                candidate: c.clone(),
                baseline: b.clone()
            })
            .await
            .is_err()
    );
    for (path, bytes) in &heads {
        std::fs::write(path, bytes).expect("restore");
    }
    for request in [
        Request::PredictLattice {
            model: c,
            belief_state: 3,
        },
        Request::PredictThreeStep {
            model: b,
            clocked_state: 0,
        },
    ] {
        assert!(matches!(
            f.handle.call(request).await,
            Err(Error::Binding("model is not resident"))
        ));
    }
    let (c, b) = handles(&f, &p).await;
    assert!(matches!(
        f.handle
            .call(Request::CompareStopping {
                candidate: c,
                baseline: b
            })
            .await,
        Ok(Reply::StoppingComparison(_))
    ));
    f.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
