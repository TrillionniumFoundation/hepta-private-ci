//! Negative inputs remain real owner/grant requests, never forged capabilities.
use super::*;

#[tokio::test]
async fn g4_rejects_old_authorization_missing_conflicting_and_dropped_members() {
    for scenario in [
        "old_scope",
        "old_relation",
        "missing",
        "conflict",
        "bound",
        "dropped",
    ] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = s.registered(slot).await;
        let version = owner.version().unwrap();
        let target = owner
            .ridge_g4_target_v1(&version, &s.r.owner, 50)
            .await
            .unwrap();
        let source = grant_g4(&s.r, &s.original4, &target).await;
        let mut batches = vec![s.r.batch(&source, s.dataset4.clone())];
        let mut origin = RidgeG4InputOriginV1::CurrentG3Members;
        match scenario {
            "old_scope" => batches[0].policy_id = s.original4.policy_id().clone(),
            "old_relation" => batches[0].relations = s.original_batch().relations,
            "missing" => {
                let only_old = grant_g4(&s.r, &s.r.current, &target).await;
                batches = vec![s.r.batch(&only_old, s.r.experiment.dataset.clone())];
            }
            "conflict" => {
                let mut body: serde_json::Value =
                    serde_json::from_str(s.original4.memory().content.as_str()).unwrap();
                body["observations"][0]["features_q24"][0] = serde_json::json!(fixture::Q);
                let (changed, _) = s.r.wrapper("g4-changed-row", &body).await;
                let changed = grant_g4(&s.r, &changed, &target).await;
                batches.push(s.r.batch(&changed, s.dataset4.clone()));
            }
            "bound" => batches = vec![batches[0].clone(); 64],
            "dropped" => {
                let mut parent = s.r.parent().await;
                let only_g2 =
                    s.r.host
                        .prepare_fixed_anchor_ridge_state_v1(
                            &mut parent,
                            &s.r.experiment.owner,
                            &s.r.owner,
                            &[],
                            50,
                        )
                        .await
                        .unwrap();
                assert_eq!(only_g2.snapshot().unwrap().members.len(), 2);
                origin = RidgeG4InputOriginV1::Pending(Box::new(only_g2));
            }
            _ => unreachable!(),
        }
        let history = owner.history();
        let registry = s.r.owner.registry().snapshot();
        let result = owner
            .prepare_ridge_g4_sources_v1(
                &version,
                &target,
                origin,
                &[s.original_batch()],
                &batches,
                &s.r.owner,
                50,
            )
            .await;
        assert!(result.is_err(), "{scenario}");
        if matches!(scenario, "missing" | "conflict" | "bound" | "dropped") {
            let expected = match scenario {
                "missing" => "g4 exact member coverage",
                "conflict" => "conflicting g4 Decision row",
                "bound" => "g4 total source requests",
                "dropped" => "g4 inherited original members",
                _ => unreachable!(),
            };
            assert!(
                matches!(result, Err(RegisteredRidgeReadoutErrorV1::Source(
                SharedRidgeCellErrorV1::Binding(message)
            )) if message == expected),
                "{scenario}"
            );
        }
        assert!(owner.version().is_err(), "{scenario}");
        assert_eq!(owner.history(), history, "{scenario}");
        assert_eq!(s.r.owner.registry().snapshot(), registry, "{scenario}");
        assert!(
            owner
                .adoption_receipt(&id("g4-target-parent-adoption"))
                .is_some()
        );
    }
}

#[tokio::test]
async fn g4_rechecks_each_authorization_layer_and_ancestor_expiry() {
    for scenario in ["original_g2", "old_g3", "new_original", "new_g4", "expiry"] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = s.registered(slot).await;
        let version = owner.version().unwrap();
        let (mut input, source, _) = prepared(&s, &mut owner).await;
        let history = owner.history();
        let adoption = owner.adoption_receipt(&id("g4-target-parent-adoption"));
        if scenario != "expiry" {
            let revoked = match scenario {
                "original_g2" => &s.r.current,
                "old_g3" => &s.g3_source,
                "new_original" => &s.original4,
                "new_g4" => &source,
                _ => unreachable!(),
            };
            s.r.store
                .revoke_shared_experience(&s.r.memory_owner, revoked)
                .await
                .unwrap();
            if scenario == "new_original" {
                s.r.store
                    .revalidate_shared_experience(&source)
                    .await
                    .unwrap();
            }
            if scenario == "new_g4" {
                s.r.store
                    .revalidate_shared_experience(&s.original4)
                    .await
                    .unwrap();
            }
        }
        assert!(
            owner
                .revalidate_ridge_g4_sources_v1(
                    &version,
                    &mut input,
                    &s.r.owner,
                    if scenario == "expiry" { 61 } else { 50 },
                )
                .await
                .is_err(),
            "{scenario}"
        );
        assert!(input.snapshot().is_err(), "{scenario}");
        assert!(owner.version().is_err(), "{scenario}");
        assert_eq!(owner.history(), history, "{scenario}");
        assert_eq!(
            owner.adoption_receipt(&id("g4-target-parent-adoption")),
            adoption
        );
        assert!(adoption.is_some());
    }
}

#[tokio::test]
async fn g4_old_epoch_and_another_actual_memory_namespace_cannot_revalidate_input() {
    for fresh_argument in [true, false] {
        let mut s = Setup::new().await;
        let slot = s.slot.take().unwrap();
        let mut owner = s.registered(slot).await;
        let old = owner.version().unwrap();
        let (mut input, _, _) = prepared(&s, &mut owner).await;
        let fresh = owner.advance_epoch(&old, &s.r.owner, 50).await.unwrap();
        let history = owner.history();
        let result = owner
            .revalidate_ridge_g4_sources_v1(
                if fresh_argument { &fresh } else { &old },
                &mut input,
                &s.r.owner,
                50,
            )
            .await;
        if fresh_argument {
            assert!(matches!(
                result,
                Err(RegisteredRidgeReadoutErrorV1::Source(
                    SharedRidgeCellErrorV1::Binding("g4 request epoch/Memory")
                ))
            ));
        } else {
            assert!(matches!(
                result,
                Err(RegisteredRidgeReadoutErrorV1::Readout(
                    RidgeReadoutErrorV1::Conflict
                ))
            ));
        }
        assert!(input.snapshot().is_err());
        assert_eq!(owner.version().unwrap(), fresh);
        assert_eq!(owner.history(), history);
    }
    let mut a = Setup::new().await;
    let slot_a = a.slot.take().unwrap();
    let mut owner_a = a.registered(slot_a).await;
    let (mut input, _, _) = prepared(&a, &mut owner_a).await;
    let mut b = Setup::new().await;
    let slot_b = b.slot.take().unwrap();
    let mut owner_b = b.registered(slot_b).await;
    let version_b = owner_b.version().unwrap();
    assert_eq!(
        owner_a.version().unwrap().head_digest(),
        version_b.head_digest()
    );
    assert_ne!(
        owner_a.version().unwrap().namespace_digest(),
        version_b.namespace_digest()
    );
    let history = owner_b.history();
    assert!(matches!(
        owner_b
            .revalidate_ridge_g4_sources_v1(&version_b, &mut input, &b.r.owner, 50,)
            .await,
        Err(RegisteredRidgeReadoutErrorV1::Source(
            SharedRidgeCellErrorV1::Binding("g4 request epoch/Memory")
        ))
    ));
    assert!(input.snapshot().is_err());
    assert_eq!(owner_b.version().unwrap(), version_b);
    assert_eq!(owner_b.history(), history);
}
