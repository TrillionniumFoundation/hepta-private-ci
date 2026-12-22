//! Actual native owner observations; the exported JSON remains historical data.
use super::*;
use codex_hepta_agentd::RidgeReadoutG4FittedCandidateV1;
use std::assert_eq;

async fn fitted(
    s: &Setup,
    owner: &mut RegisteredRidgeReadoutOwnerV1<'_>,
    tag: &str,
) -> RidgeReadoutG4FittedCandidateV1 {
    let computed = work(s, owner, tag).await.compute().await.unwrap();
    owner
        .complete_detached_readout_g4_fit_v1(
            &owner.version().unwrap(),
            computed,
            &s.r.owner,
            50,
        )
        .await
        .unwrap()
}

fn save_wire(name: &str, value: &serde_json::Value) {
    if let Some(root) = std::env::var_os("HEPTA_G4_TRIAL_EVIDENCE_DIR") {
        use std::io::Write;
        let path = std::path::PathBuf::from(root).join(name);
        let mut file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .unwrap();
        file.write_all(&serde_json::to_vec(value).unwrap()).unwrap();
        file.sync_all().unwrap();
    }
}

#[tokio::test]
async fn trial_binding_real_owner_preserves_model_and_allows_a_later_inference_prefix() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = s.registered(slot).await;
    let version = owner.version().unwrap();
    let mut candidate = fitted(&s, &mut owner, "trial-bound-g4").await;
    let snapshot = candidate.numerical().numeric_snapshot_digest();
    let cost = candidate.cost().clone();
    let history = owner.history();
    let registry = s.r.owner.registry().snapshot();
    let original = owner
        .observe_g4_trial_binding_v1(&version, &mut candidate, &s.r.owner, 50)
        .await
        .unwrap();
    let value = original.as_json();
    assert_eq!(value["schema"], "hepta.g4-readout-trial-binding.v1");
    assert_eq!(value["binding"]["deployed_head_digest"], version.head_digest().to_string());
    assert_eq!(value["binding"]["snapshot_digest"], snapshot.to_string());
    assert_eq!(value["binding"]["member_count"], 4);
    assert_eq!(value["binding"]["additional_members_vs_g3"], 1);
    assert_eq!(value["binding"]["anchor_generation"], 1);
    assert_eq!(value["binding"]["deployed_generation"], 3);
    assert_eq!(value["binding"]["candidate_generation"], 4);
    assert!(value["authority"].as_object().unwrap().values().all(|v| v == false));
    assert_eq!(
        value["binding"]["fit_cost"]["numeric_elapsed_micros"],
        cost.numeric_elapsed_micros.to_string()
    );
    assert_eq!(
        value["binding"]["fit_cost"]["reserved_numeric_working_bytes"],
        (2_u64 << 20).to_string()
    );
    assert_eq!(owner.history(), history);
    assert_eq!(owner.version().unwrap(), version);
    assert_eq!(s.r.owner.registry().snapshot(), registry);
    owner
        .execute_v1(
            &version,
            id("trial-binding-tail"),
            id("trial-binding-query"),
            &[-fixture::Q, 0, 0],
            &s.r.owner,
            50,
        )
        .await
        .unwrap();
    let advanced = owner.history();
    let current = owner
        .observe_g4_trial_binding_v1(&version, &mut candidate, &s.r.owner, 50)
        .await
        .unwrap();
    assert_eq!(original.as_json()["binding"], current.as_json()["binding"]);
    assert_ne!(original.as_json()["observation"], current.as_json()["observation"]);
    assert_eq!(owner.history(), advanced);
    assert_eq!(owner.version().unwrap(), version);
    save_wire("native-g4-initial.json", original.as_json());
    save_wire("native-g4-current.json", current.as_json());

    let mut alias = fitted(&s, &mut owner, "different-proposal-label").await;
    let alias = owner
        .observe_g4_trial_binding_v1(&version, &mut alias, &s.r.owner, 50)
        .await
        .unwrap();
    assert_ne!(original.as_json()["binding"]["proposal_id"], alias.as_json()["binding"]["proposal_id"]);
    assert_eq!(original.as_json()["binding"]["update_digest"], alias.as_json()["binding"]["update_digest"]);
    assert_eq!(original.as_json()["binding"]["candidate_root"], alias.as_json()["binding"]["candidate_root"]);
    let state = candidate.into_fixed_anchor_state().unwrap();
    assert_eq!(state.snapshot().unwrap().statistics.snapshot_binding().unwrap().0, snapshot);
    for member in &state.snapshot().unwrap().members {
        assert!(value["binding"]["required_training_roots"]
            .as_array().unwrap().contains(&serde_json::json!(member.sample_id.to_string())));
    }
}

