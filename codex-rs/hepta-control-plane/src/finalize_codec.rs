//! Fixed transport of complete original digest recomputations and bounded IDs.
use super::super::GlobalStateSnapshotV1;
use super::super::NduPlanEvaluationV1;
use super::super::PreparedPlanInputV1;
use codex_hepta_types::StableId;

pub(super) const SOURCE: usize = 74_600;
pub(super) const BODY: usize = 74_664;
pub(super) const REPLY: usize = 77_776;
pub(super) const BASES: [usize; 4] = [872, 22_376, 39_784, 57_192];

pub(super) fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes([
        bytes[at],
        bytes[at + 1],
        bytes[at + 2],
        bytes[at + 3],
        bytes[at + 4],
        bytes[at + 5],
        bytes[at + 6],
        bytes[at + 7],
    ])
}
fn put(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn id(bytes: &mut [u8], at: usize, value: &StableId) {
    let value = value.as_str().as_bytes();
    put(bytes, at, value.len() as u64);
    bytes[at + 8..at + 8 + value.len()].copy_from_slice(value);
}
pub(super) fn counts(
    prepared: &PreparedPlanInputV1,
    evaluation: &NduPlanEvaluationV1,
) -> [usize; 4] {
    [
        prepared.feasible_candidates.len(),
        evaluation.evaluated_candidate_ids.len(),
        evaluation.rejected_candidate_ids.len(),
        evaluation.pareto_candidate_ids.len(),
    ]
}
pub(super) fn encode(
    snapshot: &GlobalStateSnapshotV1,
    prepared: &PreparedPlanInputV1,
    evaluation: &NduPlanEvaluationV1,
    now_micros: u64,
) -> Vec<u8> {
    let mut source = vec![0; SOURCE];
    let counts = counts(prepared, evaluation);
    let scalars = [
        1,
        now_micros,
        snapshot.collected_at_micros,
        snapshot.expires_at_micros,
        snapshot.missing_owner_ids.len() as u64,
        snapshot.stale_owner_ids.len() as u64,
        snapshot.unavailable_owner_ids.len() as u64,
        prepared.expires_at_micros,
        u64::from(prepared.authority.grants_any()),
        u64::from(evaluation.authority.grants_any()),
        snapshot.body_generation.get(),
        prepared.body_generation.get(),
        evaluation.body_generation.get(),
        counts[0] as u64,
        counts[1] as u64,
        counts[2] as u64,
        counts[3] as u64,
        u64::from(evaluation.disposition.tag()),
        u64::from(evaluation.advisory_candidate_id.is_some()),
        0,
    ];
    for (index, value) in scalars.into_iter().enumerate() {
        put(&mut source, index * 8, value);
    }
    let digests = [
        snapshot.snapshot_digest,
        super::super::digest_snapshot(snapshot),
        prepared.prepared_digest,
        super::super::digest_prepared_plan(prepared),
        prepared.candidate_set_digest,
        super::super::digest_candidates(&prepared.feasible_candidates),
        prepared.snapshot_digest,
        snapshot.objective_digest,
        prepared.objective_digest,
        evaluation.objective_digest,
        snapshot.configuration_digest,
        prepared.configuration_digest,
        snapshot.revocation_frontier_digest,
        prepared.revocation_frontier_digest,
        evaluation.binding_digest,
        super::super::digest_ndu_evaluation(evaluation),
        prepared.evaluation_policy_digest,
        evaluation.evaluation_policy_digest,
    ];
    for (index, digest) in digests.into_iter().enumerate() {
        source[160 + index * 32..192 + index * 32].copy_from_slice(digest.as_array());
    }
    if let Some(advisory) = &evaluation.advisory_candidate_id {
        id(&mut source, 736, advisory);
    }
    if counts[0] <= 128 {
        for (index, candidate) in prepared.feasible_candidates.iter().enumerate() {
            let at = BASES[0] + index * 168;
            id(&mut source, at, &candidate.candidate_id);
            source[at + 136..at + 168].copy_from_slice(candidate.plan_digest.as_array());
        }
    }
    let groups = [
        &evaluation.evaluated_candidate_ids,
        &evaluation.rejected_candidate_ids,
        &evaluation.pareto_candidate_ids,
    ];
    for (group, values) in groups.into_iter().enumerate() {
        if values.len() <= 128 {
            for (index, value) in values.iter().enumerate() {
                id(&mut source, BASES[group + 1] + index * 136, value);
            }
        }
    }
    source
}
pub(super) fn invoke(source: &[u8]) -> Result<Vec<u8>, &'static str> {
    let mut output = vec![0xa5; REPLY];
    let written = codex_utils_hia_native::control_finalize(source, &mut output, &mut [])
        .map_err(|_| "native invocation")?;
    if usize::try_from(written).ok() != Some(REPLY) {
        return Err("native reply extent");
    }
    Ok(output)
}
