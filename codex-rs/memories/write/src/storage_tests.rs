use super::rollout_summary_file_stem;
use crate::ensure_layout;
use crate::raw_memories_file;
use crate::rebuild_raw_memories_file_from_memories;
use crate::rollout_summaries_dir;
use crate::sync_rollout_summaries_from_memories;
use codex_config::types::DEFAULT_MEMORIES_MAX_RAW_MEMORIES_FOR_CONSOLIDATION;
use codex_protocol::ThreadId;
use codex_state::Stage1Output;
use pretty_assertions::assert_eq;
use std::path::PathBuf;
use tempfile::tempdir;

const FIXED_PREFIX: &str =
    "2025-02-11T15-35-19-jqmb-0194f5a6-89ab-7cde-8123-456789abcdef";

fn stage1_output_with_slug(thread_id: ThreadId, rollout_slug: Option<&str>) -> Stage1Output {
    Stage1Output {
        thread_id,
        source_updated_at: codex_utils_time::Timestamp::from_timestamp(123, 0).expect("timestamp"),
        raw_memory: "raw memory".to_string(),
        rollout_summary: "summary".to_string(),
        rollout_slug: rollout_slug.map(ToString::to_string),
        rollout_path: PathBuf::from("/tmp/rollout.jsonl"),
        cwd: PathBuf::from("/tmp/workspace"),
        git_branch: None,
        generated_at: codex_utils_time::Timestamp::from_timestamp(124, 0).expect("timestamp"),
    }
}

fn fixed_thread_id() -> ThreadId {
    ThreadId::try_from("0194f5a6-89ab-7cde-8123-456789abcdef").expect("valid thread id")
}

#[test]
fn rollout_summary_file_stem_uses_uuid_timestamp_and_hash_when_slug_missing() {
    let thread_id = fixed_thread_id();
    let memory = stage1_output_with_slug(thread_id, /*rollout_slug*/ None);

    assert_eq!(rollout_summary_file_stem(&memory), FIXED_PREFIX);
}

#[test]
fn rollout_summary_file_stem_sanitizes_and_truncates_slug() {
    let thread_id = fixed_thread_id();
    let memory = stage1_output_with_slug(
        thread_id,
        Some("Unsafe Slug/With Spaces & Symbols + EXTRA_LONG_12345_67890_ABCDE_fghij_klmno"),
    );

    let stem = rollout_summary_file_stem(&memory);
    let slug = stem
        .strip_prefix(&format!("{FIXED_PREFIX}-"))
        .expect("slug suffix should be present");
    assert_eq!(slug.len(), 60);
    assert_eq!(
        slug,
        "unsafe_slug_with_spaces___symbols___extra_long_12345_67890_a"
    );
}

#[test]
fn rollout_summary_file_stem_uses_uuid_timestamp_and_hash_when_slug_is_empty() {
    let thread_id = fixed_thread_id();
    let memory = stage1_output_with_slug(thread_id, Some(""));

    assert_eq!(rollout_summary_file_stem(&memory), FIXED_PREFIX);
}

#[tokio::test]
async fn sync_rollout_summaries_and_raw_memories_file_keeps_latest_memories_only() {
    let dir = tempdir().expect("tempdir");
    let root = dir.path().join("memory");
    ensure_layout(&root).await.expect("ensure layout");

    let keep_id = ThreadId::default().to_string();
    let drop_id = ThreadId::default().to_string();
    let keep_path = rollout_summaries_dir(&root).join(format!("{keep_id}.md"));
    let drop_path = rollout_summaries_dir(&root).join(format!("{drop_id}.md"));
    tokio::fs::write(&keep_path, "keep")
        .await
        .expect("write keep");
    tokio::fs::write(&drop_path, "drop")
        .await
        .expect("write drop");

    let memories = vec![Stage1Output {
        thread_id: ThreadId::try_from(keep_id.clone()).expect("thread id"),
        source_updated_at: codex_utils_time::Timestamp::from_timestamp(100, 0).expect("timestamp"),
        raw_memory: "raw memory".to_string(),
        rollout_summary: "short summary".to_string(),
        rollout_slug: None,
        rollout_path: PathBuf::from("/tmp/rollout-100.jsonl"),
        cwd: PathBuf::from("/tmp/workspace"),
        git_branch: None,
        generated_at: codex_utils_time::Timestamp::from_timestamp(101, 0).expect("timestamp"),
    }];

    sync_rollout_summaries_from_memories(
        &root,
        &memories,
        DEFAULT_MEMORIES_MAX_RAW_MEMORIES_FOR_CONSOLIDATION,
    )
    .await
    .expect("sync rollout summaries");
    rebuild_raw_memories_file_from_memories(
        &root,
        &memories,
        DEFAULT_MEMORIES_MAX_RAW_MEMORIES_FOR_CONSOLIDATION,
    )
    .await
    .expect("rebuild raw memories");

    assert!(
        !tokio::fs::try_exists(&keep_path)
            .await
            .expect("check stale keep path"),
        "sync should prune stale filename that used thread id only"
    );
    assert!(
        !tokio::fs::try_exists(&drop_path)
            .await
            .expect("check stale drop path"),
        "sync should prune stale filename for dropped thread"
    );

    let mut dir = tokio::fs::read_dir(rollout_summaries_dir(&root))
        .await
        .expect("open rollout summaries dir");
    let mut files = Vec::new();
    while let Some(entry) = dir.next_entry().await.expect("read dir entry") {
        files.push(entry.file_name().to_string_lossy().to_string());
    }
    files.sort_unstable();
    assert_eq!(files.len(), 1);
    let canonical_rollout_summary_file = &files[0];

    let raw_memories = tokio::fs::read_to_string(raw_memories_file(&root))
        .await
        .expect("read raw memories");
    assert!(raw_memories.contains("raw memory"));
    assert!(raw_memories.contains(&keep_id));
    assert!(raw_memories.contains("cwd: /tmp/workspace"));
    assert!(raw_memories.contains("rollout_path: /tmp/rollout-100.jsonl"));
    assert!(raw_memories.contains(&format!(
        "rollout_summary_file: {canonical_rollout_summary_file}"
    )));
}

