use std::collections::BTreeSet;

use codex_hepta_contracts::MemoryLifecycle;
use codex_hepta_contracts::MemoryRevision;
use codex_hepta_contracts::MemorySourceKind;
use codex_hepta_contracts::RankedMemoryRef;
use codex_hepta_contracts::RecallEligibility;
use codex_hepta_contracts::RecallRequest;
use codex_hepta_contracts::RecallRequestId;
use codex_hepta_contracts::RecallScorePpm;
use codex_hepta_contracts::SCORE_SCALE_PPM;
use codex_hepta_contracts::Sha256Digest;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;
use unicode_segmentation::UnicodeSegmentation;

use crate::framing::frame_part;

pub const RECALL_OBSERVATION_SCHEMA_VERSION: u32 = 1;

const MAX_SUMMARY_BYTES: usize = 64 * 1024;
const UNSCANNED_CANDIDATE_SET: &[u8] = b"hepta-memory:candidate-set:v1:unscanned";

/// One ephemeral recall input.
///
/// The summary is borrowed and this type deliberately implements neither
/// `Debug` nor `Serialize`: raw memory text must not accidentally enter an
/// observation, receipt, or log record.
pub struct RecallCandidate<'a> {
    revision: &'a MemoryRevision,
    summary: &'a str,
    source_updated_at_unix_seconds: i64,
    token_count: u32,
}

impl<'a> RecallCandidate<'a> {
    pub fn new(
        revision: &'a MemoryRevision,
        summary: &'a str,
        source_updated_at_unix_seconds: i64,
        token_count: u32,
    ) -> Self {
        Self {
            revision,
            summary,
            source_updated_at_unix_seconds,
            token_count,
        }
    }
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(transparent)]
pub struct RecallObservationId(String);

impl RecallObservationId {
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum RecallObservationReason {
    Ranked,
    EmptyQuery,
    SecretLikeQuery,
    InvalidRequest,
    QueryBudgetExceeded,
    QueryBindingMismatch,
    CandidateBudgetExceeded,
    CandidateIdentityConflict,
    NoEligibleCandidates,
    NoLexicalMatch,
}

impl RecallObservationReason {
    const fn as_str(self) -> &'static str {
        match self {
            Self::Ranked => "ranked",
            Self::EmptyQuery => "empty_query",
            Self::SecretLikeQuery => "secret_like_query",
            Self::InvalidRequest => "invalid_request",
            Self::QueryBudgetExceeded => "query_budget_exceeded",
            Self::QueryBindingMismatch => "query_binding_mismatch",
            Self::CandidateBudgetExceeded => "candidate_budget_exceeded",
            Self::CandidateIdentityConflict => "candidate_identity_conflict",
            Self::NoEligibleCandidates => "no_eligible_candidates",
            Self::NoLexicalMatch => "no_lexical_match",
        }
    }
}

