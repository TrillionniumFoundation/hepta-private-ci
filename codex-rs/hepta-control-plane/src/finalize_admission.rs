//! Check the complete reply before constructing any original receipt.
use super::super::GlobalStateSnapshotV1;
use super::super::NduPlanEvaluationV1;
use super::super::PlannerError;
use super::super::PlanningEvaluationDispositionV1;
use super::super::PreparedPlanInputV1;
use super::super::SearchDisclosureV1;
use super::codec;
use super::codec::BODY;
use super::codec::REPLY;
use super::codec::SOURCE;
use super::codec::word;
use codex_hepta_types::StableId;

type Admission<T> = Result<T, &'static str>;

#[derive(Debug, Eq, PartialEq)]
pub(super) struct Decision {
    pub(super) chosen: Option<usize>,
    pub(super) disclosure: SearchDisclosureV1,
}
fn require(value: bool, message: &'static str) -> Admission<()> {
    if value { Ok(()) } else { Err(message) }
}
fn zero(bytes: &[u8]) -> bool {
    bytes.iter().all(|byte| *byte == 0)
}
fn prefix(source: &[u8]) -> Option<(u64, PlannerError)> {
    let same = |left: usize, right: usize| source[left..left + 32] == source[right..right + 32];
    let q = |at| word(source, at);
    if !same(160, 192) {
        return Some((1, PlannerError::PreparedPlanMismatch));
    }
    if q(8) < q(16) {
        return Some((
            2,
            PlannerError::InvalidTime("clock precedes snapshot collection"),
        ));
    }
    if q(8) >= q(24) {
        return Some((3, PlannerError::SnapshotExpired));
    }
    if q(32) != 0 || q(40) != 0 || q(48) != 0 {
        return Some((4, PlannerError::IncompleteSnapshot));
    }
    if q(8) >= q(56) {
        return Some((5, PlannerError::SnapshotExpired));
    }
    if !same(224, 256)
        || !same(288, 320)
        || q(64) != 0
        || !same(352, 160)
        || !same(416, 384)
        || q(88) != q(80)
        || !same(512, 480)
        || !same(576, 544)
    {
        return Some((6, PlannerError::PreparedPlanMismatch));
    }
    if !same(608, 640) || !same(704, 672) || q(72) != 0 {
        return Some((7, PlannerError::EvaluationBindingMismatch));
    }
    if !same(448, 416) {
        return Some((8, PlannerError::MixedObjective));
    }
    if q(96) != q(88) {
        return Some((9, PlannerError::MixedBodyGeneration));
    }
    None
}
fn membership<'a>(
    mut values: impl ExactSizeIterator<Item = &'a StableId> + DoubleEndedIterator,
    key: &StableId,
    position: u64,
    last: bool,
) -> Admission<bool> {
    let expected = if last {
        values.rposition(|value| value == key)
    } else {
        values.position(|value| value == key)
    };
    require(
        position == expected.map_or(0, |index| (index + 1) as u64),
        "membership position or absence",
    )?;
    Ok(expected.is_some())
}
fn union_membership(
    evaluation: &NduPlanEvaluationV1,
    key: &StableId,
    position: u64,
) -> Admission<bool> {
    let expected = if let Some(index) = evaluation
        .evaluated_candidate_ids
        .iter()
        .position(|v| v == key)
    {
        (index + 1) as u64
    } else {
        evaluation
            .rejected_candidate_ids
            .iter()
            .position(|v| v == key)
            .map_or(0, |index| (129 + index) as u64)
    };
    require(
        position == expected,
        "candidate to original union membership",
    )?;
    Ok(expected != 0)
}
fn candidate_sets(
    prepared: &PreparedPlanInputV1,
    evaluation: &NduPlanEvaluationV1,
    body: &[u8],
) -> Admission<bool> {
    let counts = codec::counts(prepared, evaluation);
    for (group, count) in counts[..3].iter().enumerate() {
        require(
            zero(&body[group * 1_024 + count * 8..(group + 1) * 1_024]),
            "inactive membership rows",
        )?;
    }
    let mut valid = true;
    for (index, candidate) in prepared.feasible_candidates.iter().enumerate() {
        valid &= union_membership(evaluation, &candidate.candidate_id, word(body, index * 8))?;
    }
    for (group, values) in [
        &evaluation.evaluated_candidate_ids,
        &evaluation.rejected_candidate_ids,
    ]
    .into_iter()
    .enumerate()
    {
        for (index, key) in values.iter().enumerate() {
            valid &= membership(
                prepared
                    .feasible_candidates
                    .iter()
                    .map(|candidate| &candidate.candidate_id),
                key,
                word(body, (group + 1) * 1_024 + index * 8),
                false,
            )?;
        }
    }
    Ok(valid)
}
fn disposition(evaluation: &NduPlanEvaluationV1, body: &[u8]) -> Admission<bool> {
    let present = if let Some(advisory) = &evaluation.advisory_candidate_id {
        membership(
            evaluation.pareto_candidate_ids.iter(),
            advisory,
            word(body, 3_072),
            false,
        )?
    } else {
        require(word(body, 3_072) == 0, "absent advisory witness")?;
        false
    };
    Ok(match evaluation.disposition {
        PlanningEvaluationDispositionV1::InfeasibleExplicitAbstain => {
            present
                && evaluation.pareto_candidate_ids.len() == 1
                && evaluation
                    .advisory_candidate_id
                    .as_ref()
                    .is_some_and(|id| id.as_str() == "abstain")
        }
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation => {
            present && evaluation.pareto_candidate_ids.len() == 1
        }
        PlanningEvaluationDispositionV1::ScalarizedRecommendation => present,
        PlanningEvaluationDispositionV1::ParetoSetRequiresSlowPath
        | PlanningEvaluationDispositionV1::ScalarizationTieRequiresSlowPath => {
            evaluation.advisory_candidate_id.is_none()
                && !evaluation.pareto_candidate_ids.is_empty()
        }
    })
}
pub(super) fn decode(
    snapshot: &GlobalStateSnapshotV1,
    prepared: &PreparedPlanInputV1,
    evaluation: &NduPlanEvaluationV1,
    now_micros: u64,
    source: &[u8],
    output: &[u8],
) -> Admission<Result<Decision, PlannerError>> {
    let counts = codec::counts(prepared, evaluation);
    require(
        counts.iter().all(|count| *count <= 128),
        "typed input extent",
    )?;
    require(
        source.len() == SOURCE && output.len() == REPLY,
        "reply extent",
    )?;
    require(
        source == codec::encode(snapshot, prepared, evaluation, now_micros)
            && &output[64..BODY] == source
            && word(output, 0) == 1,
        "complete original object binding and input echo",
    )?;
    for (group, count) in counts.into_iter().enumerate() {
        require(word(output, 32 + group * 8) == count as u64, "reply count")?;
    }
    let status = word(output, 8);
    let body = &output[BODY..];
    if let Some((expected, error)) = prefix(source) {
        require(
            status == expected && zero(&output[16..32]) && zero(body),
            "ordered prefix error",
        )?;
        return Ok(Err(error));
    }
    require(!(1..=9).contains(&status), "false prefix error")?;
    if !candidate_sets(prepared, evaluation, body)? {
        require(
            status == 10 && zero(&output[16..32]) && zero(&body[3_072..]),
            "candidate set error",
        )?;
        return Ok(Err(PlannerError::EvaluationCandidateSetMismatch));
    }
    require(status != 10, "false candidate set error")?;
    if !disposition(evaluation, body)? {
        require(
            status == 11 && zero(&output[16..32]) && zero(&body[3_080..]),
            "disposition error",
        )?;
        return Ok(Err(PlannerError::EvaluationDispositionMismatch));
    }
    require(status != 11, "false disposition error")?;
    let chosen = if let Some(advisory) = &evaluation.advisory_candidate_id {
        if !membership(
            prepared
                .feasible_candidates
                .iter()
                .map(|candidate| &candidate.candidate_id),
            advisory,
            word(output, 16),
            true,
        )? {
            require(
                status == 12 && word(output, 24) == 0 && zero(&body[3_080..]),
                "absent selected candidate",
            )?;
            return Ok(Err(PlannerError::EvaluationCandidateSetMismatch));
        }
        Some(usize::try_from(word(output, 16) - 1).map_err(|_| "selected index conversion")?)
    } else {
        require(word(output, 16) == 0, "choice without advisory")?;
        None
    };
    require(status == 0, "unexpected success status")?;
    let disclosure = match word(output, 24) {
        21_001 => SearchDisclosureV1::BoundedCandidateSetOnly,
        21_002 => SearchDisclosureV1::UniqueParetoOnBoundedSet,
        21_003 => SearchDisclosureV1::ScalarizedBoundedSet,
        21_004 => SearchDisclosureV1::UnresolvedParetoFrontier,
        _ => return Err("disclosure tag"),
    };
    let expected = match evaluation.disposition {
        PlanningEvaluationDispositionV1::InfeasibleExplicitAbstain => {
            SearchDisclosureV1::BoundedCandidateSetOnly
        }
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation => {
            SearchDisclosureV1::UniqueParetoOnBoundedSet
        }
        PlanningEvaluationDispositionV1::ScalarizedRecommendation => {
            SearchDisclosureV1::ScalarizedBoundedSet
        }
        PlanningEvaluationDispositionV1::ParetoSetRequiresSlowPath
        | PlanningEvaluationDispositionV1::ScalarizationTieRequiresSlowPath => {
            SearchDisclosureV1::UnresolvedParetoFrontier
        }
    };
    require(disclosure == expected, "disclosure binding")?;
    if let Some(index) = chosen {
        require(
            &body[3_080..] == prepared.feasible_candidates[index].plan_digest.as_array(),
            "last candidate original plan digest",
        )?;
    } else {
        require(zero(&body[3_080..]), "absent choice digest")?;
    }
    Ok(Ok(Decision { chosen, disclosure }))
}
