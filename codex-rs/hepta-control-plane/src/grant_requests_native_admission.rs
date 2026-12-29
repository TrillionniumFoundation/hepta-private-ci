//! Validate the complete native reply before reconstructing any public object.
//! Error witnesses must prove their original predecessors; success must name
//! the first matching original row and echo every projected request field.
use super::super::GrantRequestV1;
use super::super::PlannerError;
use super::codec;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

fn equal_digest(source: &[u8], left: usize, right: usize) -> bool {
    source[left..left + 32] == source[right..right + 32]
}
fn condition(source: &[u8], stage: u64) -> bool {
    let word = |at| codec::word(source, at);
    match stage {
        1 => equal_digest(source, 128, 160),
        2 => word(16) >= word(24),
        3 => word(16) < word(32),
        4 => word(48) == 0,
        5 => word(56) == 0,
        6 => word(64) == 0,
        7 => equal_digest(source, 192, 224),
        8 => word(72) == 0,
        9 => equal_digest(source, 256, 288),
        10 => equal_digest(source, 320, 352),
        11 => word(80) == 0,
        12 => equal_digest(source, 384, 160),
        13 => equal_digest(source, 416, 160),
        14 => equal_digest(source, 448, 352),
        15 => equal_digest(source, 480, 288),
        16 => equal_digest(source, 512, 544),
        17 => equal_digest(source, 576, 608),
        18 => equal_digest(source, 640, 672),
        19 => word(112) == word(104),
        20 => equal_digest(source, 704, 736),
        21 => equal_digest(source, 768, 800),
        22 => word(16) < word(40) && word(16) < word(32),
        23 => word(88) == 1,
        24 => word(96) == 1,
        _ => false,
    }
}
fn candidate_matches(source: &[u8], index: usize) -> bool {
    let at = codec::CANDIDATES + index * codec::CANDIDATE_STRIDE;
    source[at..at + 136] == source[832..968] && equal_digest(source, at + 272, 968)
}
fn status_for_error(stage: u64) -> u64 {
    match stage {
        2 => 2,
        3 | 22 => 3,
        4..=6 => 4,
        23 => 5,
        _ => 1,
    }
}
fn planner_error(stage: u64) -> PlannerError {
    match stage {
        2 => PlannerError::InvalidTime("clock precedes snapshot collection"),
        3 | 22 => PlannerError::SnapshotExpired,
        4..=6 => PlannerError::IncompleteSnapshot,
        23 => PlannerError::NoAdvisoryChoice,
        _ => PlannerError::PreparedPlanMismatch,
    }
}
fn id(reply: &[u8], at: usize) -> Result<StableId, &'static str> {
    let length = usize::try_from(codec::word(reply, at)).map_err(|_| "grant identifier length")?;
    if !(1..=128).contains(&length)
        || reply[at + 8 + length..at + 136]
            .iter()
            .any(|value| *value != 0)
    {
        return Err("grant identifier shape");
    }
    let value = std::str::from_utf8(&reply[at + 8..at + 8 + length])
        .map_err(|_| "grant identifier encoding")?;
    StableId::new(value).map_err(|_| "grant identifier domain")
}
fn digest(reply: &[u8], at: usize) -> Digest32 {
    let mut bytes = [0; 32];
    bytes.copy_from_slice(&reply[at..at + 32]);
    Digest32::from_array(bytes)
}
pub(super) fn decode(
    source: &[u8],
    reply: &[u8],
) -> Result<Result<Vec<GrantRequestV1>, PlannerError>, &'static str> {
    if source.len() != codec::SOURCE || reply.len() != codec::REPLY {
        return Err("grant reply frame");
    }
    if codec::word(reply, 0) != 1
        || reply[40..64].iter().any(|value| *value != 0)
        || reply[64..codec::REQUESTS] != *source
    {
        return Err("grant header, authority or complete input echo");
    }
    let count = usize::try_from(codec::word(source, 8)).map_err(|_| "grant candidate count")?;
    if count > 128 {
        return Err("original sealed candidate count");
    }
    let status = codec::word(reply, 8);
    let stage = codec::word(reply, 16);
    if status != 0 {
        if !(1..=25).contains(&stage)
            || status != status_for_error(stage)
            || codec::word(reply, 24) != 0
            || codec::word(reply, 32) != 0
            || reply[codec::REQUESTS..].iter().any(|value| *value != 0)
            || !(1..stage).all(|prior| condition(source, prior))
        {
            return Err("grant first-error witness or zero error body");
        }
        if stage == 25 {
            if (0..count).any(|index| candidate_matches(source, index)) {
                return Err("grant false no-matching-candidate witness");
            }
        } else if condition(source, stage) {
            return Err("grant false failed-condition witness");
        }
        return Ok(Err(planner_error(stage)));
    }
    if stage != 0 || !(1..=24).all(|prior| condition(source, prior)) {
        return Err("grant success predecessors");
    }
    let selected = usize::try_from(codec::word(reply, 24)).map_err(|_| "grant selected row")?;
    if selected == 0
        || selected > count
        || !candidate_matches(source, selected - 1)
        || (0..selected - 1).any(|index| candidate_matches(source, index))
    {
        return Err("grant first matching original candidate");
    }
    let at = codec::CANDIDATES + (selected - 1) * codec::CANDIDATE_STRIDE;
    let requests = usize::try_from(codec::word(reply, 32)).map_err(|_| "grant request count")?;
    if requests > 64 || codec::word(source, at + 304) != requests as u64 {
        return Err("grant complete payload count");
    }
    for index in 0..requests {
        let row = codec::REQUESTS + index * codec::REQUEST_STRIDE;
        let payload = at + 312 + index * 32;
        for (from, to, length) in [
            (at + 136, row, 136),
            (at, row + 136, 136),
            (at + 272, row + 272, 32),
            (payload, row + 304, 32),
            (640, row + 336, 32),
            (384, row + 368, 32),
            (768, row + 400, 32),
            (40, row + 432, 8),
        ] {
            if reply[to..to + length] != source[from..from + length] {
                return Err("grant projected field differs from original candidate or receipt");
            }
        }
    }
    if reply[codec::REQUESTS + requests * codec::REQUEST_STRIDE..]
        .iter()
        .any(|value| *value != 0)
    {
        return Err("grant inactive request rows");
    }
    // No object is returned before every row and all preceding constraints
    // are admitted. Fields below are decoded from the verified native reply.
    let mut result = Vec::with_capacity(requests);
    for index in 0..requests {
        let row = codec::REQUESTS + index * codec::REQUEST_STRIDE;
        result.push(GrantRequestV1 {
            operation_id: id(reply, row)?,
            candidate_id: id(reply, row + 136)?,
            plan_digest: digest(reply, row + 272),
            final_payload_digest: digest(reply, row + 304),
            objective_digest: digest(reply, row + 336),
            snapshot_digest: digest(reply, row + 368),
            revocation_frontier_digest: digest(reply, row + 400),
            expires_at_micros: codec::word(reply, row + 432),
        });
    }
    Ok(Ok(result))
}
