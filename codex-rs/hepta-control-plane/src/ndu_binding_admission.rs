//! Complete reply constraints are checked before moving any original object.
use super::super::NduPlanEvaluationInputV1;
use super::super::PlannerError;
use super::super::PlanningEvaluationDispositionV1;
use super::codec;
use super::codec::BODY;
use super::codec::REPLY;
use super::codec::SOURCE;
use super::codec::word;
use codex_hepta_types::StableId;

type Admission<T> = Result<T, &'static str>;
pub(super) type Order = [Vec<usize>; 3];

fn zero(bytes: &[u8]) -> bool {
    bytes.iter().all(|byte| *byte == 0)
}
fn permutation(values: &[StableId], body: &[u8]) -> Admission<Vec<usize>> {
    if values.len() > 128 || !zero(&body[values.len() * 8..]) {
        return Err("permutation extent");
    }
    let mut seen = vec![false; values.len()];
    let mut order = Vec::with_capacity(values.len());
    for index in 0..values.len() {
        let source = word(body, index * 8)
            .checked_sub(1)
            .ok_or("zero source index")?;
        let source = usize::try_from(source).map_err(|_| "source index conversion")?;
        let slot = seen.get_mut(source).ok_or("source index range")?;
        if *slot {
            return Err("source index repeated");
        }
        *slot = true;
        order.push(source);
    }
    for pair in order.windows(2) {
        let left = &values[pair[0]];
        let right = &values[pair[1]];
        if left > right || (left == right && pair[0] >= pair[1]) {
            return Err("canonical stable order");
        }
    }
    Ok(order)
}
fn membership(values: &[StableId], order: &[usize], key: &StableId, bound: u64) -> Admission<bool> {
    let bound = usize::try_from(bound).map_err(|_| "lower-bound conversion")?;
    if bound > order.len()
        || (bound > 0 && &values[order[bound - 1]] >= key)
        || (bound < order.len() && &values[order[bound]] < key)
    {
        return Err("lower-bound neighbors");
    }
    Ok(bound < order.len() && &values[order[bound]] == key)
}
fn group_relations(input: &NduPlanEvaluationInputV1, order: &Order, body: &[u8]) -> Admission<u64> {
    let groups = codec::groups(input);
    let mut mask = 0;
    for group in 1..=2 {
        let region = &body[3_072 + (group - 1) * 1_024..4_096 + (group - 1) * 1_024];
        if !zero(&region[groups[group].len() * 8..]) {
            return Err("membership padding");
        }
        for (rank, source) in order[group].iter().enumerate() {
            let present = membership(
                groups[0],
                &order[0],
                &groups[group][*source],
                word(region, rank * 8),
            )?;
            if (group == 1 && present) || (group == 2 && !present) {
                mask |= 1 << (group - 1);
            }
        }
    }
    Ok(mask)
}
pub(super) fn decode(
    input: &NduPlanEvaluationInputV1,
    source: &[u8],
    output: &[u8],
) -> Admission<Result<Order, PlannerError>> {
    if source.len() != SOURCE
        || output.len() != REPLY
        || source != codec::encode(input)
        || &output[64..BODY] != source
        || word(output, 0) != 1
        || word(output, 24) != 0
        || word(output, 56) != 0
    {
        return Err("reply frame or complete input echo");
    }
    let groups = codec::groups(input);
    for (group, values) in groups.iter().enumerate() {
        if word(output, 32 + group * 8) != values.len() as u64 {
            return Err("reply count");
        }
    }
    let status = word(output, 8);
    let witness = word(output, 16);
    let body = &output[BODY..];
    let digests = [
        (input.objective_digest, "NDU objective"),
        (input.evaluation_policy_digest, "NDU policy"),
        (input.evaluation_digest, "NDU evaluation"),
        (input.uncertainty_digest, "NDU uncertainty"),
    ];
    if let Some((index, (_, name))) = digests
        .iter()
        .enumerate()
        .find(|(_, (digest, _))| digest.is_zero())
    {
        if status != (index + 1) as u64 || witness != 0 || !zero(body) {
            return Err("digest first-error witness");
        }
        return Ok(Err(PlannerError::EmptyDigest(name)));
    }
    if groups[0].len().saturating_add(groups[1].len()) > 128 || groups[2].len() > 128 {
        if status != 5 || witness != 0 || !zero(body) {
            return Err("projection bound witness");
        }
        return Ok(Err(PlannerError::LimitExceeded("NDU candidate projection")));
    }
    if (1..=5).contains(&status) {
        return Err("false prefix error");
    }
    let mut order: Order = std::array::from_fn(|_| Vec::new());
    for group in 0..3 {
        order[group] = permutation(groups[group], &body[group * 1_024..(group + 1) * 1_024])?;
    }
    for group in 0..3 {
        if let Some((index, pair)) = order[group]
            .windows(2)
            .enumerate()
            .find(|(_, pair)| groups[group][pair[0]] == groups[group][pair[1]])
        {
            if status != (6 + group) as u64
                || witness != (index + 2) as u64
                || !zero(&body[3_072..])
            {
                return Err("duplicate first-error witness");
            }
            return Ok(Err(PlannerError::DuplicateCandidate(
                groups[group][pair[0]].to_string(),
            )));
        }
    }
    if (6..=8).contains(&status) {
        return Err("false duplicate error");
    }
    let mask = group_relations(input, &order, body)?;
    if mask != 0 {
        if status != 9 || witness != mask || word(body, 5_120) != 0 {
            return Err("candidate-set witness");
        }
        return Ok(Err(PlannerError::EvaluationCandidateSetMismatch));
    }
    if status == 9 || witness != 0 {
        return Err("false set error or unused witness");
    }
    let advisory_member = if let Some(advisory) = &input.advisory_candidate_id {
        membership(groups[2], &order[2], advisory, word(body, 5_120))?
    } else {
        if word(body, 5_120) != 0 {
            return Err("absent advisory index");
        }
        false
    };
    let valid = match input.disposition {
        PlanningEvaluationDispositionV1::InfeasibleExplicitAbstain => {
            advisory_member
                && groups[2].len() == 1
                && input
                    .advisory_candidate_id
                    .as_ref()
                    .is_some_and(|id| id.as_str() == "abstain")
        }
        PlanningEvaluationDispositionV1::UniqueParetoRecommendation => {
            advisory_member && groups[2].len() == 1
        }
        PlanningEvaluationDispositionV1::ScalarizedRecommendation => advisory_member,
        PlanningEvaluationDispositionV1::ParetoSetRequiresSlowPath
        | PlanningEvaluationDispositionV1::ScalarizationTieRequiresSlowPath => {
            input.advisory_candidate_id.is_none() && !groups[2].is_empty()
        }
    };
    match (valid, status) {
        (true, 0) => Ok(Ok(order)),
        (false, 10) => Ok(Err(PlannerError::EvaluationDispositionMismatch)),
        _ => Err("disposition status"),
    }
}
