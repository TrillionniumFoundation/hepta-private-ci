//! Real separately keyed development roles. No signing key is published or
//! reused across Generator, Observer, Evaluator, trust root or effect issuer.

use super::*;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use std::collections::BTreeSet;

pub(crate) struct DevelopmentRoleSigner {
    key: Arc<SigningKey>,
    trusted: TrustedLearningSignerV1,
    trust: Digest32,
    clock: Arc<dyn AuthorityClock>,
    originals: PathBuf,
}

impl Realm {
    pub fn signer(&self, role: LearningEvidenceRoleV1) -> TestResult<Arc<DevelopmentRoleSigner>> {
        let original = self
            .roles
            .iter()
            .find(|r| r.trusted.roles == vec![role])
            .ok_or("development role not enrolled")?;
        Ok(Arc::new(DevelopmentRoleSigner {
            key: original.key.clone(),
            trusted: original.trusted.clone(),
            trust: self.learning.with_writer(|w| w.verifier().trust_digest())?,
            clock: self.clock.clone(),
            originals: self.root.join("separate-control/signatures"),
        }))
    }
}

impl DevelopmentRoleSigner {
    fn sign(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> TestResult<SignedLearningEvidenceV1> {
        if self.trusted.roles != vec![role] {
            return Err("development signer does not own this role".into());
        }
        let now = self.clock.now_unix_ms()?;
        let mut signed = SignedLearningEvidenceV1 {
            evidence_id: id(&format!(
                "development-evidence-{}",
                Digest32::of_bytes(payload)
            )),
            principal_id: self.trusted.principal.principal_id.clone(),
            role,
            trust_digest: self.trust,
            scope_digest: self.trusted.principal.scope_digest,
            objective_digest: digest("observed-test-objective"),
            authority_epoch: 1,
            issued_at: now,
            expires_at: (now + 300_000).min(self.trusted.principal.expires_at),
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        signed.signature = self.key.sign(&signed.signing_bytes()).to_bytes();
        let raw = serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.actual-development-role-signature.v1",
            "principal_id":signed.principal_id.as_str(),"controller_id":self.trusted.controller_id.as_str(),"role":format!("{role:?}"),
            "public_key":self.trusted.verifying_key.to_vec(),"original_payload":payload,"evidence_signing_bytes":signed.signing_bytes(),
            "signature":signed.signature.to_vec(),"trust_sha256":self.trust.to_string()}),
        )?;
        crate::cell_semantic_process::write_new(
            &self.originals.join(format!(
                "{}-{}.json",
                signed.principal_id,
                Digest32::of_bytes(&raw)
            )),
            &raw,
        )?;
        Ok(signed)
    }
}

impl ObservedGoalErrorEvaluatorV1 for DevelopmentRoleSigner {
    fn sign_original_snapshot(
        &self,
        payload: &[u8],
        _now: u64,
    ) -> TestResult<SignedLearningEvidenceV1> {
        self.sign(LearningEvidenceRoleV1::Evaluator, payload)
    }
}
impl RegisteredVerificationGeneratorV1 for DevelopmentRoleSigner {
    fn principal(&self) -> AuthenticatedPrincipalV1 {
        self.trusted.principal.clone()
    }
    fn sign_decision(
        &self,
        decision: &ProductionDecisionV2,
        _now: u64,
    ) -> TestResult<SignedLearningEvidenceV1> {
        self.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(decision)?,
        )
    }
}
impl ProspectiveBehaviorGeneratorV1 for DevelopmentRoleSigner {
    fn principal(&self) -> AuthenticatedPrincipalV1 {
        self.trusted.principal.clone()
    }
    fn sign_original(&self, payload: &[u8], _now: u64) -> TestResult<SignedLearningEvidenceV1> {
        self.sign(LearningEvidenceRoleV1::Generator, payload)
    }
}
impl RegisteredSoftwareObserverV1 for DevelopmentRoleSigner {
    fn principal(&self) -> AuthenticatedPrincipalV1 {
        self.trusted.principal.clone()
    }
    fn sign_observed(
        &self,
        material: &RegisteredSoftwareOutcomeSigningV1,
    ) -> TestResult<RegisteredSoftwareOutcomeSignaturesV1> {
        Ok(RegisteredSoftwareOutcomeSignaturesV1 {
            outcome: self.sign(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(material.outcome()),
            )?,
            relation: self.sign(
                LearningEvidenceRoleV1::Observer,
                material.relation_payload(),
            )?,
        })
    }
}

struct EffectIssuer {
    key: SigningKey,
    clock: Arc<dyn AuthorityClock>,
    plan: Arc<crate::RegisteredVerificationPlanV1>,
    semantic: Digest32,
    learning: Arc<IntuitionPolicyLearningSink>,
}

