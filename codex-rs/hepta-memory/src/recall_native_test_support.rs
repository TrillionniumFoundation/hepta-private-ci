use codex_hepta_contracts::MEMORY_CONTRACT_SCHEMA_VERSION;
use codex_hepta_contracts::MemoryId;
use codex_hepta_contracts::MemoryLifecycle;
use codex_hepta_contracts::MemoryProvenance;
use codex_hepta_contracts::MemoryRevision;
use codex_hepta_contracts::MemoryScope;
use codex_hepta_contracts::MemorySourceKind;
use codex_hepta_contracts::RecallAuthority;
use codex_hepta_contracts::RecallLimits;
use codex_hepta_contracts::RecallRequest;
use codex_hepta_contracts::RevisionStamp;
use codex_hepta_contracts::Sha256Digest;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Item {
    pub(super) revision: MemoryRevision,
    pub(super) summary: String,
    pub(super) time: i64,
    pub(super) tokens: u32,
}

pub(super) fn scope(thread: &str) -> MemoryScope {
    MemoryScope {
        installation_sha256: Sha256Digest::for_bytes(b"recall-test-installation"),
        workspace_sha256: Sha256Digest::for_bytes(b"recall-test-workspace"),
        thread_sha256: Sha256Digest::for_bytes(thread.as_bytes()),
        principal_sha256: Sha256Digest::for_bytes(b"recall-test-principal"),
    }
}

pub(super) fn limits(items: u32, per_source: u32, tokens: u32) -> RecallLimits {
    RecallLimits::new(
        /*max_query_bytes*/ 16_384, /*max_candidates_scanned*/ 512, per_source, items,
        tokens, tokens, /*max_context_window_ppm*/ 100_000,
    )
    .expect("bounded recall test limits")
}

pub(super) fn request(query: &str, limits: RecallLimits) -> RecallRequest {
    RecallRequest::new(
        "recall-original-current-turn",
        scope("thread"),
        RecallAuthority::SameThread,
        query.as_bytes(),
        limits,
    )
    .expect("valid recall test request")
}

pub(super) fn item(summary: &str, source_kind: MemorySourceKind) -> Item {
    let scope = scope("thread");
    let content = summary.as_bytes();
    Item {
        revision: MemoryRevision {
            schema_version: MEMORY_CONTRACT_SCHEMA_VERSION,
            memory_id: MemoryId::for_content(&scope, content),
            revision: RevisionStamp::new(/*revision*/ 1, content),
            scope,
            provenance: MemoryProvenance {
                source_kind,
                source_id_sha256: Sha256Digest::for_bytes(b"recall-test-source"),
                source_revision: RevisionStamp::new(/*revision*/ 1, content),
                observed_at_unix_seconds: 1,
            },
            lifecycle: MemoryLifecycle::Active,
            valid_until_unix_seconds: None,
        },
        summary: summary.to_string(),
        time: 1,
        tokens: 1,
    }
}

pub(super) fn items(count: usize) -> Vec<Item> {
    let mut values = (0..count)
        .map(|index| {
            let summary = format!("rust durability unique-item-{index}");
            let kind = match index % 3 {
                0 => MemorySourceKind::CodexStage1Summary,
                1 => MemorySourceKind::ReviewedHeptaMemory,
                _ => MemorySourceKind::LocalKgEpisode,
            };
            item(&summary, kind)
        })
        .collect::<Vec<_>>();
    values.sort_by(|left, right| left.revision.memory_id.cmp(&right.revision.memory_id));
    values
}
