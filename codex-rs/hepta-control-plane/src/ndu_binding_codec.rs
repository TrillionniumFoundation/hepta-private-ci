//! Fixed input transport; no ordering or candidate-set decisions occur here.
use super::super::NduPlanEvaluationInputV1;
use codex_hepta_types::StableId;

pub(super) const SOURCE: usize = 52_552;
pub(super) const BODY: usize = 52_616;
pub(super) const REPLY: usize = 57_744;
pub(super) const WORK: usize = 4_096;
const BASES: [usize; 3] = [328, 17_736, 35_144];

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
pub(super) fn groups(input: &NduPlanEvaluationInputV1) -> [&[StableId]; 3] {
    [
        &input.evaluated_candidate_ids,
        &input.rejected_candidate_ids,
        &input.pareto_candidate_ids,
    ]
}
pub(super) fn encode(input: &NduPlanEvaluationInputV1) -> Vec<u8> {
    let mut source = vec![0; SOURCE];
    put(&mut source, 0, 1);
    for (group, values) in groups(input).into_iter().enumerate() {
        put(&mut source, 8 + group * 8, values.len() as u64);
        if values.len() <= 128 {
            for (index, value) in values.iter().enumerate() {
                id(&mut source, BASES[group] + index * 136, value);
            }
        }
    }
    put(&mut source, 32, u64::from(input.disposition.tag()));
    put(
        &mut source,
        40,
        u64::from(input.advisory_candidate_id.is_some()),
    );
    put(&mut source, 48, input.body_generation.get());
    for (index, digest) in [
        input.objective_digest,
        input.evaluation_policy_digest,
        input.evaluation_digest,
        input.uncertainty_digest,
    ]
    .into_iter()
    .enumerate()
    {
        source[64 + index * 32..96 + index * 32].copy_from_slice(digest.as_array());
    }
    if let Some(advisory) = &input.advisory_candidate_id {
        id(&mut source, 192, advisory);
    }
    source
}
pub(super) fn invoke(source: &[u8]) -> Result<Vec<u8>, &'static str> {
    let mut output = vec![0xa5; REPLY];
    let mut work = vec![0x5a; WORK];
    let written = codex_utils_hia_native::control_ndu_binding(source, &mut output, &mut work)
        .map_err(|_| "native invocation")?;
    if usize::try_from(written).ok() != Some(REPLY) {
        return Err("native reply extent");
    }
    Ok(output)
}