impl AgentdFinalUseGrantProvider for EffectIssuer {
    fn signed_grant(&self, binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, AgentdError> {
        let exact = || -> TestResult<SignedFinalUseGrant> {
            let support = Digest32::of_parts(&[
                b"hepta.fixed-registered-verification-decision.v1",
                self.plan.source_digest().as_array(),
                self.semantic.as_array(),
            ]);
            let record = id(&format!("registered-verification:{support}"));
            let receipt = self.learning.with_writer(|writer| -> TestResult<_> {
                writer.verify_active_decision_binding(
                    &record,
                    &id(&self.plan.request().request_id),
                )?;
                let snapshot = writer.snapshot()?;
                let current = snapshot
                    .records()
                    .iter()
                    .find(|r| match &r.event {
                        LedgerEvent::AuthenticatedDecisionV2(d) => {
                            d.record_id == record
                                && d.selected_candidate_id.as_str() == "program.left"
                        }
                        _ => false,
                    })
                    .ok_or("issuer cannot find the actual fixed verification Decision")?;
                Ok(current.event_digest)
            })??;
            let public = self
                .plan
                .request()
                .candidates
                .iter()
                .find(|c| c.candidate_id == "program.left")
                .ok_or("registered left source absent")?;
            let evidence = Digest32::of_bytes(&crate::cell_semantic_wire::public_canonical_bytes(
                &serde_json::to_value(&public.view)?,
            )?);
            let descriptor = RegisteredSoftwareActionRequestV1 {
                schema: "hepta.registered-software-action.v1".into(),
                run_id: self.plan.request().request_id.clone(),
                action_id: format!("registered-verification:{support}"),
                episode_id: self.plan.intent.episode_id.clone(),
                candidate_id: "program.left".into(),
                public_evidence_sha256: evidence.to_string(),
                policy_receipt_sha256: receipt.to_string(),
            };
            let expected = FinalUseBinding {
                subject_id: self.plan.intent.subject.to_string(),
                destination_id: format!("registered-pure-software:{}", self.plan.intent.workload),
                request_sha256: Digest32::of_bytes(
                    &crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(
                        &descriptor,
                    )?)?,
                )
                .into_array(),
                scope_sha256: self.plan.basis().effect_scope().into_array(),
                payload_sha256: evidence.into_array(),
            };
            if &expected != binding {
                return Err(
                    "actual development effect issuer refused a substituted registered program"
                        .into(),
                );
            }
            let now = self.clock.now_unix_ms()?;
            let mut nonce = [0; 32];
            File::open("/dev/urandom")?.read_exact(&mut nonce)?;
            let grant = FinalUseGrant {
                schema_version: 1,
                signer_id: "observed-development-effect-issuer".into(),
                authority_epoch: 1,
                grant_id: format!("registered-effect:{}", Digest32::of_bytes(&nonce)),
                nonce,
                binding: binding.clone(),
                not_before_unix_ms: now.saturating_sub(1000),
                expires_at_unix_ms: now + 60_000,
            };
            let signature = self.key.sign(&grant.signing_bytes()?).to_bytes().to_vec();
            Ok(SignedFinalUseGrant { grant, signature })
        };
        exact().map_err(|e| AgentdError::Invalid(format!("actual development issuer: {e}")))
    }
}

pub(crate) fn development_final_use(
    realm: &Realm,
    plan: Arc<RegisteredVerificationPlanV1>,
    semantic: Digest32,
) -> TestResult<(FinalUseAuthority, Arc<dyn AgentdFinalUseGrantProvider>)> {
    let key = fresh_key()?;
    let signer = "observed-development-effect-issuer";
    let head = FinalUseRevocations {
        authority_epoch: 1,
        revision: 1,
        revoked_grant_ids: BTreeSet::new(),
    };
    let frontier = realm.root.join("separate-control/effect-frontier");
    directory(&frontier)?;
    let authority = FinalUseAuthority::open_state_dir_with_trust(
        &realm.root.join("separate-control/effect-state"),
        signer.into(),
        key.verifying_key().to_bytes(),
        head.clone(),
        realm.clock.clone(),
        Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(frontier)?,
            signer.into(),
            FinalUseFrontier::for_initial_head(&head)?,
        )?),
    )?;
    std::fs::write(
        realm
            .root
            .join("separate-control/original-effect-trust-public.json"),
        serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.actual-development-final-use-public-trust.v1","signer_id":signer,"public_key":key.verifying_key().to_bytes().to_vec(),
        "authority_epoch":1,"revocation_revision":1,"controller_plan_sha256":plan.source_digest().to_string()}))?,
    )?;
    Ok((
        authority,
        Arc::new(EffectIssuer {
            key,
            clock: realm.clock.clone(),
            plan,
            semantic,
            learning: realm.learning.clone(),
        }),
    ))
}