#[derive(Clone, Debug, Default, Eq, PartialEq, Serialize)]
pub struct RecallCounts {
    pub submitted: u32,
    pub scanned: u32,
    pub eligible: u32,
    pub matched: u32,
    pub selected: u32,
    pub unsupported_schema: u32,
    pub inactive: u32,
    pub expired: u32,
    pub scope_denied: u32,
    pub revision_mismatch: u32,
    pub invalid_binding: u32,
    pub summary_budget_exceeded: u32,
    pub secret_like_summary_excluded: u32,
    pub item_token_budget_exceeded: u32,
    pub source_budget_excluded: u32,
    pub total_token_budget_excluded: u32,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct RecallObservation {
    pub schema_version: u32,
    pub observation_id: RecallObservationId,
    pub request_id: RecallRequestId,
    pub candidate_set_sha256: Sha256Digest,
    pub counts: RecallCounts,
    pub reason: RecallObservationReason,
    pub ranked: Vec<RankedMemoryRef>,
}

struct ScoredCandidate {
    ranked: RankedMemoryRef,
    source_kind: MemorySourceKind,
    token_count: u32,
}

/// Runs a pure, deterministic shadow recall.
///
/// This function performs no I/O and returns references and digests only. The
/// raw query and candidate summaries are never copied into the observation.
/// `max_context_window_ppm` is intentionally not enforced here: this pure
/// ranker has no model context-window size. The M3.2 attachment seam must
/// combine that limit with the actual model window before attaching content.
pub fn shadow_recall(
    request: &RecallRequest,
    query: &str,
    candidates: &[RecallCandidate<'_>],
    now_unix_seconds: i64,
) -> RecallObservation {
    let mut counts = RecallCounts {
        submitted: u32::try_from(candidates.len()).unwrap_or(u32::MAX),
        ..RecallCounts::default()
    };

    if request.validate().is_err() {
        return observation(
            request,
            unscanned_candidate_set(),
            counts,
            RecallObservationReason::InvalidRequest,
            Vec::new(),
        );
    }
    if query.trim().is_empty() {
        return observation(
            request,
            unscanned_candidate_set(),
            counts,
            RecallObservationReason::EmptyQuery,
            Vec::new(),
        );
    }
    if query.len() > request.limits.max_query_bytes() as usize {
        return observation(
            request,
            unscanned_candidate_set(),
            counts,
            RecallObservationReason::QueryBudgetExceeded,
            Vec::new(),
        );
    }
    if request.query.byte_len() != query.len() as u32
        || request.query.sha256() != &Sha256Digest::for_bytes(query.as_bytes())
    {
        return observation(
            request,
            unscanned_candidate_set(),
            counts,
            RecallObservationReason::QueryBindingMismatch,
            Vec::new(),
        );
    }
    if looks_secret_like(query) {
        return observation(
            request,
            unscanned_candidate_set(),
            counts,
            RecallObservationReason::SecretLikeQuery,
            Vec::new(),
        );
    }
    if candidates.len() > request.limits.max_candidates_scanned() as usize {
        return observation(
            request,
            unscanned_candidate_set(),
            counts,
            RecallObservationReason::CandidateBudgetExceeded,
            Vec::new(),
        );
    }

    let query_tokens = normalized_tokens(query);
    if query_tokens.is_empty() {
        return observation(
            request,
            unscanned_candidate_set(),
            counts,
            RecallObservationReason::EmptyQuery,
            Vec::new(),
        );
    }

    let mut ordered = candidates
        .iter()
        .map(|candidate| (candidate_semantic_digest(candidate), candidate))
        .collect::<Vec<_>>();
    ordered.sort_by(|left, right| {
        left.1
            .revision
            .memory_id
            .cmp(&right.1.revision.memory_id)
            .then_with(|| {
                left.1
                    .revision
                    .revision
                    .revision
                    .cmp(&right.1.revision.revision.revision)
            })
            .then_with(|| {
                left.1
                    .revision
                    .revision
                    .content_sha256
                    .cmp(&right.1.revision.revision.content_sha256)
            })
            .then_with(|| {
                left.1
                    .source_updated_at_unix_seconds
                    .cmp(&right.1.source_updated_at_unix_seconds)
            })
            .then_with(|| left.1.token_count.cmp(&right.1.token_count))
            .then_with(|| left.0.cmp(&right.0))
    });
    let candidate_set_sha256 = candidate_set_digest(&ordered);

    if ordered
        .windows(2)
        .any(|pair| pair[0].1.revision.memory_id == pair[1].1.revision.memory_id)
    {
        return observation(
            request,
            candidate_set_sha256,
            counts,
            RecallObservationReason::CandidateIdentityConflict,
            Vec::new(),
        );
    }

    let mut scored = Vec::new();
    for (_, candidate) in ordered {
        counts.scanned += 1;
        match candidate
            .revision
            .recall_eligibility(request, now_unix_seconds)
        {
            RecallEligibility::Eligible => {}
            RecallEligibility::UnsupportedSchema => {
                counts.unsupported_schema += 1;
                continue;
            }
            RecallEligibility::Inactive => {
                counts.inactive += 1;
                continue;
            }
            RecallEligibility::Expired => {
                counts.expired += 1;
                continue;
            }
            RecallEligibility::ScopeDenied => {
                counts.scope_denied += 1;
                continue;
            }
        }
        if candidate.summary.len() > MAX_SUMMARY_BYTES {
            counts.summary_budget_exceeded += 1;
            continue;
        }
        if candidate.token_count == 0 || candidate.token_count > request.limits.max_item_tokens() {
            counts.item_token_budget_exceeded += 1;
            continue;
        }
        let content_sha256 = Sha256Digest::for_bytes(candidate.summary.as_bytes());
        if content_sha256 != candidate.revision.revision.content_sha256 {
            counts.revision_mismatch += 1;
            continue;
        }
        if candidate
            .revision
            .validate_content_binding(candidate.summary.as_bytes())
            .is_err()
        {
            counts.invalid_binding += 1;
            continue;
        }
        if looks_secret_like(candidate.summary) {
            counts.secret_like_summary_excluded += 1;
            continue;
        }

        counts.eligible += 1;
        let candidate_tokens = normalized_tokens(candidate.summary);
        let overlap = query_tokens.intersection(&candidate_tokens).count() as u64;
        if overlap == 0 {
            continue;
        }
        counts.matched += 1;
        let score = (overlap * u64::from(SCORE_SCALE_PPM)) / query_tokens.len() as u64;
        let score = u32::try_from(score).unwrap_or(SCORE_SCALE_PPM);
        let Ok(score_ppm) = RecallScorePpm::new(score) else {
            continue;
        };
        scored.push(ScoredCandidate {
            ranked: RankedMemoryRef {
                memory_id: candidate.revision.memory_id.clone(),
                revision: candidate.revision.revision.clone(),
                score_ppm,
                source_updated_at_unix_seconds: candidate.source_updated_at_unix_seconds,
            },
            source_kind: candidate.revision.provenance.source_kind,
            token_count: candidate.token_count,
        });
    }

    scored.sort_by(|left, right| RankedMemoryRef::stable_cmp(&left.ranked, &right.ranked));
    let mut selected = Vec::new();
    let mut source_counts = [0_u32; 3];
    let mut selected_tokens = 0_u32;
    for candidate in scored {
        if selected.len() >= request.limits.max_items() as usize {
            break;
        }
        let source_index = source_index(candidate.source_kind);
        if source_counts[source_index] >= request.limits.max_items_per_source() {
            counts.source_budget_excluded += 1;
            continue;
        }
        let Some(next_token_count) = selected_tokens.checked_add(candidate.token_count) else {
            counts.total_token_budget_excluded += 1;
            continue;
        };
        if next_token_count > request.limits.max_total_tokens() {
            counts.total_token_budget_excluded += 1;
            continue;
        }
        source_counts[source_index] += 1;
        selected_tokens = next_token_count;
        selected.push(candidate.ranked);
    }
    counts.selected = selected.len() as u32;

    let reason = if !selected.is_empty() {
        RecallObservationReason::Ranked
    } else if counts.eligible == 0 {
        RecallObservationReason::NoEligibleCandidates
    } else {
        RecallObservationReason::NoLexicalMatch
    };
    observation(request, candidate_set_sha256, counts, reason, selected)
}

fn normalized_tokens(value: &str) -> BTreeSet<String> {
    UnicodeSegmentation::unicode_words(value)
        .map(|word| {
            word.chars()
                .flat_map(char::to_lowercase)
                .collect::<String>()
        })
        .filter(|word| word.chars().any(char::is_alphanumeric))
        .collect()
}

fn looks_secret_like(query: &str) -> bool {
    let lower = query.to_lowercase();
    if lower.contains("-----begin") && lower.contains("private key-----") {
        return true;
    }
    const ASSIGNMENTS: [&str; 7] = [
        "api_key=",
        "apikey=",
        "password=",
        "passwd=",
        "secret=",
        "token=",
        "authorization: bearer ",
    ];
    if ASSIGNMENTS.iter().any(|marker| {
        lower
            .find(marker)
            .is_some_and(|offset| secret_tail_len(&lower[offset + marker.len()..]) >= 8)
    }) {
        return true;
    }
    const TOKEN_PREFIXES: [&str; 5] = ["sk-", "ghp_", "github_pat_", "xoxb-", "xoxp-"];
    TOKEN_PREFIXES.iter().any(|prefix| {
        lower
            .match_indices(prefix)
            .any(|(offset, _)| secret_tail_len(&lower[offset + prefix.len()..]) >= 16)
    })
}

fn secret_tail_len(value: &str) -> usize {
    value
        .bytes()
        .take_while(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-' | b'.'))
        .count()
}

fn source_index(source_kind: MemorySourceKind) -> usize {
    match source_kind {
        MemorySourceKind::CodexStage1Summary => 0,
        MemorySourceKind::ReviewedHeptaMemory => 1,
        MemorySourceKind::LocalKgEpisode => 2,
    }
}

fn source_kind_tag(source_kind: MemorySourceKind) -> &'static str {
    match source_kind {
        MemorySourceKind::CodexStage1Summary => "codex_stage1_summary",
        MemorySourceKind::ReviewedHeptaMemory => "reviewed_hepta_memory",
        MemorySourceKind::LocalKgEpisode => "local_kg_episode",
    }
}

fn lifecycle_tag(lifecycle: &MemoryLifecycle) -> &'static str {
    match lifecycle {
        MemoryLifecycle::Active => "active",
        MemoryLifecycle::Superseded { .. } => "superseded",
        MemoryLifecycle::Tombstoned { .. } => "tombstoned",
        MemoryLifecycle::Expired { .. } => "expired",
    }
}

fn candidate_set_digest(candidates: &[(Sha256Digest, &RecallCandidate<'_>)]) -> Sha256Digest {
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, b"hepta-memory:candidate-set:v1");
    for (candidate_digest, _) in candidates {
        frame_part(&mut hasher, candidate_digest.as_str().as_bytes());
    }
    Sha256Digest::for_bytes(&hasher.finalize())
}

fn candidate_semantic_digest(candidate: &RecallCandidate<'_>) -> Sha256Digest {
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, b"hepta-memory:candidate:v1");
    frame_part(
        &mut hasher,
        &candidate.revision.schema_version.to_be_bytes(),
    );
    frame_part(
        &mut hasher,
        candidate.revision.memory_id.as_str().as_bytes(),
    );
    frame_part(
        &mut hasher,
        &candidate.revision.revision.revision.to_be_bytes(),
    );
    frame_part(
        &mut hasher,
        candidate
            .revision
            .revision
            .content_sha256
            .as_str()
            .as_bytes(),
    );
    if candidate.summary.len() <= MAX_SUMMARY_BYTES {
        frame_part(
            &mut hasher,
            Sha256Digest::for_bytes(candidate.summary.as_bytes())
                .as_str()
                .as_bytes(),
        );
    } else {
        frame_part(&mut hasher, b"oversize_summary");
        frame_part(
            &mut hasher,
            &u64::try_from(candidate.summary.len())
                .unwrap_or(u64::MAX)
                .to_be_bytes(),
        );
    }
    frame_part(
        &mut hasher,
        &candidate.source_updated_at_unix_seconds.to_be_bytes(),
    );
    frame_part(&mut hasher, &candidate.token_count.to_be_bytes());
    frame_part(
        &mut hasher,
        lifecycle_tag(&candidate.revision.lifecycle).as_bytes(),
    );
    match &candidate.revision.lifecycle {
        MemoryLifecycle::Active => {}
        MemoryLifecycle::Superseded {
            successor_memory_id,
        } => frame_part(&mut hasher, successor_memory_id.as_str().as_bytes()),
        MemoryLifecycle::Tombstoned { reason_code } => frame_part(
            &mut hasher,
            Sha256Digest::for_bytes(reason_code.as_bytes())
                .as_str()
                .as_bytes(),
        ),
        MemoryLifecycle::Expired {
            expired_at_unix_seconds,
        } => frame_part(&mut hasher, &expired_at_unix_seconds.to_be_bytes()),
    }
    match candidate.revision.valid_until_unix_seconds {
        Some(valid_until) => {
            frame_part(&mut hasher, b"valid_until");
            frame_part(&mut hasher, &valid_until.to_be_bytes());
        }
        None => frame_part(&mut hasher, b"no_valid_until"),
    }
    for scope_digest in [
        &candidate.revision.scope.installation_sha256,
        &candidate.revision.scope.workspace_sha256,
        &candidate.revision.scope.thread_sha256,
        &candidate.revision.scope.principal_sha256,
    ] {
        frame_part(&mut hasher, scope_digest.as_str().as_bytes());
    }
    frame_part(
        &mut hasher,
        source_kind_tag(candidate.revision.provenance.source_kind).as_bytes(),
    );
    frame_part(
        &mut hasher,
        candidate
            .revision
            .provenance
            .source_id_sha256
            .as_str()
            .as_bytes(),
    );
    frame_part(
        &mut hasher,
        &candidate
            .revision
            .provenance
            .source_revision
            .revision
            .to_be_bytes(),
    );
    frame_part(
        &mut hasher,
        candidate
            .revision
            .provenance
            .source_revision
            .content_sha256
            .as_str()
            .as_bytes(),
    );
    frame_part(
        &mut hasher,
        &candidate
            .revision
            .provenance
            .observed_at_unix_seconds
            .to_be_bytes(),
    );
    Sha256Digest::for_bytes(&hasher.finalize())
}

fn unscanned_candidate_set() -> Sha256Digest {
    Sha256Digest::for_bytes(UNSCANNED_CANDIDATE_SET)
}

fn observation(
    request: &RecallRequest,
    candidate_set_sha256: Sha256Digest,
    counts: RecallCounts,
    reason: RecallObservationReason,
    ranked: Vec<RankedMemoryRef>,
) -> RecallObservation {
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, b"hepta-memory:shadow-observation:v1");
    frame_part(&mut hasher, request.request_id.as_str().as_bytes());
    frame_part(&mut hasher, candidate_set_sha256.as_str().as_bytes());
    frame_part(&mut hasher, reason.as_str().as_bytes());
    for count in [
        counts.submitted,
        counts.scanned,
        counts.eligible,
        counts.matched,
        counts.selected,
        counts.unsupported_schema,
        counts.inactive,
        counts.expired,
        counts.scope_denied,
        counts.revision_mismatch,
        counts.invalid_binding,
        counts.summary_budget_exceeded,
        counts.secret_like_summary_excluded,
        counts.item_token_budget_exceeded,
        counts.source_budget_excluded,
        counts.total_token_budget_excluded,
    ] {
        frame_part(&mut hasher, &count.to_be_bytes());
    }
    for ranked_ref in &ranked {
        frame_part(&mut hasher, ranked_ref.memory_id.as_str().as_bytes());
        frame_part(&mut hasher, &ranked_ref.revision.revision.to_be_bytes());
        frame_part(
            &mut hasher,
            ranked_ref.revision.content_sha256.as_str().as_bytes(),
        );
        frame_part(&mut hasher, &ranked_ref.score_ppm.get().to_be_bytes());
        frame_part(
            &mut hasher,
            &ranked_ref.source_updated_at_unix_seconds.to_be_bytes(),
        );
    }
    let digest = format!("{:x}", hasher.finalize());
    RecallObservation {
        schema_version: RECALL_OBSERVATION_SCHEMA_VERSION,
        observation_id: RecallObservationId(format!("memory-shadow:v1:{digest}")),
        request_id: request.request_id.clone(),
        candidate_set_sha256,
        counts,
        reason,
        ranked,
    }
}

