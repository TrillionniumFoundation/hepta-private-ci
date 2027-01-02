//! Transport for the two validated public Prompt selection callers.
//!
//! Only unconstrained requests and the already validated, bounded factor-graph
//! projection use this boundary. Candidate comparison, admission, graph decisions,
//! and gain accumulation execute in HIA. The existing request validator and receipt
//! hash retain their original order and representation.

use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use super::CandidateDecision;
use super::CandidateDisposition;
use super::Error;
use super::OptimizationRequest;
use super::PromptPortfolioReceipt;
use super::digest_receipt;
use super::validate_request;

const CAP: usize = 1_048_576;
const HEADER: usize = 256;
const WORK_HEADER: usize = 544;
const CANDIDATE_BYTES: usize = 224;
const FACTOR_BYTES: usize = 136;
const EDGE_BYTES: usize = 280;
const PAGE: usize = 3_072;
const MAX_EDGES: usize = 262_144;
const MAGIC: u64 = 1_347_572_563;
const NONE: u64 = u64::MAX;

/// This is a transport/integration failure, not a new Prompt domain error.
#[derive(Debug, Eq, PartialEq)]
pub(crate) enum FrameError {
    PublicDomainInvariant,
    BufferContract,
    Native(String),
}

/// Only the two existing public paths may construct an invocation.
/// ValidatedFactorProjection means the original graph validation/query/omission
/// checks and construction of the two ordered sets have already succeeded.
/// Arbitrary internal hand-constructed unbounded sets are NOT routed here.
#[derive(Clone, Copy, Debug)]
pub(crate) enum PublicScope {
    Unconstrained,
    ValidatedFactorProjection,
}

struct Layout {
    n: usize,
    k: usize,
    conflicts: usize,
    substitutes: usize,
    edges: usize,
    work: usize,
    selected: usize,
    stats: usize,
    graph: usize,
    output: usize,
}

impl Layout {
    fn new(n: usize, conflicts: usize, substitutes: usize) -> Result<Self, FrameError> {
        let edges = conflicts
            .checked_add(substitutes)
            .ok_or(FrameError::PublicDomainInvariant)?;
        if n > 4_096 || edges > MAX_EDGES {
            return Err(FrameError::PublicDomainInvariant);
        }
        let k = n.min(128);
        let selected = HEADER + 8 * n;
        let stats = selected + 4 * k;
        let graph = stats + 64;
        let output = graph + 3 * edges;
        let work = WORK_HEADER + 156 * n + n.div_ceil(8) + 2 * k;
        if output > CAP || work > CAP || HEADER + CANDIDATE_BYTES * n > CAP {
            return Err(FrameError::BufferContract);
        }
        Ok(Self {
            n,
            k,
            conflicts,
            substitutes,
            edges,
            work,
            selected,
            stats,
            graph,
            output,
        })
    }
}

fn put64(raw: &mut [u8], at: usize, value: u64) {
    raw[at..at + 8].copy_from_slice(&value.to_le_bytes());
}

fn get64(raw: &[u8], at: usize) -> Result<u64, FrameError> {
    let bytes: [u8; 8] = raw
        .get(at..at + 8)
        .ok_or(FrameError::BufferContract)?
        .try_into()
        .map_err(|_| FrameError::BufferContract)?;
    Ok(u64::from_le_bytes(bytes))
}

fn get32(raw: &[u8], at: usize) -> Result<usize, FrameError> {
    let bytes: [u8; 4] = raw
        .get(at..at + 4)
        .ok_or(FrameError::BufferContract)?
        .try_into()
        .map_err(|_| FrameError::BufferContract)?;
    Ok(u32::from_le_bytes(bytes) as usize)
}

fn small(raw: &[u8], at: usize) -> Result<u32, FrameError> {
    let bytes = raw.get(at..at + 3).ok_or(FrameError::BufferContract)?;
    Ok(u32::from(bytes[0]) | u32::from(bytes[1]) << 8 | u32::from(bytes[2]) << 16)
}

fn require(value: bool) -> Result<(), FrameError> {
    if value {
        Ok(())
    } else {
        Err(FrameError::BufferContract)
    }
}

