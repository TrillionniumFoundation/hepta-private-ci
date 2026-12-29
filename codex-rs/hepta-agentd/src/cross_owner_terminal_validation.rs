use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::VerifiedLearningEvidenceV1;
use codex_hepta_learning_ledger::verify_verified_role_separation;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;

use super::CrossOwnerTerminalRecipientPolicyV1;
use super::CrossOwnerTerminalReuseBindingV1;
use super::CrossOwnerTerminalReuseErrorV1;
use super::CrossOwnerTerminalReuseRequestV1;
use super::cross_owner_terminal_reuse_payload_v1;
use super::replay_use_digest;
use crate::decision_replay_binding_payload_v1;
use crate::shared_terminal_publication::PreparedTerminalPublicationV1;
use crate::verify_decision_replay_bindings_v1;

/// Current recipient and owner cuts held together during synchronous validation.
pub(super) struct ValidationContext<'a> {
    pub recipient: &'a SharedExperienceUseV1,
    pub recipient_policy: &'a CrossOwnerTerminalRecipientPolicyV1,
    pub ledger: &'a LedgerWriter,
    pub evaluation_ledger: &'a LedgerWriter,
    pub owner: &'a LearningArtifactOwnerService,
    pub now: u64,
    pub now_unix_micros: u64,
}

pub(super) fn validate(
    request: &CrossOwnerTerminalReuseRequestV1,
    context: ValidationContext<'_>,
    before_use: impl FnOnce() -> Result<(), CrossOwnerTerminalReuseErrorV1>,
) -> Result<
    (ArtifactPublicationReceiptV1, VerifiedCurrentRegistryViewV1),
    CrossOwnerTerminalReuseErrorV1,
