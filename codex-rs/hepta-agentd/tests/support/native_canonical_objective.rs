//! Synthetic signed objective and trust configuration for the actual daemon fixture.
use crate::TestResult;
use crate::owners;
use codex_hepta_agentd::AgentdConfig;
use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::AuthBusObjectiveBody;
use codex_hepta_agentd::AuthBusObjectiveIngress;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_objective::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use owners::digest;
use owners::id;
use std::os::unix::fs::PermissionsExt;

pub(super) const ISSUER: &str = "issuer:native-authbus-test";
pub(super) const RUN: &str = "canonical.native.run";

pub(crate) struct ObjectiveFixture {
    pub profile: ObjectiveAdmissionProfileV1,
    pub source: ObjectiveSourceEnvelopeV1,
    pub objective_digest: Digest32,
    source_json: String,
}

impl ObjectiveFixture {
    pub fn new(deadline: Option<&str>) -> TestResult<Self> {
        let profile =
            decode_admission_profile_json_v1(include_bytes!("native_canonical_profile.json"))?;
        let mut value: serde_json::Value =
            serde_json::from_str(include_str!("native_canonical_source.json"))?;
        // Bind a finite deadline before the immutable policy, trust, and source
        // identities are created. A later request cannot change this objective.
        if let Some(deadline) = deadline {
            value["deadline"] = deadline.into();
        }
        let original = decode_source_envelope_json_v1(&serde_json::to_vec(&value)?)?;
        value["intentDigest"] = canonical_objective_intent_digest_v1(&original)?
            .to_string()
            .into();
        let source_json = serde_json::to_string(&value)?;
        let source = decode_source_envelope_json_v1(source_json.as_bytes())?;
        let mut fixture = Self {
            profile,
            source,
            source_json,
            objective_digest: Digest32::ZERO,
        };
        fixture.objective_digest =
            admit_and_compile_objective_v1(&fixture.source, &fixture.profile, &fixture.context()?)?
                .compile_result
                .map_err(|_| "fixture objective conflict")?
                .objective
                .semantic_digest;
        Ok(fixture)
    }

    pub fn context(&self) -> TestResult<ObjectiveAdmissionContextV1> {
        Ok(ObjectiveAdmissionContextV1 {
            revision: Revision::new(/*value*/ 1)?,
            now_unix_micros: owners::now_ms()?
                .checked_mul(1_000)
                .ok_or("fixture time overflow")?,
            selected_profile_digest: self.profile.digest()?,
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: id(ISSUER)?,
                source_digest: self.source.structured_intent.provenance.source_digest,
            },
        })
    }

    pub async fn configure(
        &self,
        config: AgentdConfig,
        root: &std::path::Path,
    ) -> TestResult<AgentdConfig> {
        let identity = config.identity();
        std::fs::set_permissions(
            &identity.home_root,
            std::fs::Permissions::from_mode(/*mode*/ 0o700),
        )?;
        let directory = root.join("canonical-authority");
        std::fs::create_dir(&directory)?;
        std::fs::set_permissions(&directory, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
        let trust = identity.home_root.join("canonical-authbus.json");
        let key = SigningKey::from_bytes(&[93; 32]);
        let registration = serde_json::json!({
            "schema_version": 1, "agent_id": identity.agent_id.to_string(), "issuer_id": ISSUER,
            "key_epoch": 1, "public_key_hex": hex(key.verifying_key().as_bytes()),
            "revoked": false, "thread_ids": [],
        });
        private_file(&trust, &serde_json::to_vec(&registration)?)?;
        let evidence = HeptaEvidenceStore::open(&SqliteConfig::from_sqlite_home(
            AbsolutePathBuf::from_absolute_path(&identity.home_root)?,
        ))
        .await?;
        let frontier = evidence.authbus_replay_frontier_digest().await?;
        drop(evidence);
        let checkpoint = directory.join("checkpoint.json");
        private_file(
            &checkpoint,
            &serde_json::to_vec(&serde_json::json!({
                "schema_version": 1, "agent_id": identity.agent_id.to_string(),
                "generation": 1, "digest": frontier.to_string(),
            }))?,
        )?;
        let profile = identity.home_root.join("canonical-objective.json");
        private_file(&profile, include_bytes!("native_canonical_profile.json"))?;
        Ok(config
            .with_authbus_trust_file(trust)
            .with_authbus_checkpoint_file(checkpoint)
            .with_objective_profile_file(profile))
    }

    pub fn request(&self, identity: &AgentdIdentity) -> TestResult<AuthBusObjectiveIngress> {
        self.request_for_run(identity, RUN, /*sequence*/ 1)
    }

    pub fn request_for_run(
        &self,
        identity: &AgentdIdentity,
        run_id: &str,
        sequence: u64,
    ) -> TestResult<AuthBusObjectiveIngress> {
        self.request_with_validity(identity, run_id, sequence, owners::now_ms()? + 30_000)
    }

    pub fn request_with_validity(
        &self,
        identity: &AgentdIdentity,
        run_id: &str,
        sequence: u64,
        expires_at_ms: u64,
    ) -> TestResult<AuthBusObjectiveIngress> {
        // A fresh request receives one signature; its original source and
        // deadline remain the ones bound before host initialization.
        let source_envelope_json = self.source_json.clone();
        let body = AuthBusObjectiveBody {
            frozen_credit_v1: None,
            spawn_generation: identity.spawn_generation,
            run_id: run_id.into(),
            objective_revision: 1,
            source_envelope_json,
            runtime_body_digest: digest("runtime").to_string(),
            preference_state_digest: digest("preference").to_string(),
            model_tuple_digest: digest("model").to_string(),
            prompt_registry_digest: digest("prompt").to_string(),
            artifact_set_digest: digest("artifacts").to_string(),
            authority_epoch: 11,
        };
        let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
        scope.extend_from_slice(identity.agent_id.as_str().as_bytes());
        let claims = SignedMessageClaims {
            issuer_id: id(ISSUER)?,
            key_epoch: Generation::new(/*value*/ 1)?,
            message_id: id(&format!("message.native.canonical.{sequence}"))?,
            subject_id: id(identity.agent_id.as_str())?,
            scope_digest: Digest32::of_bytes(&scope),
            payload_digest: Digest32::of_bytes(&serde_json::to_vec(&body)?),
            sequence,
            expires_at_ms,
        };
        let key = SigningKey::from_bytes(&[93; 32]);
        Ok(AuthBusObjectiveIngress {
            issuer_id: ISSUER.into(),
            key_epoch: 1,
            message_id: claims.message_id.to_string(),
            sequence,
            expires_at_ms: claims.expires_at_ms,
            signature_hex: hex(&key.sign(&claims.signing_bytes()).to_bytes()),
            body,
        })
    }
}

pub(super) fn private_file(path: &std::path::Path, bytes: &[u8]) -> TestResult<()> {
    use std::io::Write;
    use std::os::unix::fs::OpenOptionsExt;
    let mut file = std::fs::OpenOptions::new()
        .create_new(/*create_new*/ true)
        .write(/*write*/ true)
        .mode(/*mode*/ 0o600)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}
