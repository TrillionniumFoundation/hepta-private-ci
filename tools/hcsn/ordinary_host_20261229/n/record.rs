//! Test identity only. Compare the exact registered model binding and prompt.
use codex_hepta_agentd::*;
use codex_hepta_agent_protocol::{AuthBusObjectiveIngress,AuthBusObjectiveBody};
use codex_hepta_contracts::AgentId;
use codex_hepta_types::{StableId,Generation,Digest32,Revision};
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_objective::*;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use ed25519_dalek::{SigningKey,Signer};
use std::os::unix::fs::{OpenOptionsExt,PermissionsExt};
use std::path::Path;
use anyhow::{Result,Context};
use crate::owners::{now_ms,digest};

const ISSUER_ID: &str = "issuer:native-authbus-test";
pub const RUN: &str = "run.int02.ordinary";
pub struct Ingress {
    pub request: AuthBusObjectiveIngress,
    pub objective: Digest32,
}

pub async fn prepare(config: AgentdConfig, base:&Path, reg:&crate::registered::Registration)
    -> Result<(AgentdConfig,Ingress)> {
    let identity = config.identity();
    let home=&identity.home_root;
    std::fs::set_permissions(home, std::fs::Permissions::from_mode(0o700))?;
    let key = SigningKey::from_bytes(&[93; 32]);
    let trust = home.join("objective-trust.json");
    write_trust(&trust,&identity.agent_id,&key,&[],false)?;
    let checkpoint=base.join("checkpoint.json");
    let evidence=HeptaEvidenceStore::open(&SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::from_absolute_path(home.clone())?,
    )).await?;
    let frontier=evidence.authbus_replay_frontier_digest().await?;
    drop(evidence);
    write_checkpoint(&checkpoint,&identity.agent_id,1,frontier)?;
    let profile_path=home.join("objective-profile.json");
    std::fs::write(&profile_path,FROZEN_TEST_PROFILE)?;
    std::fs::set_permissions(&profile_path,std::fs::Permissions::from_mode(0o600))?;
    let profile=decode_admission_profile_json_v1(FROZEN_TEST_PROFILE.as_bytes())?;
    let mut src:serde_json::Value=serde_json::from_str(FROZEN_TEST_SOURCE)?;
    src["requestId"]="request.ordinary.int02".into();
    src["principalScopeDigest"]=profile.principal_scope_digest.to_string().into();
    let now=now_ms().expect("test clock");
    // This source describes the one test response. No permission for external effects.
    src["structuredIntent"]["resources"]["memoryBytes"]=(2u64<<30).into();
    src["structuredIntent"]["resources"]["timeMicros"]=60_000_000u64.into();
    src["structuredIntent"]["resources"]["computeMicros"]=60_000_000u64.into();
    src["structuredIntent"]["constraints"][0]["boundQ32"]=(30_000_000i64<<32).into();
    src["structuredIntent"]["resources"]["tokenCount"]=4096u64.into();
    src["structuredIntent"]["provenance"]["sourceDigest"]=reg.binding.payload_digest.to_string().into();
    let temp=decode_source_envelope_json_v1(&serde_json::to_vec(&src)?)?;
    src["intentDigest"]=canonical_objective_intent_digest_v1(&temp)?.to_string().into();
    let source=decode_source_envelope_json_v1(&serde_json::to_vec(&src)?)?;
    let context=ObjectiveAdmissionContextV1 {
        revision:Revision::new(1)?,
        now_unix_micros:now*1_000,
        selected_profile_digest:profile.digest()?,
        source_authentication:ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
            source_identity:StableId::new(ISSUER_ID)?,
            source_digest:source.structured_intent.provenance.source_digest,
        },
    };
    let objective=admit_and_compile_objective_v1(&source,&profile,&context)?
        .compile_result.expect("compiled").objective.semantic_digest;
    let body=AuthBusObjectiveBody {
        spawn_generation:1,run_id:RUN.into(),objective_revision:1,authority_epoch:11,
        source_envelope_json:serde_json::to_string(&src)?,
        runtime_body_digest:digest("body").to_string(),
        preference_state_digest:digest("test.preference").to_string(),
        model_tuple_digest:reg.tuple.digest().to_string(),
        prompt_registry_digest:reg.registry.to_string(),
        artifact_set_digest:reg.tuple.model_digest.to_string(),
        frozen_credit_v1:None,
    };
    let mut scope=b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(identity.agent_id.as_str().as_bytes());
    let claims=SignedMessageClaims {
        issuer_id:StableId::new(ISSUER_ID)?,
        key_epoch:Generation::new(1)?,
        message_id:StableId::new("message.int02.ordinary")?,
        subject_id:StableId::new(identity.agent_id.as_str())?,
        scope_digest:Digest32::of_bytes(&scope),
        payload_digest:Digest32::of_bytes(&serde_json::to_vec(&body)?),
        sequence:1, expires_at_ms:now+60_000,
    };
    let request=AuthBusObjectiveIngress {
        issuer_id:ISSUER_ID.into(),key_epoch:1,message_id:claims.message_id.to_string(),
        sequence:1,expires_at_ms:claims.expires_at_ms,
        signature_hex:hex(&key.sign(&claims.signing_bytes()).to_bytes()),body,
    };
    let config=config.with_authbus_trust_file(trust)
        .with_authbus_checkpoint_file(checkpoint).with_objective_profile_file(profile_path);
    Ok((config,Ingress{request,objective}))
}
