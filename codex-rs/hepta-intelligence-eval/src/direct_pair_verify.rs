//! Direct paired observation admission through the existing signed-evidence verifier.
//!
//! This checks a supplied activated trust snapshot. The actual host must obtain
//! its current owner/trust/source state before use and after comparison. It is
//! not a source grant, a deployed Observer service, or a ProductQualification.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::verify_signed_actor_separation;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::ProductArtifactPairV1;
use crate::direct_pair_codec::direct_pair_observer_signing_payload_v1;
use crate::direct_pair_codec::direct_pair_original_bytes_v1;
use crate::direct_pair_codec::direct_pair_plan_signing_payload_v1;
use crate::direct_pair_codec::nonzero;
use crate::direct_pair_types::*;

type Error = DirectPairErrorV1;

fn physical_count(
    counts: &mut DirectPairPhysicalCountsV1,
    state: DirectPairPhysicalStateV1,
) -> Result<(), Error> {
    let count = match state {
        DirectPairPhysicalStateV1::NotStarted => &mut counts.not_started,
        DirectPairPhysicalStateV1::Completed => &mut counts.completed,
        DirectPairPhysicalStateV1::Failed => &mut counts.failed,
        DirectPairPhysicalStateV1::TimedOut => &mut counts.timed_out,
        DirectPairPhysicalStateV1::Cancelled => &mut counts.cancelled,
        DirectPairPhysicalStateV1::Indeterminate => &mut counts.indeterminate,
    };
    *count = count.checked_add(1).ok_or(Error::Arithmetic)?;
    Ok(())
}

fn arm_quality(
    row: &DirectPairArmV1,
    rule: DirectPairFailureRuleV1,
) -> Result<Option<bool>, Error> {
    for digest in [row.original_run_digest, row.original_output_digest]
        .into_iter()
        .flatten()
    {
        nonzero(digest, "original arm identity")?;
    }
    match row.physical {
        DirectPairPhysicalStateV1::NotStarted => {
            if row.original_run_digest.is_some() || row.original_output_digest.is_some() {
                return Err(Error::Binding("not-started execution receipt"));
            }
        }
        DirectPairPhysicalStateV1::Completed => {
            if row.original_run_digest.is_none() || row.original_output_digest.is_none() {
                return Err(Error::Binding("completed execution original missing"));
            }
        }
        DirectPairPhysicalStateV1::Failed | DirectPairPhysicalStateV1::TimedOut => {
            if row.original_run_digest.is_none() {
                return Err(Error::Binding("known failure needs original execution"));
            }
        }
        DirectPairPhysicalStateV1::Cancelled | DirectPairPhysicalStateV1::Indeterminate => {}
    }
    let DirectPairQualityV1::Observed { accepted } = &row.quality else {
        return Ok(None);
    };
    match row.physical {
        DirectPairPhysicalStateV1::Completed => Ok(Some(*accepted)),
        DirectPairPhysicalStateV1::Failed | DirectPairPhysicalStateV1::TimedOut
            if rule == DirectPairFailureRuleV1::ObservedDeadlineFailureIsZero && !*accepted =>
        {
            Ok(Some(false))
        }
        _ => Err(Error::Binding("unobserved or unregistered failure score")),
    }
}

struct CostRead {
    complete: bool,
    totals: Vec<(StableId, u128)>,
    receipts: BTreeSet<[u8; 32]>,
}

fn costs(
    axes: &[DirectPairCostAxisV1],
    values: &[DirectPairMeasuredCostV1],
) -> Result<CostRead, Error> {
    if axes.len() != values.len() {
        return Err(Error::Binding("exact cost axis coverage"));
    }
    let mut read = CostRead {
        complete: true,
        totals: Vec::new(),
        receipts: BTreeSet::new(),
    };
    for (axis, value) in axes.iter().zip(values) {
        if value.axis_id != axis.axis_id {
            return Err(Error::Binding("cost axis order or identity"));
        }
        if let Some(receipt) = value.original_receipt_digest {
            nonzero(receipt, "cost original receipt")?;
            read.receipts.insert(*receipt.as_array());
        }
        if let Some(amount) = value.amount {
            if amount > axis.maximum_batch_amount || value.original_receipt_digest.is_none() {
                return Err(Error::Binding("cost bound or original receipt"));
            }
            read.totals.push((axis.axis_id.clone(), amount));
        } else if value.scope_complete {
            return Err(Error::Binding("unknown cost declared complete"));
        }
        read.complete &= value.scope_complete
            && value.amount.is_some()
            && value.original_receipt_digest.is_some();
    }
    if !read.complete {
        read.totals.clear();
    }
    Ok(read)
}

