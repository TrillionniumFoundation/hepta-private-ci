//! Training-only model and FinalUse owners for the authored operator fixture.

use codex_hepta_agentd::CalibratedCellActivationProfileV1;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::CellActionHeadSpecV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadRidgePlanV1;
use codex_hepta_neuron::CellHeadUpdatePlanV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::sync::Arc;
use std::time::Duration;
use tokio::net::UnixListener;
use tokio::task::JoinHandle;
use tokio::time::timeout;

use super::fixture::OperatorResult;
use super::fixture::id;
use super::fixture::persist;
use super::fixture::profile_spec;

#[path = "../../src/final_use_issuer_test_support.rs"]
mod issuer_fixture;

pub const Q: i64 = 1 << 24;

pub fn parent() -> OperatorResult<(
    CellHeadArtifactV1,
    CellActionHeadBindingV1,
    CellHeadUpdatePlanV1,
)> {
    let profile = CalibratedCellActivationProfileV1::new(profile_spec()?)?;
    let generation = Generation::new(/*value*/ 1)?;
    let encoder = profile.encoder_owner(generation)?;
    let cell = id("operator-fixture-head")?;
    let weights = vec![0; 4 * 14];
    let bias = vec![Q / 2, Q / 2, Q / 4, Q / 2];
    let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
        cell.clone(),
        generation,
        encoder.encoder_digest(),
        canonical_cell_head_digest_v1(
            &cell,
            generation,
            encoder.encoder_digest(),
            /*input_width*/ 14,
            /*action_width*/ 2,
            &weights,
            &bias,
            Q,
        ),
        /*input_width*/ 14,
        /*action_width*/ 2,
        weights,
        bias,
        Q,
    )?);
    let bytes = parent.to_bytes()?;
    let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: profile.source_profile_digest(),
            source_input_width: 14,
            candidate_ids: profile_spec()?.candidate_ids.to_vec(),
        },
    )?
    .binding()
    .clone();
    let plan = CellHeadUpdatePlanV1 {
        ridge: CellHeadRidgePlanV1 {
            ridge: 0.01,
            maximum_parameter_delta_q24: 8 * Q,
            maximum_solver_payload_bytes: 1_048_576,
            maximum_solver_multiply_adds: 1_000_000,
        },
        maximum_retention_error_increase_q48: 0,
        maximum_retention_output_delta_q24: Q as u64,
    };
    Ok((parent, binding, plan))
}

pub fn fixture_authorizer(
    root: &Path,
    calls: usize,
) -> OperatorResult<(Arc<UnixFinalUseAuthorizer>, JoinHandle<OperatorResult<()>>)> {
    let signer = SigningKey::from_bytes(&[81; 32]);
    let socket = root.join("issuer.sock");
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o600))?;
    let config = root.join("issuer.json");
    persist(
        &config,
        &serde_json::to_vec(&FinalUseAuthorizerConfig {
            issuer_socket: socket,
            issuer_uid: rustix::process::geteuid().as_raw(),
            signer_id: "authority-owner".into(),
            verifying_key: signer.verifying_key().to_bytes(),
            authority_state_dir: root.join("fixture-authority-state"),
            authority_epoch: 9,
            revocation_revision: 1,
            revoked_grant_ids: BTreeSet::new(),
            issuer_timeout_ms: 30_000,
            issuer_process_identity: None,
        })?,
    )?;
    let issuer = tokio::spawn(async move {
        for nonce in 1..=calls {
            let (stream, _) = timeout(Duration::from_secs(40), listener.accept()).await??;
            let (reader, writer) = stream.into_split();
            issuer_fixture::serve_connection(
                reader,
                writer,
                Some(&signer),
                FinalUseRevocations {
                    authority_epoch: 9,
                    revision: 1,
                    revoked_grant_ids: BTreeSet::new(),
                },
                u8::try_from(nonce)?,
                /*denial_reason*/ None,
            )
            .await?;
        }
        Ok(())
    });
    Ok((Arc::new(UnixFinalUseAuthorizer::open(&config)?), issuer))
}
