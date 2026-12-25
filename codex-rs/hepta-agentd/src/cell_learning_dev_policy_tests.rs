//! Fresh role-owned keys and actual durable canonical policy use in the dev realm.
//! These are local development components, not external scientific evaluators.
//! The evaluator admits only the measured one-row functional profile below.

use super::*;
use codex_hepta_learning_ledger::*;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::io::Read;

struct Role {
    key: SigningKey,
    principal: AuthenticatedPrincipalV1,
    role: LearningEvidenceRoleV1,
    controller: StableId,
}

fn fresh_key() -> PipelineResult<SigningKey> {
    let mut secret = [0_u8; 32];
    File::open("/dev/urandom")?.read_exact(&mut secret)?;
    let key = SigningKey::from_bytes(&secret);
    secret.fill(0);
    Ok(key)
}

impl Role {
    fn new(
        name: &str,
        role: LearningEvidenceRoleV1,
        scope: Digest32,
        now: u64,
    ) -> PipelineResult<Self> {
        let key = fresh_key()?;
        let principal = AuthenticatedPrincipalV1 {
            principal_id: id(&format!("dev-role-{name}")),
            credential_chain_digest: Digest32::of_parts(&[
                b"local-dev-enrollment",
                name.as_bytes(),
                &key.verifying_key().to_bytes(),
            ]),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: scope,
            authority_epoch: 1,
            authenticated_at: now - 1,
            expires_at: now + 60_000,
        };
        Ok(Self {
            key,
            principal,
            role,
            controller: id(&format!("dev-component-{name}")),
        })
    }
    fn trusted(&self) -> TrustedLearningSignerV1 {
        TrustedLearningSignerV1 {
            principal: self.principal.clone(),
            controller_id: self.controller.clone(),
            verifying_key: self.key.verifying_key().to_bytes(),
            roles: vec![self.role],
            revoked_at: None,
        }
    }
    fn sign(
        &self,
        verifier: &LearningEvidenceVerifierV1,
        name: &str,
        bytes: &[u8],
        now: u64,
    ) -> SignedLearningEvidenceV1 {
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(name),
            principal_id: self.principal.principal_id.clone(),
            role: self.role,
            trust_digest: verifier.trust_digest(),
            scope_digest: self.principal.scope_digest,
            objective_digest: verifier.objective_digest(),
            authority_epoch: 1,
            issued_at: now,
            expires_at: now + 30_000,
            payload_digest: Digest32::of_bytes(bytes),
            signature: [0; 64],
        };
        evidence.signature = self.key.sign(&evidence.signing_bytes()).to_bytes();
        evidence
    }
}

pub(super) fn commit(
    root: &Path,
    identity: &AgentdIdentity,
    cold: &cold::Cold,
    scored: CellHeadScoredPolicyInputV1,
    task: &Fresh,
) -> PipelineResult<AgentdIntuitionDecisionReceiptV2> {
    let objective = task.source.record().snapshot.objective_digest;
    if scored.request.objective_digest != objective
        || scored.request.candidates.len() != 2
        || scored.request.completeness.omitted_count_bound != 0
        || scored.scoring.model_artifact_digest != cold.policy.binding().spec.artifact_digest
    {
        return Err("actual task/generator/model mismatch".into());
    }
    let measured: serde_json::Value = serde_json::from_slice(&cold.qualification)?;
    if Digest32::of_bytes(&cold.qualification) != cold.policy.profile().calibration_artifact_digest
        || measured["unit_confidence_empirical_error_ppm"].as_u64()
            != Some(u64::from(cold.measured_ece_ppm))
        || measured["actual_probe_refused"].as_bool() != Some(true)
        || scored.request.calibration.measured_ece_ppm != cold.measured_ece_ppm
        || scored.request.ood.measured_false_acceptance_ppm != cold.measured_false_acceptance_ppm
    {
        return Err("evaluator did not receive the actual finite qualification".into());
    }
    commit_with_roles(
        root,
        identity,
        cold.policy.profile(),
        &cold.qualification,
        scored,
        task,
        |verifier, learning| cold.policy.new_policy_host(verifier, learning),
    )
}