#[test]
fn rollout_summary_file_stem_distinguishes_threads_with_the_same_readable_label() {
    let first_id = fixed_thread_id();
    let second_id =
        ThreadId::try_from("0194f5a6-89ab-7cdf-8123-456789abcdef").expect("valid thread id");
    assert_ne!(first_id, second_id);

    for rollout_slug in [None, Some("same_slug")] {
        let first = stage1_output_with_slug(first_id, rollout_slug);
        let second = stage1_output_with_slug(second_id, rollout_slug);
        assert_ne!(
            rollout_summary_file_stem(&first),
            rollout_summary_file_stem(&second),
            "the optional slug must not be needed to distinguish thread identities"
        );
    }
}

#[tokio::test]
async fn sync_rollout_summaries_preserves_threads_with_the_same_readable_label() {
    let dir = tempdir().expect("tempdir");
    let root = dir.path().join("memory");
    ensure_layout(&root).await.expect("ensure layout");
    let legacy_path = rollout_summaries_dir(&root).join("2025-02-11T15-35-19-jqmb.md");
    tokio::fs::write(&legacy_path, "legacy summary")
        .await
        .expect("write old derived artifact");

    let first_id = fixed_thread_id();
    let second_id =
        ThreadId::try_from("0194f5a6-89ab-7cdf-8123-456789abcdef").expect("valid thread id");
    let mut first = stage1_output_with_slug(first_id, /*rollout_slug*/ None);
    first.raw_memory = "first raw memory".to_string();
    first.rollout_summary = "first summary".to_string();
    let mut second = stage1_output_with_slug(second_id, /*rollout_slug*/ None);
    second.raw_memory = "second raw memory".to_string();
    second.rollout_summary = "second summary".to_string();
    let memories = vec![first, second];

    sync_rollout_summaries_from_memories(&root, &memories, memories.len())
        .await
        .expect("sync both summaries");
    rebuild_raw_memories_file_from_memories(&root, &memories, memories.len())
        .await
        .expect("rebuild both raw memory references");

    let first_file = format!("{FIXED_PREFIX}.md");
    let second_file =
        "2025-02-11T15-35-19-jqmb-0194f5a6-89ab-7cdf-8123-456789abcdef.md".to_string();
    let mut entries = tokio::fs::read_dir(rollout_summaries_dir(&root))
        .await
        .expect("read summary directory");
    let mut names = Vec::new();
    while let Some(entry) = entries.next_entry().await.expect("read summary entry") {
        names.push(entry.file_name().to_string_lossy().into_owned());
    }
    names.sort_unstable();
    assert_eq!(names, vec![first_file.clone(), second_file.clone()]);

    let mut stored = Vec::new();
    for file_name in [&first_file, &second_file] {
        let body = tokio::fs::read_to_string(rollout_summaries_dir(&root).join(file_name))
            .await
            .expect("read complete summary");
        stored.push((
            body.lines().next().expect("thread header").to_string(),
            body.lines().last().expect("summary text").to_string(),
        ));
    }
    assert_eq!(
        stored,
        vec![
            (format!("thread_id: {first_id}"), "first summary".to_string()),
            (format!("thread_id: {second_id}"), "second summary".to_string()),
        ]
    );
    let raw = tokio::fs::read_to_string(raw_memories_file(&root))
        .await
        .expect("read raw memories");
    assert!(raw.contains("first raw memory"));
    assert!(raw.contains("second raw memory"));
    assert!(raw.contains(&format!("rollout_summary_file: {first_file}")));
    assert!(raw.contains(&format!("rollout_summary_file: {second_file}")));
    assert!(!tokio::fs::try_exists(legacy_path).await.expect("legacy path"));
}
