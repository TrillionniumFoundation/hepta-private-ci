use std::error::Error;
use std::fs::OpenOptions;

use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_plasticity::AppendDisposition;
use codex_hepta_plasticity::DurableProposalRegistryError;
use codex_hepta_plasticity::GeneratorCoverageGapReasonV1;
use codex_hepta_plasticity::GeneratorCoverageGapV1;
use codex_hepta_plasticity::ParameterGeneratorProfileV3;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_plasticity::build_generator_coverage_receipt_v1;
use codex_hepta_plasticity::build_parameter_mutation_policy_v1;
use codex_hepta_plasticity::generate_parameter_candidates_v3;
use codex_hepta_plasticity::generator_coverage_signing_payload_v1;
use codex_hepta_plasticity::parameter_generator_signing_payload_v3;
use codex_hepta_types::Digest32;

use super::AnchorCommitter;
use super::Fixture;
use super::digest;
use super::id;
use super::writer;
use crate::AnchoredPlasticityWriterV1;
use crate::ParameterPlasticityDispositionV1;
use crate::ParameterPlasticityProductErrorV1;
use crate::ParameterPlasticityProductRequestV1;
use crate::PlasticityWriterStateV1;
use crate::no_change_disposition_signing_payload_v1;
use crate::plasticity_admission_signing_payload_v1;
use crate::propose_authenticated_parameter_plasticity_v1;
use crate::replay_authenticated_parameter_plasticity_v1;

fn signed_no_change_request(
    fixture: &Fixture,
    profile: ParameterGeneratorProfileV3,
    gaps: Vec<GeneratorCoverageGapV1>,
    disposition: ParameterPlasticityDispositionV1,
    proposal_id: &str,
) -> Result<ParameterPlasticityProductRequestV1, Box<dyn Error>> {
    let generated = generate_parameter_candidates_v3(profile.clone())?;
    let coverage = build_generator_coverage_receipt_v1(
        &profile,
        &generated,
        vec![id("parameter:1")],
        gaps,
        fixture.admission.owner_evidence_set_digest,
    )?;
    let mut admission = fixture.admission.clone();
    admission.window = profile.window.clone();
    admission.generator_digest = generated.generator_digest;
    admission.generator_coverage_digest = coverage.coverage_digest;
    let generator_attestation = fixture.sign(
        0,
        LearningEvidenceRoleV1::Generator,
        &parameter_generator_signing_payload_v3(&generated),
    );
    let admission_attestation = fixture.sign(
        1,
        LearningEvidenceRoleV1::Observer,
        &plasticity_admission_signing_payload_v1(&admission),
    );
    let coverage_attestation = fixture.sign(
        1,
        LearningEvidenceRoleV1::Observer,
        &generator_coverage_signing_payload_v1(&coverage),
    );
    let no_change_attestation = fixture.sign(
        2,
        LearningEvidenceRoleV1::Evaluator,
        &no_change_disposition_signing_payload_v1(&generated, &admission, disposition)?,
    );
    Ok(ParameterPlasticityProductRequestV1 {
        proposal_id: id(proposal_id),
        generator_profile: profile,
        generated,
        coverage,
        generator_attestation,
        admission,
        admission_attestation,
        coverage_attestation,
        no_change_attestation: Some(no_change_attestation),
        evaluations: Vec::new(),
        expected_registry_predecessor: Digest32::ZERO,
    })
}

#[test]
fn retained_replay_does_not_create_missing_history() -> Result<(), Box<dyn Error>> {
    let fixture = Fixture::new(false);
    let mut writer = writer();
    let mut anchor = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let result = replay_authenticated_parameter_plasticity_v1(
        fixture.no_change_request(),
        &fixture.verifier,
        &mut writer,
        &mut anchor,
        50,
    );
    assert!(matches!(
        result,
        Err(ParameterPlasticityProductErrorV1::Binding(
            "retained proposal missing"
        ))
    ));
    assert_eq!(writer.record_count()?, 0);
    assert_eq!(writer.state(), PlasticityWriterStateV1::Healthy);
    assert_eq!(writer.current_anchor()?, None);
    assert_eq!(anchor.anchor, None);
    Ok(())
}