#[tokio::test]
async fn trial_binding_rechecks_each_source_layer_and_model_epoch_without_fabricating_permission() {
    for scenario in ["genesis", "new_original", "inherited_g3", "new_g4", "expiry", "epoch"] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = s.registered(slot).await;
        let version = owner.version().unwrap();
        let (input, source, _) = prepared(&s, &mut owner).await;
        let computed = owner
            .prepare_detached_readout_g4_fit_v1(
                &version, id("trial-current-control"), input, &s.r.owner, budget(), 50,
            )
            .await.unwrap().compute().await.unwrap();
        let mut candidate = owner
            .complete_detached_readout_g4_fit_v1(&version, computed, &s.r.owner, 50)
            .await.unwrap();
        let historical = owner
            .observe_g4_trial_binding_v1(&version, &mut candidate, &s.r.owner, 50)
            .await.unwrap();
        match scenario {
            "genesis" | "new_original" | "inherited_g3" | "new_g4" => {
                let revoked = match scenario {
                    "genesis" => &s.r.current,
                    "new_original" => &s.original4,
                    "inherited_g3" => &s.g3_source,
                    _ => &source,
                };
                s.r.store.revoke_shared_experience(&s.r.memory_owner, revoked).await.unwrap();
            }
            "epoch" => { owner.advance_epoch(&version, &s.r.owner, 50).await.unwrap(); }
            _ => {}
        }
        let current = owner.version().unwrap();
        let history = owner.history();
        let registry = s.r.owner.registry().snapshot();
        assert!(owner.observe_g4_trial_binding_v1(
            &current, &mut candidate, &s.r.owner, if scenario == "expiry" { 61 } else { 50 },
        ).await.is_err(), "{scenario}");
        if scenario != "epoch" {
            assert!(owner.version().is_err(), "{scenario} closes current consumer");
        }
        assert_eq!(owner.history(), history);
        assert_eq!(s.r.owner.registry().snapshot(), registry);
        assert!(historical.as_json()["authority"].as_object().unwrap().values().all(|v| v == false));
    }
}

#[tokio::test]
async fn trial_binding_outer_cancellation_closes_after_successful_inner_source_revalidation() {
    let mut s = Setup::new().await;
    let slot = s.slot.take().unwrap();
    let mut owner = s.registered(slot).await;
    let version = owner.version().unwrap();
    let mut candidate = fitted(&s, &mut owner, "trial-cancel-current").await;
    let history = owner.history();
    let observer = WorkerPhaseObserver::new("hepta.ridge.g4.detached.current");
    let release = observer.release_guard();
    {
        let future = owner
            .observe_g4_trial_binding_v1(&version, &mut candidate, &s.r.owner, 50)
            .with_subscriber(observer.subscriber());
        tokio::pin!(future);
        tokio::select! {
            biased;
            _ = observer.notify.notified() => {},
            result = &mut future => panic!("must reach actual worker observation: {}", result.is_ok()),
        }
    }
    observer.assert_observed();
    drop(release);
    assert!(owner.version().is_err());
    assert_eq!(owner.history(), history);
    assert_eq!(s.r.owner.registry().records().len(), 3);
}

#[tokio::test]
async fn trial_binding_no_action_change_keeps_the_new_member_and_moments() {
    let mut s = retention::zero_residual_setup().await;
    let slot = s.slot.take().unwrap();
    let mut owner = s.registered(slot).await;
    let version = owner.version().unwrap();
    let mut candidate = fitted(&s, &mut owner, "trial-no-change").await;
    assert!(!candidate.has_action_change());
    let numerical_snapshot = candidate.numerical().numeric_snapshot_digest();
    let history = owner.history();
    let binding = owner
        .observe_g4_trial_binding_v1(&version, &mut candidate, &s.r.owner, 50)
        .await.unwrap();
    assert_eq!(binding.as_json()["binding"]["has_action_change"], false);
    assert_ne!(binding.as_json()["binding"]["parent_root"], binding.as_json()["binding"]["candidate_root"]);
    let retained = candidate.into_fixed_anchor_state().unwrap();
    assert_eq!(retained.snapshot().unwrap().members.len(), 4);
    assert_eq!(retained.snapshot().unwrap().statistics.snapshot_binding().unwrap().0, numerical_snapshot);
    assert_eq!(owner.history(), history);
    assert_eq!(owner.version().unwrap(), version);
    assert_eq!(s.r.owner.registry().records().len(), 3);
    save_wire("native-g4-no-change.json", binding.as_json());
}