pub fn verify_direct_pair_observations_v1(
    plan: &DirectPairPlanV1,
    artifacts: ProductArtifactPairV1<'_>,
    original: &DirectPairOriginalV1,
    evidence: &DirectPairAttestationsV1,
    trust: &ActivatedLearningTrustV1,
    now: u64,
) -> Result<DirectPairReadbackV1, Error> {
    verify_direct_pair_observations_at_v1(
        plan,
        artifacts,
        original,
        evidence,
        trust,
        crate::DirectPairVerificationTimeV1::unix_seconds(now),
    )
}

/// Verify with explicit observation seconds and the actual signed-evidence
/// clock. The native caller derives both from one owner clock sample; it never
/// rewrites a signed timestamp to fit the library's compatibility convention.
pub fn verify_direct_pair_observations_at_v1(
    plan: &DirectPairPlanV1,
    artifacts: ProductArtifactPairV1<'_>,
    original: &DirectPairOriginalV1,
    evidence: &DirectPairAttestationsV1,
    trust: &ActivatedLearningTrustV1,
    time: crate::DirectPairVerificationTimeV1,
) -> Result<DirectPairReadbackV1, Error> {
    let now = time.evidence_at();
    let plan_payload = direct_pair_plan_signing_payload_v1(plan)?;
    let original_bytes = direct_pair_original_bytes_v1(original)?;
    if artifacts.baseline.identity() != plan.parent
        || artifacts.candidate.identity() != plan.candidate
        || original.plan_digest != plan.digest
        || original.tasks.len() != plan.request.tasks.len()
        || original.observed_at == 0
        || original.observed_at > time.observation_unix_seconds()
        || original.parent_batch_call_id != plan.request.parent_batch_call_id
        || original.candidate_batch_call_id != plan.request.candidate_batch_call_id
    {
        return Err(Error::Binding(
            "actual pair, plan, cohort or observation time",
        ));
    }
    for digest in [
        original.execution_claim_digest,
        original.observer_request_digest,
        original.execution_manifest_digest,
    ] {
        nonzero(digest, "original execution/observer binding")?;
    }
    for digest in [
        original.parent_batch_receipt_digest,
        original.candidate_batch_receipt_digest,
    ]
    .into_iter()
    .flatten()
    {
        nonzero(digest, "batch receipt")?;
    }
    if original.parent_batch_receipt_digest.is_some()
        && original.parent_batch_receipt_digest == original.candidate_batch_receipt_digest
    {
        return Err(Error::Binding("two arms reuse one execution receipt"));
    }
    let verifier = trust.verifier();
    let generator = verifier.verify(
        LearningEvidenceRoleV1::Generator,
        &evidence.generator_plan,
        &plan_payload,
        now,
    )?;
    let evaluator = verifier.verify(
        LearningEvidenceRoleV1::Evaluator,
        &evidence.evaluator_plan,
        &plan_payload,
        now,
    )?;
    let observer_payload = direct_pair_observer_signing_payload_v1(original)?;
    let observer = verifier.verify(
        LearningEvidenceRoleV1::Observer,
        &evidence.observer_outcomes,
        &observer_payload,
        now,
    )?;
    if generator.principal().principal_id != plan.request.generator_id
        || evaluator.principal().principal_id != plan.request.evaluator_id
        || observer.principal().principal_id != plan.request.observer_id
    {
        return Err(Error::Binding("frozen evidence actors"));
    }
    verify_signed_actor_separation(&generator, &evaluator, now)?;
    verify_signed_actor_separation(&generator, &observer, now)?;
    verify_signed_actor_separation(&evaluator, &observer, now)?;
    for verified in [&generator, &evaluator, &observer] {
        verified.revalidate_current(verifier, now)?;
    }

    let mut calls = BTreeSet::from([
        original.parent_batch_call_id.clone(),
        original.candidate_batch_call_id.clone(),
    ]);
    let mut parent_physical = DirectPairPhysicalCountsV1::default();
    let mut candidate_physical = DirectPairPhysicalCountsV1::default();
    let mut components = BTreeMap::<[u8; 32], DirectPairComponentCountsV1>::new();
    let mut observed_pairs = 0_u32;
    for (task, result) in plan.request.tasks.iter().zip(&original.tasks) {
        if result.task_id != task.task_id {
            return Err(Error::Binding("task manifest order or identity"));
        }
        for (arm, artifact, call) in [
            (&result.parent, plan.parent, &task.parent_call_id),
            (&result.candidate, plan.candidate, &task.candidate_call_id),
        ] {
            if &arm.call_id != call
                || arm.input_digest != task.input_digest
                || arm.environment_digest != task.environment_digest
                || arm.artifact != artifact
                || !calls.insert(arm.call_id.clone())
            {
                return Err(Error::Binding("arm input/environment/artifact/call"));
            }
        }
        physical_count(&mut parent_physical, result.parent.physical)?;
        physical_count(&mut candidate_physical, result.candidate.physical)?;
        let old = arm_quality(&result.parent, plan.request.failure_rule)?;
        let new = arm_quality(&result.candidate, plan.request.failure_rule)?;
        if let (Some(old), Some(new)) = (old, new) {
            observed_pairs = observed_pairs.checked_add(1).ok_or(Error::Arithmetic)?;
            let row = components.entry(*task.component_id.as_array()).or_insert(
                DirectPairComponentCountsV1 {
                    component_id: task.component_id,
                    tasks: 0,
                    parent_accepted: 0,
                    candidate_accepted: 0,
                },
            );
            row.tasks = row.tasks.checked_add(1).ok_or(Error::Arithmetic)?;
            row.parent_accepted = row
                .parent_accepted
                .checked_add(u32::from(old))
                .ok_or(Error::Arithmetic)?;
            row.candidate_accepted = row
                .candidate_accepted
                .checked_add(u32::from(new))
                .ok_or(Error::Arithmetic)?;
        }
    }
    let parent_cost = costs(&plan.request.cost_axes, &original.parent_costs)?;
    let candidate_cost = costs(&plan.request.cost_axes, &original.candidate_costs)?;
    let common_cost = costs(&plan.request.cost_axes, &original.common_costs)?;
    if !parent_cost.receipts.is_disjoint(&candidate_cost.receipts)
        || !parent_cost.receipts.is_disjoint(&common_cost.receipts)
        || !candidate_cost.receipts.is_disjoint(&common_cost.receipts)
    {
        return Err(Error::Binding(
            "one cost receipt reused across measured owners",
        ));
    }
    let complete_cost = parent_cost.complete
        && candidate_cost.complete
        && common_cost.complete
        && original.parent_batch_receipt_digest.is_some()
        && original.candidate_batch_receipt_digest.is_some();
    let planned_tasks = u32::try_from(plan.request.tasks.len()).map_err(|_| Error::Arithmetic)?;
    let missing_pairs = planned_tasks
        .checked_sub(observed_pairs)
        .ok_or(Error::Arithmetic)?;
    let usability = match (missing_pairs == 0, complete_cost) {
        (true, true) => DirectPairUsabilityV1::CompleteScopedObservations,
        (false, true) => DirectPairUsabilityV1::MissingQuality,
        (true, false) => DirectPairUsabilityV1::IncompleteCost,
        (false, false) => DirectPairUsabilityV1::MissingQualityAndCost,
    };
    let components = if usability == DirectPairUsabilityV1::CompleteScopedObservations {
        components.into_values().collect()
    } else {
        Vec::new()
    };
    let mut authentication = b"hepta.direct-pair.authentication.v1\0".to_vec();
    authentication.extend_from_slice(trust.distribution_digest().as_array());
    for signed in [
        &evidence.generator_plan,
        &evidence.evaluator_plan,
        &evidence.observer_outcomes,
    ] {
        authentication.extend_from_slice(&signed.signing_bytes());
        authentication.extend_from_slice(&signed.signature);
    }
    Ok(DirectPairReadbackV1 {
        plan_digest: plan.digest,
        original_digest: Digest32::of_bytes(&original_bytes),
        trust_distribution_digest: trust.distribution_digest(),
        authentication_digest: Digest32::of_bytes(&authentication),
        usability,
        planned_tasks,
        parent_physical,
        candidate_physical,
        observed_pairs,
        missing_pairs,
        components,
        parent_cost_totals: parent_cost.totals,
        candidate_cost_totals: candidate_cost.totals,
        authority: AuthorityPosture::DENY_ALL,
        end_to_end_cost_complete: false,
        full_lifecycle_net_utility_established: false,
        production_reward_authorized: false,
    })
}