fn zeros(raw: &[u8], start: usize, stop: usize) -> Result<(), FrameError> {
    require(
        raw.get(start..stop)
            .ok_or(FrameError::BufferContract)?
            .iter()
            .all(|byte| *byte == 0),
    )
}

fn write_id(raw: &mut [u8], length_at: usize, bytes_at: usize, value: &StableId) {
    let bytes = value.as_str().as_bytes();
    // StableId's original invariant is 1..=128 ASCII bytes. No truncation.
    put64(raw, length_at, bytes.len() as u64);
    raw[bytes_at..bytes_at + bytes.len()].copy_from_slice(bytes);
}

/// A call-local metadata echo. It is not a content authenticator or an authority
/// token. Immutable Rust borrows below, rather than this digest, keep candidates
/// and all original graph pairs fixed between INIT and FINAL.
fn metadata_echo(request: &OptimizationRequest, layout: &Layout) -> Digest32 {
    let mut bytes = b"hepta.prompt-selection.transport-metadata.v1".to_vec();
    bytes.extend_from_slice(request.decision_id.as_str().as_bytes());
    bytes.extend_from_slice(request.objective_digest.as_array());
    bytes.extend_from_slice(request.registry_snapshot_digest.as_array());
    for value in [
        layout.n as u64,
        request.budget,
        request.maximum_selected as u64,
        layout.conflicts as u64,
        layout.substitutes as u64,
    ] {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    Digest32::of_bytes(&bytes)
}

fn header(
    raw: &mut Vec<u8>,
    width: usize,
    request: &OptimizationRequest,
    layout: &Layout,
    echo: Digest32,
    op: u64,
    offset: usize,
    page: usize,
    sequence: usize,
) {
    raw.clear();
    raw.resize(width, 0);
    for (at, value) in [
        (0, 1),
        (8, op),
        (16, layout.n as u64),
        (24, request.budget),
        (32, request.maximum_selected as u64),
        (40, layout.conflicts as u64),
        (48, layout.substitutes as u64),
        (56, offset as u64),
        (64, page as u64),
        (72, sequence as u64),
    ] {
        put64(raw, at, value);
    }
    raw[96..128].copy_from_slice(request.registry_snapshot_digest.as_array());
    raw[128..160].copy_from_slice(echo.as_array());
}

fn candidate_frame(
    raw: &mut Vec<u8>,
    request: &OptimizationRequest,
    layout: &Layout,
    echo: Digest32,
    op: u64,
    sequence: usize,
) {
    let offset = if op == 0 { 0 } else { layout.edges };
    header(
        raw,
        HEADER + CANDIDATE_BYTES * layout.n,
        request,
        layout,
        echo,
        op,
        offset,
        0,
        sequence,
    );
    for (index, candidate) in request.candidates.iter().enumerate() {
        let at = HEADER + CANDIDATE_BYTES * index;
        write_id(raw, at, at + 96, &candidate.candidate_id);
        put64(raw, at + 8, candidate.expected_gain.raw() as u64);
        put64(raw, at + 16, candidate.cost);
        raw[at + 24] = u8::from(candidate.admitted);
        raw[at + 25] = u8::from(candidate.legal);
        raw[at + 32..at + 64].copy_from_slice(candidate.registry_digest.as_array());
        raw[at + 64..at + 96].copy_from_slice(candidate.support_digest.as_array());
    }
}

fn factor_input(work: &mut [u8], request: &OptimizationRequest) {
    for (index, candidate) in request.candidates.iter().enumerate() {
        let at = WORK_HEADER + FACTOR_BYTES * index;
        write_id(work, at, at + 8, &candidate.factor_id);
    }
}

fn factor_input_unchanged(work: &[u8], request: &OptimizationRequest) -> Result<(), FrameError> {
    for (index, candidate) in request.candidates.iter().enumerate() {
        let at = WORK_HEADER + FACTOR_BYTES * index;
        let id = candidate.factor_id.as_str().as_bytes();
        require(get64(work, at)? == id.len() as u64)?;
        require(&work[at + 8..at + 8 + id.len()] == id)?;
        zeros(work, at + 8 + id.len(), at + FACTOR_BYTES)?;
    }
    Ok(())
}

struct Reply {
    phase: u64,
    error: u64,
    error_index: u64,
    selected: usize,
    emitted: [usize; 2],
}

/// Validate echo/progress, not business comparisons. Each caller-computed offset
/// and sequence must match exactly; returned values never determine the loop bound.
fn reply(
    raw: &[u8],
    work: &[u8],
    request: &OptimizationRequest,
    layout: &Layout,
    echo: Digest32,
    consumed: usize,
    sequence: usize,
    previous: [usize; 2],
    terminal_allowed: bool,
) -> Result<Reply, FrameError> {
    require(raw.len() == layout.output && work.len() == layout.work)?;
    let phase = get64(raw, 8)?;
    let error = get64(raw, 16)?;
    let error_index = get64(raw, 24)?;
    let selected = usize::try_from(get64(raw, 88)?).map_err(|_| FrameError::BufferContract)?;
    require((1..=3).contains(&phase))?;
    require(phase != 2 || terminal_allowed)?;
    require(selected <= layout.k && selected <= request.maximum_selected)?;
    for (at, value) in [
        (0, 1),
        (32, layout.n as u64),
        (40, layout.conflicts as u64),
        (48, layout.substitutes as u64),
        (56, consumed as u64),
        (80, sequence as u64),
        (160, layout.output as u64),
        (168, layout.work as u64),
    ] {
        require(get64(raw, at)? == value)?;
    }
    require(&raw[96..128] == echo.as_array())?;
    require(&raw[128..160] == request.registry_snapshot_digest.as_array())?;
    zeros(raw, 176, HEADER)?;
    let emitted = [
        usize::try_from(get64(raw, 64)?).map_err(|_| FrameError::BufferContract)?,
        usize::try_from(get64(raw, 72)?).map_err(|_| FrameError::BufferContract)?,
    ];
    let consumed_c = consumed.min(layout.conflicts);
    require(previous[0] <= emitted[0] && emitted[0] <= consumed_c)?;
    require(previous[1] <= emitted[1] && emitted[1] <= consumed - consumed_c)?;
    for (at, value) in [
        (0, MAGIC),
        (8, 1),
        (16, layout.n as u64),
        (24, request.budget),
        (32, request.maximum_selected as u64),
        (40, layout.conflicts as u64),
        (48, layout.substitutes as u64),
        (56, consumed as u64),
        (64, emitted[0] as u64),
        (72, emitted[1] as u64),
        (80, sequence as u64),
        (88, phase),
    ] {
        require(get64(work, at)? == value)?;
    }
    require(&work[96..128] == echo.as_array())?;
    require(&work[128..160] == request.registry_snapshot_digest.as_array())?;
    zeros(work, 176, 256)?;
    zeros(work, 536, WORK_HEADER)?;
    factor_input_unchanged(work, request)?;
    if phase == 3 {
        require((1..=5).contains(&error))?;
        require(if error == 5 {
            error_index == NONE
        } else {
            error_index < layout.n as u64
        })?;
        require(selected == 0)?;
        zeros(raw, HEADER, layout.graph)?;
    } else {
        require(error == 0 && error_index == NONE)?;
        if phase == 1 {
            require(selected == 0)?;
            zeros(raw, HEADER, layout.graph)?;
        }
    }
    Ok(Reply {
        phase,
        error,
        error_index,
        selected,
        emitted,
    })
}

fn domain_error(reply: &Reply, request: &OptimizationRequest) -> Result<Error, FrameError> {
    let id = || {
        request
            .candidates
            .get(reply.error_index as usize)
            .map(|candidate| candidate.candidate_id.to_string())
            .ok_or(FrameError::BufferContract)
    };
    Ok(match reply.error {
        1 => Error::DuplicateCandidate(id()?),
        2 => Error::RegistrySnapshotMismatch(id()?),
        3 => Error::EmptyDigest("candidate support"),
        4 => Error::ZeroCost(id()?),
        5 => Error::Arithmetic,
        _ => return Err(FrameError::BufferContract),
    })
}

fn decode_disposition(value: usize) -> Result<CandidateDisposition, FrameError> {
    Ok(match value {
        0 => CandidateDisposition::Selected,
        1 => CandidateDisposition::NotAdmitted,
        2 => CandidateDisposition::Illegal,
        3 => CandidateDisposition::NonPositiveGain,
        4 => CandidateDisposition::OverBudget,
        5 => CandidateDisposition::SelectionLimit,
        6 => CandidateDisposition::GraphConflict,
        7 => CandidateDisposition::GraphSubstitute,
        _ => return Err(FrameError::BufferContract),
    })
}

fn graph_encoding(
    raw: &[u8],
    work: &[u8],
    layout: &Layout,
    emitted: [usize; 2],
) -> Result<(), FrameError> {
    for (base, count, capacity, last_at) in [
        (layout.graph, emitted[0], layout.conflicts, 160),
        (
            layout.graph + 3 * layout.conflicts,
            emitted[1],
            layout.substitutes,
            168,
        ),
    ] {
        let mut previous = None;
        for index in 0..count {
            let pair = small(raw, base + 3 * index)?;
            let left = pair >> 12;
            let right = pair & 4095;
            require(left <= right && (right as usize) < layout.n)?;
            require(previous.is_none_or(|old| old < pair))?;
            previous = Some(pair);
        }
        require(get64(work, last_at)? == u64::from(previous.unwrap_or(0)))?;
        zeros(raw, base + 3 * count, base + 3 * capacity)?;
    }
    Ok(())
}

fn success(
    mut request: OptimizationRequest,
    layout: &Layout,
    reply: &Reply,
    output: &[u8],
    work: &[u8],
    receipt_domain: &[u8],
) -> Result<PromptPortfolioReceipt, FrameError> {
    require(reply.phase == 2)?;
    graph_encoding(output, work, layout, reply.emitted)?;
    let mut seen = vec![false; layout.n];
    let mut permutation = Vec::with_capacity(layout.n);
    let mut decisions = Vec::with_capacity(layout.n);
    let mut selected_indices = Vec::with_capacity(reply.selected);
    for position in 0..layout.n {
        let at = HEADER + position * 8;
        let index = get32(output, at)?;
        require(index < layout.n && !seen[index])?;
        seen[index] = true;
        let disposition = decode_disposition(get32(output, at + 4)?)?;
        if disposition == CandidateDisposition::Selected {
            selected_indices.push(index);
        }
        permutation.push(index);
        decisions.push(CandidateDecision {
            candidate_id: request.candidates[index].candidate_id.clone(),
            disposition,
        });
    }
    require(selected_indices.len() == reply.selected)?;
    for (position, index) in selected_indices.iter().enumerate() {
        require(get32(output, layout.selected + position * 4)? == *index)?;
    }
    zeros(output, layout.selected + reply.selected * 4, layout.stats)?;
    let total_cost = get64(output, layout.stats)?;
    let gain = get64(output, layout.stats + 8)?;
    let unspent_budget = get64(output, layout.stats + 16)?;
    let marginal = get64(output, layout.stats + 24)?;
    require(total_cost.checked_add(unspent_budget) == Some(request.budget))?;
    require(gain <= i64::MAX as u64 && marginal <= i64::MAX as u64)?;
    require(get64(output, layout.stats + 32)? == reply.selected as u64)?;
    require(get64(output, layout.stats + 40)? == layout.n as u64)?;
    zeros(output, layout.stats + 48, layout.stats + 64)?;
    let selected: Vec<_> = selected_indices
        .iter()
        .map(|index| request.candidates[*index].candidate_id.clone())
        .collect();
    let mut original: Vec<_> = request.candidates.into_iter().map(Some).collect();
    request.candidates = permutation
        .into_iter()
        .map(|index| original[index].take().ok_or(FrameError::BufferContract))
        .collect::<Result<Vec<_>, _>>()?;
    let total_expected_gain = FixedQ32::from_raw(gain as i64);
    let marginal_excluded_gain = FixedQ32::from_raw(marginal as i64);
    // This exact existing function includes every original sorted field, including
    // realization IDs. It is not replaced by a transport hash or a new algorithm.
    let receipt_digest = digest_receipt(
        receipt_domain,
        &request,
        &selected,
        &decisions,
        total_cost,
        total_expected_gain,
        marginal_excluded_gain,
    );
    Ok(PromptPortfolioReceipt {
        decision_id: request.decision_id,
        selected,
        decisions,
        total_cost,
        total_expected_gain,
        unspent_budget,
        marginal_excluded_gain,
        receipt_digest,
        authority: AuthorityPosture::DENY_ALL,
    })
}

/// One whole invocation. No timer, deadline, or resource allowance is created or
/// reset per frame. The existing Agentd start/within_budget envelope must surround
/// this entire function, including encoding, every frame, decode, and receipt hash.
pub(crate) fn execute_public<F>(
    request: OptimizationRequest,
    conflicts: &BTreeSet<(StableId, StableId)>,
    substitutes: &BTreeSet<(StableId, StableId)>,
    scope: PublicScope,
    receipt_domain: &[u8],
    mut invoke: F,
) -> Result<Result<PromptPortfolioReceipt, Error>, FrameError>
where
    F: FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, String>,
{
    // Existing validation route; the separate request-validation migration owns it.
    if let Err(error) = validate_request(&request) {
        return Ok(Err(error));
    }
    if matches!(scope, PublicScope::Unconstrained)
        && (!conflicts.is_empty() || !substitutes.is_empty())
    {
        return Err(FrameError::PublicDomainInvariant);
    }
    let layout = Layout::new(request.candidates.len(), conflicts.len(), substitutes.len())?;
    let echo = metadata_echo(&request, &layout);
    let mut source = Vec::with_capacity(
        (HEADER + CANDIDATE_BYTES * layout.n).max(HEADER + EDGE_BYTES * layout.edges.min(PAGE)),
    );
    let mut output = vec![0; layout.output];
    let mut work = vec![0; layout.work];
    factor_input(&mut work, &request);
    candidate_frame(&mut source, &request, &layout, echo, 0, 0);
    let returned = invoke(&source, &mut output, &mut work).map_err(FrameError::Native)?;
    require(returned as usize == layout.output)?;
    let initial = reply(&output, &work, &request, &layout, echo, 0, 1, [0, 0], false)?;
    if initial.phase == 3 {
        return Ok(Err(domain_error(&initial, &request)?));
    }
    require(initial.phase == 1)?;
    let mut emitted = initial.emitted;
    let mut pairs = conflicts
        .iter()
        .map(|pair| (0_u64, pair))
        .chain(substitutes.iter().map(|pair| (1_u64, pair)));
    let mut offset = 0;
    let mut sequence = 1;
    while offset < layout.edges {
        let count = (layout.edges - offset).min(PAGE);
        header(
            &mut source,
            HEADER + EDGE_BYTES * count,
            &request,
            &layout,
            echo,
            1,
            offset,
            count,
            sequence,
        );
        for index in 0..count {
            let (kind, (left, right)) = pairs.next().ok_or(FrameError::PublicDomainInvariant)?;
            let at = HEADER + EDGE_BYTES * index;
            put64(&mut source, at, kind);
            write_id(&mut source, at + 8, at + 24, left);
            write_id(&mut source, at + 16, at + 152, right);
        }
        let returned = invoke(&source, &mut output, &mut work).map_err(FrameError::Native)?;
        require(returned as usize == layout.output)?;
        offset += count;
        sequence += 1;
        let progress = reply(
            &output, &work, &request, &layout, echo, offset, sequence, emitted, false,
        )?;
        require(progress.phase == 1)?;
        emitted = progress.emitted;
    }
    require(pairs.next().is_none())?;
    // Re-encode from the same immutable original request; no HIA echo is treated
    // as proof of payload identity. No external mutable request reference exists.
    candidate_frame(&mut source, &request, &layout, echo, 2, sequence);
    let returned = invoke(&source, &mut output, &mut work).map_err(FrameError::Native)?;
    require(returned as usize == layout.output)?;
    let final_reply = reply(
        &output,
        &work,
        &request,
        &layout,
        echo,
        layout.edges,
        sequence,
        emitted,
        true,
    )?;
    if final_reply.phase == 3 {
        return Ok(Err(domain_error(&final_reply, &request)?));
    }
    require(final_reply.phase == 2)?;
    success(
        request,
        &layout,
        &final_reply,
        &output,
        &work,
        receipt_domain,
    )
    .map(Ok)
}
