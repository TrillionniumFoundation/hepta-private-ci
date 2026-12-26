//! Real V3 policy writer, independent role trust and original startup Config.
//! Keys and task labels are explicit qualification data, never deployment claims.

use std::sync::Arc;
use std::sync::OnceLock;

use anyhow::Result;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::admit_and_compile_objective_v1;
use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::AgentdConfig;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdState;
use crate::AuthBusObjectiveIngress;
use crate::CanonicalProviderOutputDecisionV1;
use crate::IntuitionPolicyLearningSink;

use super::owners;
use super::policy;

pub(super) struct LearningOwners {
    pub(super) root: tempfile::TempDir,
    pub(super) signing: Arc<owners::Signing>,
    pub(super) host: Arc<AgentdIntuitionPolicyHostV1>,
    pub(super) learning: Arc<IntuitionPolicyLearningSink>,
    pub(super) profile: CanonicalPolicyProfileV1,
    pub(super) original: OnceLock<CanonicalProviderOutputDecisionV1>,
}

pub(super) fn original<T>(result: owners::TestResult<T>) -> Result<T> {
    result.map_err(|error| anyhow::anyhow!("{error}"))
}

impl LearningOwners {
    pub(super) fn new(
        state: &Arc<AgentdState>,
        config_slot: &mut Option<Arc<std::sync::Mutex<AgentdConfig>>>,
        ingress: &AuthBusObjectiveIngress,
        profile_bytes: &[u8],
    ) -> Result<Arc<Self>> {
        let now = crate::authbus_ingress::now_ms()?;
        let source = decode_source_envelope_json_v1(ingress.body.source_envelope_json.as_bytes())?;
        let profile = decode_admission_profile_json_v1(profile_bytes)?;
        let context = ObjectiveAdmissionContextV1 {
            revision: Revision::new(ingress.body.objective_revision)?,
            now_unix_micros: now
                .checked_mul(1_000)
                .ok_or_else(|| anyhow::anyhow!("actual clock overflow"))?,
            selected_profile_digest: profile.digest()?,
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: StableId::new(&ingress.issuer_id)?,
                source_digest: source.structured_intent.provenance.source_digest,
            },
        };
        let objective = admit_and_compile_objective_v1(&source, &profile, &context)?
            .compile_result
            .map_err(|error| anyhow::anyhow!("actual Objective compilation: {error:?}"))?;
        let root = tempfile::tempdir()?;
        let (writer, signing) = original(owners::learning_with_objective(
            &root.path().join("learning"),
            owners::WitnessMode::Writable,
            now,
            Digest32::of_bytes(b"qualification.canonical-output.original-ledger.v1"),
            objective.objective.semantic_digest,
        ))?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
        let signing = Arc::new(signing);
        let profile = policy::profile()?;
        let host = Arc::new(AgentdIntuitionPolicyHostV1::new_product(
            state.identity().agent_id.clone(),
            state.identity().spawn_generation,
            Arc::clone(&signing.verifier),
            policy::pins(&profile)?,
            Arc::clone(&learning),
        )?);
        // Keep the actual Config acquired while Fleet was Starting. No second
        // Config or writer is opened after the original generation became Running.
        let config = config_slot
            .take()
            .ok_or_else(|| anyhow::anyhow!("original startup configuration missing"))?;
        let config = Arc::try_unwrap(config)
            .map_err(|_| anyhow::anyhow!("startup configuration was already shared"))?
            .into_inner()
            .map_err(|_| anyhow::anyhow!("startup Config mutex poisoned"))?;
        assert_eq!(config.identity().agent_id, state.identity().agent_id);
        assert_eq!(
            config.identity().spawn_generation,
            state.identity().spawn_generation
        );
        let config = config.with_intuition_policy_host(Arc::clone(&host))?;
        *config_slot = Some(Arc::new(std::sync::Mutex::new(config)));
        anyhow::ensure!(
            state.intuition_policy.set(Arc::clone(&host)).is_ok(),
            "one actual product host"
        );
        Ok(Arc::new(Self {
            root,
            signing,
            host,
            learning,
            profile,
            original: OnceLock::new(),
        }))
    }
}