> {
    let ValidationContext {
        recipient,
        recipient_policy,
        ledger,
        evaluation_ledger,
        owner,
        now,
        now_unix_micros,
    } = context;
    let training = &request.training_source;
    let artifact = request.candidate.artifact();
    let SharedExperiencePurposeV1::Replay {
        parameter_scope: training_scope,
        ..
    } = training.purpose()
    else {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding("training Replay"));
    };
    let SharedExperiencePurposeV1::Replay {
        parameter_scope: recipient_scope,
        artifact_consumer,
    } = recipient.purpose()
    else {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding("recipient Replay"));
    };
    if recipient.consumer() != &recipient_policy.consumer
        || training.consumer() == recipient.consumer()
        || training.policy_id() == recipient.policy_id()
        || training_scope != recipient_scope
        || artifact_consumer != recipient.consumer().agent_id()
        || training.owner_id() != recipient.owner_id()
        || training.source_support_digest() != recipient.source_support_digest()
        || request.candidate.dataset_receipt() != &request.training_dataset
        || request.training_dataset.snapshot.dataset_digest != artifact.dataset_digest
        || request.relation.binding.final_use_binding.subject_id
            != recipient.consumer().agent_id().as_str()
    {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "cross-owner source",
        ));
    }

    // Keep the candidate's original receipt and full signed lineage current.
    // In particular this never backdates validation to bypass producer expiry.
    request.candidate.revalidate_ledger(ledger, now)?;
    let records = ledger.read_dataset_records(&request.training_dataset, now)?;
    let relation_digest = verify_decision_replay_bindings_v1(
        training,
        training.consumer(),
        &request.training_dataset,
        &records,
        ledger.verifier(),
        &request.training_source_bindings,
        now,
    )?;
    let mut bytes = b"hepta.shared-terminal.source-use.v2\0".to_vec();
    bytes.extend_from_slice(replay_use_digest(training).as_array());
    bytes.extend_from_slice(relation_digest.as_array());
    if Digest32::of_bytes(&bytes) != request.candidate.source_use_digest() {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "original source lineage",
        ));
    }

    // Retain the original verified source certificates, not just their combined
    // digest, so the final clock sample can check scheduled revocation and expiry.
    let mut training_evidence = request
        .training_source_bindings
        .iter()
        .map(|signed| {
            let payload = decision_replay_binding_payload_v1(&signed.binding)?;
            ledger
                .verifier()
                .verify(
                    LearningEvidenceRoleV1::Generator,
                    &signed.evidence,
                    &payload,
                    now,
                )
                .map_err(CrossOwnerTerminalReuseErrorV1::from)
        })
        .collect::<Result<Vec<VerifiedLearningEvidenceV1>, CrossOwnerTerminalReuseErrorV1>>()?;

    let prepared = PreparedTerminalPublicationV1::prepare(
        artifact,
        request.candidate.source_use_digest(),
        request.original_publication.clone(),
    )?;
    let publication =
        prepared
            .acknowledged_receipt(owner)?
            .ok_or(CrossOwnerTerminalReuseErrorV1::Binding(
                "original publication not ACKed",
            ))?;
    if publication.authority.grants_any() {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "publication authority",
        ));
    }
    let validated = &request.original_publication.admission.validated_manifest;
    if owner
        .withdrawal_registry()
        .admit_manifest(validated.manifest.clone(), now)?
        != *validated
    {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding("manifest identity"));
    }
    let current = owner.current_registry_view(now)?;
    let manifest = compatibility_manifest(validated);
    if current.receipt().binding != request.original_publication.signed_current_head.binding
        || current.trust_digest() != owner.trust_digest()
        || current.registry().manifest(&artifact.artifact_id) != Some(&manifest)
        || !current.registry().is_eligible(&artifact.artifact_id)
        || !current
            .registry()
            .records()
            .iter()
            .any(|record| record.chain_digest == publication.registry_head_digest)
    {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "current publication owner",
        ));
    }

    validate_evaluation(request, evaluation_ledger, now_unix_micros)?;
    let expected = CrossOwnerTerminalReuseBindingV1::for_candidate(
        request.relation.binding.reuse_id.clone(),
        &request.candidate,
        recipient,
        &request.original_publication,
        &publication,
        owner.trust_digest(),
        evaluation_ledger.verifier().trust_digest(),
        &request.qualification,
        &request.selection,
        request.relation.binding.final_use_binding.clone(),
    )?;
    if request.relation.binding != expected {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "signed relation identity",
        ));
    }

    let payload = cross_owner_terminal_reuse_payload_v1(&expected)?;
    let verifier = ledger.verifier();
    let producer = verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &request.relation.producer,
        &payload,
        now,
    )?;
    let recipient_verifier = evaluation_ledger.verifier();
    let recipient_producer = recipient_verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &request.relation.recipient_producer,
        &payload,
        now_unix_micros,
    )?;
    let evaluator = recipient_verifier.verify(
        LearningEvidenceRoleV1::Evaluator,
        &request.relation.evaluator,
        &payload,
        now_unix_micros,
    )?;
    let selector = recipient_verifier.verify(
        LearningEvidenceRoleV1::Selector,
        &request.relation.selector,
        &payload,
        now_unix_micros,
    )?;
    if !same_producer_identity(producer.principal(), recipient_producer.principal())
        || producer.controller_id() != recipient_producer.controller_id()
        || recipient_producer.principal() != &request.qualification.generator
        || evaluator.principal() != &request.qualification.evaluator
        || producer.principal().principal_id != artifact.producer_id
        || selector.principal().principal_id != *request.selection.selector_id()
        || selector.principal().principal_id != recipient_policy.selector_id
    {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "independent relation signers",
        ));
    }
    for (left, right) in [
        (&recipient_producer, &evaluator),
        (&recipient_producer, &selector),
        (&evaluator, &selector),
    ] {
        verify_verified_role_separation(left, right, now_unix_micros)
            .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("role separation"))?;
    }

    training_evidence.push(producer);
    // Linearization for these owner-local time checks: both real ledger writer
    // locks remain held, all expensive signature/current-store work is finished,
    // and no await follows before the bounded read-only consumer.
    // Native admission may itself wait for Fleet state. Recheck it under both
    // writer locks, then sample the clock after that work rather than extending
    // evidence windows by the time spent checking runtime readiness.
    before_use()?;
    let (at_use_ms, at_use_micros) = super::now_pair()?;
    if at_use_micros < now_unix_micros {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "host clock regressed",
        ));
    }
    let at_use_seconds = i64::try_from(at_use_ms / 1_000)
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("source clock overflow"))?;
    recipient
        .revalidate_time_window(at_use_seconds)
        .map_err(crate::SharedTerminalCellError::from)?;
    for evidence in &training_evidence {
        evidence.revalidate_current(ledger.verifier(), at_use_ms)?;
    }
    for evidence in [&recipient_producer, &evaluator, &selector] {
        evidence.revalidate_current(evaluation_ledger.verifier(), at_use_micros)?;
    }
    // These are the immutable original producer credentials, not renewed ones.
    request
        .training_dataset
        .producer
        .validate(at_use_ms)
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("training producer expired"))?;
    request
        .evaluation_dataset
        .producer
        .validate(at_use_micros)
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("evaluation producer expired"))?;
    request
        .selection
        .revalidate_current(evaluation_ledger.verifier(), at_use_micros)
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("selection expired at use"))?;
    if at_use_ms < validated.manifest.created_at || at_use_ms > validated.manifest.expires_at {
        return Err(
            codex_hepta_learning_artifacts::ArtifactClosureError::ManifestTimeWindow.into(),
        );
    }
    if validated
        .manifest
        .source_dataset_digests
        .iter()
        .any(|digest| owner.withdrawal_registry().is_withdrawn(*digest))
    {
        return Err(codex_hepta_learning_artifacts::ArtifactClosureError::WithdrawnDataset.into());
    }
    owner.revalidate_current_registry_view(&current, at_use_ms)?;

    Ok((publication, current))
}