#[test]
fn retained_replay_preserves_all_authenticated_dispositions() -> Result<(), Box<dyn Error>> {
    let fixture = Fixture::new(false);
    let mut no_signals = fixture.profile.clone();
    no_signals.signals.clear();
    let zero = signed_no_change_request(
        &fixture,
        no_signals,
        vec![GeneratorCoverageGapV1 {
            parameter_id: id("parameter:1"),
            reason: GeneratorCoverageGapReasonV1::MissingOwnerEvidence,
            evidence_digest: digest("owner-evidence:not-eligible"),
        }],
        ParameterPlasticityDispositionV1::ZeroEligibleSignals,
        "proposal:zero-eligible",
    )?;
    let mut no_scales = fixture.profile.clone();
    no_scales.update_scales.clear();
    let disabled = signed_no_change_request(
        &fixture,
        no_scales,
        Vec::new(),
        ParameterPlasticityDispositionV1::PolicyDisabledUpdates,
        "proposal:policy-disabled",
    )?;
    for (request, disposition) in [
        (
            fixture.request(),
            ParameterPlasticityDispositionV1::UpdateCandidates,
        ),
        (
            fixture.no_change_request(),
            ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
        ),
        (zero, ParameterPlasticityDispositionV1::ZeroEligibleSignals),
        (
            disabled,
            ParameterPlasticityDispositionV1::PolicyDisabledUpdates,
        ),
    ] {
        let mut writer = writer();
        let mut anchor = AnchorCommitter {
            accept: true,
            ..AnchorCommitter::default()
        };
        let original = propose_authenticated_parameter_plasticity_v1(
            request.clone(),
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            50,
        )?;
        let replayed = replay_authenticated_parameter_plasticity_v1(
            request,
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            51,
        )?;
        assert_eq!(replayed.disposition, disposition);
        assert_eq!(replayed.proposal, original.proposal);
        assert_eq!(replayed.registry.sequence, original.registry.sequence);
        assert_eq!(
            replayed.registry.frame_digest,
            original.registry.frame_digest
        );
        assert_eq!(replayed.registry.disposition, AppendDisposition::Unchanged);
        assert_eq!(
            replayed.committed_registry_anchor,
            original.committed_registry_anchor
        );
        assert_eq!(replayed.composition_digest, original.composition_digest);
        assert_eq!(writer.record_count()?, 1);
        assert_eq!(writer.state(), PlasticityWriterStateV1::Healthy);
    }
    Ok(())
}

#[test]
fn retained_replay_after_reopen_keeps_original_frame_and_current_anchor()
-> Result<(), Box<dyn Error>> {
    let fixture = Fixture::new(false);
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("parameter-registry");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path)?;
    let scope = digest("plasticity-registry-scope");
    let mut writer = AnchoredPlasticityWriterV1::bootstrap_new(file, scope, 17, 32)?;
    let mut anchor = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let first_request = fixture.no_change_request();
    let first = propose_authenticated_parameter_plasticity_v1(
        first_request.clone(),
        &fixture.verifier,
        &mut writer,
        &mut anchor,
        50,
    )?;
    let mut later_profile = first_request.generator_profile.clone();
    later_profile.window = ProposalWindowV2 {
        window_id: id("plasticity-window:2"),
        window_digest: digest("plasticity-window:2"),
    };
    later_profile.mutation_policy = build_parameter_mutation_policy_v1(
        id("grammar:product"),
        later_profile.mutation_policy.mutation_grammar_digest,
        later_profile.selected_artifact_digest,
        later_profile.window.clone(),
        later_profile.mutation_policy.rules.clone(),
    )?;
    let mut later_request = signed_no_change_request(
        &fixture,
        later_profile,
        Vec::new(),
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
        "plasticity-proposal:later",
    )?;
    later_request.expected_registry_predecessor = first.registry.frame_digest;
    let later = propose_authenticated_parameter_plasticity_v1(
        later_request,
        &fixture.verifier,
        &mut writer,
        &mut anchor,
        51,
    )?;
    assert_eq!(later.registry.sequence, 2);
    let length = std::fs::metadata(&path)?.len();
    drop(writer);

    let file = OpenOptions::new().read(true).write(true).open(&path)?;
    let mut reopened = AnchoredPlasticityWriterV1::reopen_anchored(
        file,
        scope,
        17,
        32,
        later.committed_registry_anchor,
    )?;
    let replayed = replay_authenticated_parameter_plasticity_v1(
        first_request,
        &fixture.verifier,
        &mut reopened,
        &mut anchor,
        52,
    )?;
    assert_eq!(replayed.proposal, first.proposal);
    assert_eq!(replayed.registry.sequence, first.registry.sequence);
    assert_eq!(replayed.registry.frame_digest, first.registry.frame_digest);
    assert_eq!(replayed.registry.disposition, AppendDisposition::Unchanged);
    assert_eq!(
        replayed.committed_registry_anchor,
        later.committed_registry_anchor
    );
    assert_ne!(replayed.composition_digest, first.composition_digest);
    assert_eq!(anchor.anchor, Some(later.committed_registry_anchor));
    assert_eq!(reopened.record_count()?, 2);
    assert_eq!(std::fs::metadata(&path)?.len(), length);

    let mut conflict_profile = fixture.no_change_request().generator_profile;
    conflict_profile.window = ProposalWindowV2 {
        window_id: id("plasticity-window:conflict"),
        window_digest: digest("plasticity-window:conflict"),
    };
    conflict_profile.mutation_policy = build_parameter_mutation_policy_v1(
        id("grammar:product"),
        conflict_profile.mutation_policy.mutation_grammar_digest,
        conflict_profile.selected_artifact_digest,
        conflict_profile.window.clone(),
        conflict_profile.mutation_policy.rules.clone(),
    )?;
    let mut conflict = signed_no_change_request(
        &fixture,
        conflict_profile,
        Vec::new(),
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate,
        first.proposal.proposal_id.as_str(),
    )?;
    // Pass the current predecessor so the occupied identity, not an old head,
    // rejects this otherwise independently signed request before any new frame.
    conflict.expected_registry_predecessor = later.committed_registry_anchor.frame_digest;
    assert!(matches!(
        replay_authenticated_parameter_plasticity_v1(
            conflict,
            &fixture.verifier,
            &mut reopened,
            &mut anchor,
            53,
        ),
        Err(ParameterPlasticityProductErrorV1::Registry(
            DurableProposalRegistryError::Proposal(
                codex_hepta_plasticity::Error::ProposalConflict(_)
            )
        ))
    ));
    assert_eq!(reopened.state(), PlasticityWriterStateV1::Healthy);
    assert_eq!(reopened.record_count()?, 2);
    assert_eq!(
        reopened.current_anchor()?,
        Some(later.committed_registry_anchor)
    );
    assert_eq!(anchor.anchor, Some(later.committed_registry_anchor));
    assert_eq!(std::fs::metadata(&path)?.len(), length);
    Ok(())
}

