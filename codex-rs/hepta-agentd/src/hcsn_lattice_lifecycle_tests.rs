//! Trust replacement needs a new owner. Scheduled revocation and CURRENT are
//! checked on each use in the same live actor; no hot trust source is invented.
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::path::Path;
use std::sync::Arc;
use std::time::Duration;

use super::Fixture;
use super::WitnessMode;
use super::support;
use crate::PublishedHcsnLatticeModelV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

fn restore(
    root: &Path,
    identity: &crate::AgentdIdentity,
    descriptor: &Value,
) -> LearningArtifactOwnerService {
    let path = root
        .canonicalize()
        .expect("canonical fixture root")
        .join("lattice-owner-recovery.json");
    let bytes = serde_json::to_vec(descriptor).expect("descriptor");
    std::fs::write(&path, &bytes).expect("exact owner selection");
    crate::load_shared_terminal_artifact_owner_v1(&path, Digest32::of_bytes(&bytes), identity)
        .expect("same durable owner cold recovery")
}

fn load(
    owner: &LearningArtifactOwnerService,
    p: &support::Publication,
    now: u64,
) -> PublishedHcsnLatticeModelV1 {
    PublishedHcsnLatticeModelV1::load(
        owner,
        p.manifest.clone(),
        File::open(&p.snapshot).expect("registry"),
        File::open(&p.payload).expect("actual head"),
        now,
    )
    .expect("real parameters")
}

#[tokio::test]
async fn lattice_scheduled_signer_revocation_closes_cached_state_in_same_live_actor() {
    for signers in ["head_signers", "writer_signers"] {
        let mut f = Fixture::new(WitnessMode::Writable).await;
        let p = support::publish(&mut f, ArtifactKind::Parameters, |_| {});
        let mut descriptor = super::cli::artifact_descriptor(&f, &p.current);
        let revoked_at = crate::authbus_ingress::now_ms().expect("native clock") + 1_500;
        descriptor["trust"][signers][0]["revoked_at"] = json!(revoked_at);
        drop(f.owner.take());
        let artifacts = restore(f.root.path(), &f.identity, &descriptor);
        let replay = crate::AgentdSharedReplayHostV1::new(
            Arc::clone(&f.source),
            FederationConsumerAccess::new(
                f.identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&f.identity.workspace),
            ),
            "native.terminal".into(),
            f.identity.agent_id.clone(),
        )
        .expect("same native replay owner");
        let (bootstrap, handle) = crate::SharedTerminalRuntimeBootstrapV1::new(
            f.identity.agent_id.clone(),
            f.identity.spawn_generation,
            replay,
            Arc::clone(&f.learning),
            artifacts,
            1,
        )
        .expect("same live composition");
        f.owner = Some(bootstrap.into_owner());
        f.handle = handle;
        f.state.mark_app_server_ready().expect("ready");
        let task = f.start();
        let Reply::Loaded(model) = f.handle.call(p.request()).await.expect("before revocation")
        else {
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
        let now = crate::authbus_ingress::now_ms().expect("native clock");
        assert!(
            now < revoked_at,
            "positive query must precede scheduled revocation"
        );
        tokio::time::sleep(Duration::from_millis(revoked_at - now + 1)).await;
        assert!(
            f.handle
                .call(Request::PredictLattice {
                    model: model.clone(),
                    belief_state: 3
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
        assert!(f.handle.call(p.request()).await.is_err());
        f.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn lattice_new_owner_trust_cannot_reuse_previously_decoded_state() {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let p = support::publish(&mut f, ArtifactKind::Model, |_| {});
    let descriptor = super::cli::artifact_descriptor(&f, &p.current);
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let mut model = load(&f.owner.as_ref().expect("owner").artifacts, &p, now);
    model
        .predict(&f.owner.as_ref().expect("owner").artifacts, 3, now)
        .expect("positive query");
    drop(f.owner.take());
    let mut changed = descriptor.clone();
    let previous = changed["trust"]["head_signers"][0]["expires_at"]
        .as_u64()
        .expect("expiry");
    changed["trust"]["head_signers"][0]["expires_at"] = json!(previous + 1);
    let owner = restore(f.root.path(), &f.identity, &changed);
    assert!(
        model
            .predict(&owner, 3, crate::authbus_ingress::now_ms().expect("clock"))
            .is_err()
    );
    drop(owner);
    let original = restore(f.root.path(), &f.identity, &descriptor);
    assert!(
        model
            .predict(
                &original,
                3,
                crate::authbus_ingress::now_ms().expect("clock")
            )
            .is_err(),
        "restoring trust cannot revive the destroyed cache"
    );
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let mut reloaded = load(&original, &p, now);
    assert!(
        reloaded.predict(&original, 3, now).is_ok(),
        "explicit new load remains possible"
    );
}

#[tokio::test]
async fn lattice_changed_signed_current_closes_state_even_after_exact_file_restore() {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let p = support::publish(&mut f, ArtifactKind::Model, |_| {});
    let heads: Vec<_> = std::fs::read_dir(f.root.path().join("artifacts/heads"))
        .expect("signed heads")
        .map(|entry| entry.expect("entry").path())
        .filter(|path| {
            path.extension()
                .is_some_and(|extension| extension == "head")
        })
        .collect();
    assert_eq!(heads.len(), 1);
    let bytes = std::fs::read(&heads[0]).expect("original CURRENT");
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
    let mut corrupt = bytes.clone();
    *corrupt.last_mut().expect("nonempty head") ^= 1;
    std::fs::write(&heads[0], corrupt).expect("corrupt fixture head");
    assert!(
        f.handle
            .call(Request::PredictLattice {
                model: model.clone(),
                belief_state: 3
            })
            .await
            .is_err()
    );
    std::fs::write(&heads[0], bytes).expect("restore exact head");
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
    f.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn lattice_owner_clock_rollback_destroys_decoded_state() {
    let mut f = Fixture::new(WitnessMode::Writable).await;
    let p = support::publish(&mut f, ArtifactKind::Model, |_| {});
    let owner = &f.owner.as_ref().expect("owner").artifacts;
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let mut model = load(owner, &p, now);
    model
        .predict(owner, 3, now + 1)
        .expect("positive bounded clock fixture");
    assert!(model.predict(owner, 3, now).is_err());
    assert!(
        model.predict(owner, 3, now + 2).is_err(),
        "cache never revives after rollback"
    );
}