fn validate_evaluation(
    request: &CrossOwnerTerminalReuseRequestV1,
    evaluation_ledger: &LedgerWriter,
    now: u64,
) -> Result<(), CrossOwnerTerminalReuseErrorV1> {
    use codex_hepta_intelligence_eval::EvaluationClaimScopeV1;
    use codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1;

    let qualification = &request.qualification;
    qualification
        .validate_integrity()
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("sealed product qualification"))?;
    request
        .selection
        .revalidate_current(evaluation_ledger.verifier(), now)
        .map_err(|_| CrossOwnerTerminalReuseErrorV1::Binding("current independent selection"))?;
    evaluation_ledger.revalidate_dataset_snapshot(&request.evaluation_dataset, now)?;
    let selection = request.selection.receipt();
    let artifact = request.candidate.artifact();
    if qualification.claim_scope != EvaluationClaimScopeV1::SystemLongitudinal
        || qualification.authority.grants_any()
        || selection.authority.grants_any()
        || qualification.decision.decision.disposition
            != IndependentEvaluationDispositionV1::EligibleForIndependentSelection
        || qualification.candidate_id != artifact.artifact_id
        || qualification.objective_digest != artifact.objective_digest
        || qualification.dataset_digest != selection.dataset_digest
        || selection.dataset_digest != request.evaluation_dataset.snapshot.dataset_digest
        || selection.ledger_head_digest != request.evaluation_dataset.snapshot.ledger_head_digest
        || qualification.decision.decision.evidence_digest != selection.evaluation_evidence_digest
        || qualification.decision.authentication_digest
            != selection.evaluation_authentication_digest
        || qualification.decision.trust_digest != selection.evaluation_trust_digest
        || selection.candidate_id != artifact.artifact_id
        || selection.candidate_generation != artifact.generation
        || selection.candidate_artifact_digest != artifact.artifact_digest
        || selection.objective_digest != artifact.objective_digest
    {
        return Err(CrossOwnerTerminalReuseErrorV1::Binding(
            "evaluated selected candidate",
        ));
    }
    Ok(())
}

// The two configured owners use different explicit timestamp units. Verify
// each validity window in its own domain, then compare every identity field.
fn same_producer_identity(
    a: &codex_hepta_learning_ledger::AuthenticatedPrincipalV1,
    b: &codex_hepta_learning_ledger::AuthenticatedPrincipalV1,
) -> bool {
    a.principal_id == b.principal_id
        && a.credential_chain_digest == b.credential_chain_digest
        && a.signing_key_digest == b.signing_key_digest
        && a.scope_digest == b.scope_digest
        && a.authority_epoch == b.authority_epoch
}

pub(super) fn compatibility_manifest(validated: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let value = &validated.manifest;
    ArtifactManifest {
        artifact_id: value.artifact_id.clone(),
        kind: ArtifactKind::Policy,
        generation: value.generation,
        predecessor_id: if value.predecessor_ids.len() == 1 {
            value.predecessor_ids.first().cloned()
        } else {
            None
        },
        content_digest: value.bytes_digest,
        objective_digest: value.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: value.producer_id.clone(),
        compatibility_digest: value.compatibility_digest,
        encoded_size_bytes: value.encoded_size_bytes,
    }
}
