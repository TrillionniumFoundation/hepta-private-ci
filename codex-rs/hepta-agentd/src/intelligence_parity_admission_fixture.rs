//! Existing seven-owner and signed-evaluation fixture for the serving tests.
//!
//! This module is included only by intelligence_product_tests under hia-native.
//! It returns the actual runner result, never constructs Prepared or a receipt,
//! and keeps the original fixture's complete owner budgets.

use anyhow::Context as _;
use anyhow::Result;

use super::*;

pub(crate) struct ParityAdmissionCanonicalFixture {
    pub(crate) outcome: AgentdIntelligenceProductOutcomeV1,
    pub(crate) intuition_request: CalibratedDecisionRequestV1,
    pub(crate) episode_id: StableId,
    pub(crate) run_snapshot_digest: Digest32,
}

pub(crate) async fn prepare_parity_admission_fixture(
    identity: &crate::AgentdIdentity,
    running_generation: u64,
) -> Result<ParityAdmissionCanonicalFixture> {
    let mut owners = owner_bindings();
    let evaluator = owners
        .iter_mut()
        .find(|owner| owner.owner_id.as_str() == "learning.eval")
        .context("existing fixture evaluation owner")?;
    evaluator.key_digest =
        crate::intelligence_product::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    // The ordinary fixture has no explicit reserved abstain action. The real
    // intuition-to-ledger owner adds that option only at its signed boundary.
    let mut value = fixture_with_owners(owners);
    let snapshot = &value.request.snapshot;
    value.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: snapshot.objective_digest(),
        authority_epoch: snapshot.authority_epoch(),
        body_generation: Generation::new(running_generation)?,
        configuration_digest: snapshot.configuration_digest(),
        revocation_frontier_digest: snapshot.revocation_frontier_digest(),
        owner_bindings: value.owners.clone(),
    })?;
    value.inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
    let binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: compile(value.inputs.context_request.clone())?.context_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            value.request.legal_candidates.clone(),
        )?
        .candidate_set_digest,
        selected_candidate_id: value.inputs.evaluation_request.candidate_id.clone(),
    };
    let (trust, signed) =
        crate::intelligence_product::evaluation_tests::evidence_fixture(&binding, wall_clock_ms()?);
    value.inputs.signed_evaluation = Some(signed);
    let directory = tempfile::tempdir()?;
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = crate::intelligence_authority_test_support::fixture_runner(
        authority,
        authority_verifier(),
    )?
    .with_evaluation_trust(trust)?;
    let composition = RuntimeComposition {
        agent_id: identity.agent_id.to_string(),
        supervisor_generation: identity.spawn_generation,
        agentd_generation: running_generation,
        configuration_digest: digest("runtime-config").to_string(),
        ports_digest: digest("runtime-ports").to_string(),
        max_active_runs: usize::from(identity.resources.max_concurrent_turns),
    };
    let intuition_request = value.inputs.intuition_request.clone();
    let episode_id = value.request.run_id.clone();
    let run_snapshot_digest = value.request.snapshot.digest();
    let outcome = runner
        .prepare_for_composition(&composition, value.request, value.inputs)
        .await?;
    anyhow::ensure!(
        matches!(&outcome, AgentdIntelligenceProductOutcomeV1::Ready(_)),
        "existing signed owner fixture must actually prepare Ready"
    );
    Ok(ParityAdmissionCanonicalFixture {
        outcome,
        intuition_request,
        episode_id,
        run_snapshot_digest,
    })
}