#[test]
fn retained_replay_requires_current_evidence_and_no_change_evaluator() -> Result<(), Box<dyn Error>>
{
    let fixture = Fixture::new(false);
    let request = fixture.no_change_request();
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("parameter-registry");
    let file = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path)?;
    let mut writer = AnchoredPlasticityWriterV1::bootstrap_new(
        file,
        digest("plasticity-registry-scope"),
        17,
        32,
    )?;
    let mut anchor = AnchorCommitter {
        accept: true,
        ..AnchorCommitter::default()
    };
    let original = propose_authenticated_parameter_plasticity_v1(
        request.clone(),
        &fixture.verifier,
        &mut writer,
        &mut anchor,
        50,
    )?;
    let length = std::fs::metadata(&path)?.len();
    anchor.accept = false;
    let mut without_evaluator = request.clone();
    without_evaluator.no_change_attestation = None;
    assert!(matches!(
        replay_authenticated_parameter_plasticity_v1(
            without_evaluator,
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            51,
        ),
        Err(ParameterPlasticityProductErrorV1::MissingNoChangeAttestation)
    ));
    assert_eq!(writer.state(), PlasticityWriterStateV1::Healthy);
    assert!(matches!(
        replay_authenticated_parameter_plasticity_v1(
            request.clone(),
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            91,
        ),
        Err(ParameterPlasticityProductErrorV1::GeneratorEvidence(
            SignedEvidenceError::ValidityWindow
        ))
    ));
    assert_eq!(writer.state(), PlasticityWriterStateV1::Healthy);
    assert_eq!(writer.record_count()?, 1);
    assert_eq!(
        writer.current_anchor()?,
        Some(original.committed_registry_anchor)
    );
    assert_eq!(anchor.anchor, Some(original.committed_registry_anchor));

    assert!(matches!(
        replay_authenticated_parameter_plasticity_v1(
            request.clone(),
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            52,
        ),
        Err(ParameterPlasticityProductErrorV1::AnchorPersistenceFailed)
    ));
    assert_eq!(writer.state(), PlasticityWriterStateV1::Poisoned);
    assert!(matches!(
        replay_authenticated_parameter_plasticity_v1(
            request,
            &fixture.verifier,
            &mut writer,
            &mut anchor,
            53,
        ),
        Err(ParameterPlasticityProductErrorV1::Registry(
            DurableProposalRegistryError::Poisoned
        ))
    ));
    assert_eq!(anchor.anchor, Some(original.committed_registry_anchor));
    assert_eq!(std::fs::metadata(&path)?.len(), length);
    Ok(())
}