#[allow(clippy::too_many_arguments)]
pub(super) fn commit_with_roles(
    root: &Path,
    identity: &AgentdIdentity,
    profile: &CanonicalPolicyProfileV1,
    qualification_bytes: &[u8],
    scored: CellHeadScoredPolicyInputV1,
    task: &Fresh,
    make_host: impl FnOnce(
        Arc<LearningEvidenceVerifierV1>,
        Arc<IntuitionPolicyLearningSink>,
    ) -> PipelineResult<AgentdIntuitionPolicyHostV1>,
) -> PipelineResult<AgentdIntuitionDecisionReceiptV2> {
    let now = crate::authbus_ingress::now_ms()?;
    let objective = task.source.record().snapshot.objective_digest;
    let scope = Digest32::of_parts(&[
        b"isolated-dev-policy-realm",
        objective.as_array(),
        root.as_os_str().as_encoded_bytes(),
    ]);
    let generator = Role::new("generator", LearningEvidenceRoleV1::Generator, scope, now)?;
    let evaluator = Role::new("evaluator", LearningEvidenceRoleV1::Evaluator, scope, now)?;
    let observer = Role::new("observer", LearningEvidenceRoleV1::Observer, scope, now)?;
    let root_key = fresh_key()?;
    let root_trust = LearningTrustRootV1 {
        root_id: id("isolated-dev-policy-root"),
        scope_digest: scope,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: now - 2,
        expires_at: now + 120_000,
        revoked_at: None,
    };
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("isolated-dev-current-role-trust"),
            generation: 1,
            effective_at: now - 1,
            trust: LearningEvidenceTrustV1 {
                scope_digest: scope,
                objective_digest: objective,
                authority_epoch: 1,
                signers: vec![generator.trusted(), evaluator.trusted(), observer.trusted()],
            },
        },
        root_id: root_trust.root_id.clone(),
        issued_at: now - 1,
        expires_at: now + 60_000,
        signature: [0; 64],
    };
    distribution.signature = root_key.sign(&distribution.signing_bytes()?).to_bytes();
    let activated =
        activate_learning_trust(&root_trust, distribution, /*previous*/ None, now)?;
    let verifier = Arc::new(activated.verifier().clone());

    // Keep raw activation input and the new canonical scored request in distinct
    // witnessed owners. Never relabel the old policy's expected Decision join.
    let input_root = root.join("cold-canonical-input");
    private_dir(&input_root)?;
    let input_scope = PredecisionInputScopeV1 {
        owner: identity.agent_id.clone(),
        spawn_generation: identity.spawn_generation,
        maximum_records: 1,
        maximum_record_bytes: 128 * 1024,
    };
    let capture = open(&input_root, &input_scope)?;
    let captured = capture.capture(identity, &task.source, &task.run, &scored.request)?;
    let ledger_root = root.join("cold-policy-ledger");
    private_dir(&ledger_root)?;
    let ledger_binding = Digest32::of_parts(&[b"dev-cold-policy-ledger", scope.as_array()]);
    let writer = LedgerWriter::from_durable(
        DurableLedger::create(
            file(&ledger_root, "ledger"),
            ledger_binding,
            /*max_records*/ 64,
        )?,
        LedgerWitnessStore::create(file(&ledger_root, "witness"), ledger_binding)?,
        activated.clone(),
        &File::open(&ledger_root)?,
        &File::open(&ledger_root)?,
    )?;
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    let host = make_host(Arc::clone(&verifier), Arc::clone(&learning))?;
    let completeness = generator.sign(
        &verifier,
        "dev-next-complete-set",
        &canonical_completeness_evidence_payload_v1(&scored.request)?,
        now,
    );
    let qualification = evaluator.sign(
        &verifier,
        "dev-measured-finite-profile",
        &canonical_profile_qualification_payload_v1(profile)?,
        now,
    );
    let runtime = observer.sign(
        &verifier,
        "dev-actual-next-scoring",
        &canonical_runtime_commitment_payload_v2(
            &scored.request,
            profile,
            &scored.scoring,
            &scored.assignment,
        )?,
        now,
    );
    let prepared = host.prepare_v3(
        &identity.agent_id,
        identity.spawn_generation,
        scored.request,
        profile.clone(),
        scored.scoring,
        scored.assignment,
        IntuitionQualificationEvidenceV2 {
            completeness: &completeness,
            profile_qualification: &qualification,
            runtime: &runtime,
        },
        task.run.run_id.clone(),
        task.run.snapshot.digest(),
        now,
    )?;
    let payload = prepared
        .decision_signing_payload()?
        .ok_or("next canonical task did not select")?;
    let decision = generator.sign(&verifier, "dev-next-durable-decision", &payload, now);
    let receipt = host.commit_v3(
        &identity.agent_id,
        identity.spawn_generation,
        prepared,
        Digest32::ZERO,
        Some(decision),
        now,
    )?;
    assert_eq!(
        receipt.production_record_id.as_ref().map(StableId::as_str),
        Some(captured.expected_decision_record_id())
    );
    let ack = receipt
        .learning
        .as_ref()
        .ok_or("next policy lacked durable acknowledgement")?;
    let anchor = LedgerAnchor {
        sequence: ack.sequence.get(),
        chain_digest: ack.chain_digest,
    };
    let mut evidence = file(root, "cold-policy-evidence.json");
    evidence.write_all(&serde_json::to_vec(&serde_json::json!({
        "scope":"isolated-development-functional-check", "generator":generator.key.verifying_key().to_bytes(),
        "evaluator":evaluator.key.verifying_key().to_bytes(), "observer":observer.key.verifying_key().to_bytes(),
        "trust_digest":verifier.trust_digest().to_string(), "original_input_checkpoint":captured.anchor().checkpoint_digest.to_string(),
        "qualification_digest":Digest32::of_bytes(qualification_bytes).to_string(), "receipt":format!("{receipt:?}"),
        "private_keys_exported":false, "external_independence_claim":false
    }))?)?;
    evidence.sync_all()?;
    drop(host);
    drop(learning);
    let recovered = LedgerWriter::from_durable(
        DurableLedger::recover(
            file(&ledger_root, "ledger"),
            ledger_binding,
            /*max_records*/ 64,
            LedgerRecovery::Acknowledged(anchor),
        )?,
        LedgerWitnessStore::recover(file(&ledger_root, "witness"), ledger_binding)?,
        activated,
        &File::open(&ledger_root)?,
        &File::open(&ledger_root)?,
    )?;
    assert_eq!(recovered.snapshot()?.head_digest, ack.chain_digest);
    assert_eq!(recovered.records()?.len(), 1);
    Ok(receipt)
}
