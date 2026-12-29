//! Original independent qualification for an immutable model-version host.
use std::sync::Arc;

use codex_hepta_agentd::*;
use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::DriverHost;
use super::policy;
use crate::TestResult;
use crate::owners;
use crate::owners::digest;
use crate::owners::id;

pub(crate) struct QualifiedVersion {
    pub host: Arc<AgentdIntuitionPolicyHostV1>,
    pub prepared: PreparedAgentdIntuitionDecisionV3,
    pub evidence: SignedLearningEvidenceV1,
}

pub(crate) fn prepare(
    fixture: &DriverHost,
    generation: u64,
    model: Digest32,
    value: FixedQ32,
    name: &str,
) -> TestResult<QualifiedVersion> {
    let (mut request, profile) = policy::request_for_version(
        fixture.signing.verifier.objective_digest(),
        generation,
        model,
        value,
    )?;
    request.decision_id = id(name)?;
    let host = policy::new_host_for_profile(
        &fixture.identity,
        Arc::clone(&fixture.learning),
        &fixture.signing,
        &profile,
    )?;
    let (scoring, assignment) = policy::commitments(&request, &profile)?;
    let completeness = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &canonical_completeness_evidence_payload_v1(&request)?,
    )?;
    let evaluator = fixture.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &canonical_profile_qualification_payload_v1(&profile)?,
    )?;
    let observer = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)?,
    )?;
    let prepared = host.prepare_v3(
        &fixture.identity.agent_id,
        fixture.identity.spawn_generation,
        request,
        profile,
        scoring,
        assignment,
        IntuitionQualificationEvidenceV2 {
            completeness: &completeness,
            profile_qualification: &evaluator,
            runtime: &observer,
        },
        id(&format!("{name}.episode"))?,
        digest("native-run-snapshot"),
        owners::now_ms()?,
    )?;
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &prepared
            .decision_signing_payload()?
            .ok_or("version did not select")?,
    )?;
    Ok(QualifiedVersion {
        host,
        prepared,
        evidence,
    })
}
