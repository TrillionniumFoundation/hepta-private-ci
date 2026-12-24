//! Qualification policy/tokenizer around real Memory and the original authority
//! writer. No production classification, calibrated value or model admission.

use super::*;
use crate::AgentdAuthorityGenerationMaterialsV1;
use crate::AgentdAuthorityMemoryPolicyV1;
use crate::AgentdGenerationMemoryMaterialOwnerV1;
use crate::AgentdUnissuedMemoryMaterialsV1;
use codex_extension_api::HostedModelConfigurationObservationV1;
use codex_hepta_context_compiler::ContextModelProfileV2;
use codex_hepta_context_compiler::GenerationTokenizerSelectionV1;

struct Policy {
    qualification: QualificationAdapters,
    live: AtomicBool,
    bad_secret: AtomicBool,
    calls: AtomicUsize,
    selections: AtomicUsize,
    fail_selection_at: AtomicUsize,
}

impl Policy {
    fn new() -> Arc<Self> {
        Arc::new(Self {
            qualification: QualificationAdapters::new(),
            live: AtomicBool::new(true),
            bad_secret: AtomicBool::new(false),
            calls: AtomicUsize::new(0),
            selections: AtomicUsize::new(0),
            fail_selection_at: AtomicUsize::new(0),
        })
    }
}

fn selection() -> GenerationTokenizerSelectionV1 {
    GenerationTokenizerSelectionV1 {
        provider_id: "qualification-provider".into(),
        model: "qualification-model".into(),
        revision: "1".repeat(40),
        manifest_sha256: digest("qualification.explicit-manifest"),
        counting_profile_sha256: digest("qualification.explicit-counting-profile"),
    }
}

impl AgentdAuthorityMemoryPolicyV1 for Policy {
    type Observation = ();

    fn require_current_generation_selection(
        &self,
        configuration: &HostedModelConfigurationObservationV1,
        selected: &GenerationTokenizerSelectionV1,
        profile: &ContextModelProfileV2,
    ) -> Result<(), AgentdError> {
        let observation = self.selections.fetch_add(1, Ordering::SeqCst) + 1;
        if !self.live.load(Ordering::SeqCst)
            || observation == self.fail_selection_at.load(Ordering::SeqCst)
            || configuration.configuration().provider_id != selected.provider_id
            || configuration.configuration().model != selected.model
            || profile != &self.qualification.qualification_profile()
        {
            return Err(AgentdError::Protocol(
                "qualification policy or model changed".into(),
            ));
        }
        Ok(())
    }

    fn unissued_materials(
        &self,
        memory: &AgentdOwnedMemoryCandidatesV1,
        predictions: &AgentdMemoryRankPredictionsV1,
        request: &EphemeralModelInputContext<'_>,
        identity: &ExactTokenizerIdentityV2,
        verifier: Digest32,
    ) -> Result<AgentdUnissuedMemoryMaterialsV1<Self::Observation>, AgentdError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        let mut explicit =
            self.qualification
                .compilation_materials(memory, predictions, request)?;
        assert_eq!(&explicit.provider_tokenizer_identity, identity);
        explicit.request.admission_verifier_digest = verifier;
        if self.bad_secret.load(Ordering::SeqCst) {
            explicit.admissions[0].admission.contains_secret = true;
            explicit.admissions[0].admission.record_digest =
                explicit.admissions[0].admission.compute_digest();
        }
        // Discard the old qualification snapshot. Only the actual original
        // authority writer below may issue the plan's records.
        Ok(AgentdUnissuedMemoryMaterialsV1 {
            request: explicit.request,
            admissions: explicit.admissions,
            observation: (),
        })
    }

    fn require_current_materials(
        &self,
        _materials: &AgentdUnissuedMemoryMaterialsV1<Self::Observation>,
    ) -> Result<(), AgentdError> {
        if !self.live.load(Ordering::SeqCst) {
            return Err(AgentdError::Protocol(
                "qualification material owner retired".into(),
            ));
        }
        Ok(())
    }
}

type Materials = AgentdAuthorityGenerationMaterialsV1<Policy>;

fn prepare_materials(
    template: &Arc<Materials>,
    policy: &Policy,
    host: &Host,
    attempt: &str,
) -> Arc<Materials> {
    let request = host.input(attempt);
    let configuration = request
        .turn_store
        .get::<HostedModelConfigurationObservationV1>()
        .expect("actual model-client observation");
    Arc::clone(template)
        .for_physical_attempt(
            &id(attempt),
            &configuration,
            &selection(),
            &policy.qualification.qualification_profile(),
        )
        .expect("fresh material owner for this actual attempt")
}
