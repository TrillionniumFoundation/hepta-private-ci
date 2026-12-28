use super::summarize_patch_for_logging;
use super::tail;
use pretty_assertions::assert_eq;

#[test]
fn tail_preserves_ascii_and_empty_input() {
    for (input, limit, expected) in [
        ("", 0, ""),
        ("abc", 0, ""),
        ("abc", 2, "bc"),
        ("abc", 3, "abc"),
        ("abc", usize::MAX, "abc"),
    ] {
        assert_eq!(tail(input, limit), expected);
    }
}

#[test]
fn tail_never_splits_two_three_or_four_byte_characters() {
    let input = "é中🙂z";
    for (limit, expected) in [
        (0, ""),
        (1, "z"),
        (2, "z"),
        (3, "z"),
        (4, "z"),
        (5, "🙂z"),
        (6, "🙂z"),
        (7, "🙂z"),
        (8, "中🙂z"),
        (9, "中🙂z"),
        (10, input),
        (usize::MAX, input),
    ] {
        let output = tail(input, limit);
        assert_eq!(output, expected);
        assert!(output.len() <= limit);
        assert!(input.ends_with(&output));
    }
}

#[test]
fn summary_stops_before_partial_unicode_at_the_byte_limit() {
    for (prefix_len, character) in [(799, "é"), (799, "中"), (798, "中"), (797, "🙂")] {
        let prefix = "a".repeat(prefix_len);
        let patch = format!("{prefix}{character}trailing");
        let summary = summarize_patch_for_logging(&patch);
        let (_, head) = summary.rsplit_once(" ; head=\n").expect("summary head");
        assert_eq!(head, format!("{prefix}…"));
        assert!(summary.starts_with(&format!(
            "patch_summary: kind=unknown lines=1 chars={} cwd=",
            patch.len()
        )));
    }
}

#[test]
fn summary_preserves_a_complete_character_at_the_byte_limit() {
    let prefix = format!("{}é", "a".repeat(/*n*/ 798));
    for (patch, expected) in [
        (prefix.clone(), prefix.clone()),
        (format!("{prefix}x"), format!("{prefix}…")),
    ] {
        let summary = summarize_patch_for_logging(&patch);
        let (_, head) = summary.rsplit_once(" ; head=\n").expect("summary head");
        assert_eq!(head, expected);
    }
}

#[test]
fn summary_keeps_the_first_twenty_lines() {
    let lines = (0..25)
        .map(|line| format!("line-{line}"))
        .collect::<Vec<_>>();
    let patch = lines.join("\n");
    let summary = summarize_patch_for_logging(&patch);
    let (_, head) = summary.rsplit_once(" ; head=\n").expect("summary head");
    assert_eq!(head, lines[..20].join("\n"));
    assert!(summary.starts_with(&format!(
        "patch_summary: kind=unknown lines=25 chars={} cwd=",
        patch.len()
    )));
}

#[test]
fn summary_keeps_patch_kind_detection() {
    for (patch, kind) in [
        ("*** Begin Patch\n*** End Patch", "codex-patch"),
        ("diff --git a/a b/a\n", "git-diff"),
        ("@@ -1 +1 @@\n-a\n+b", "unified-diff"),
        ("ordinary text", "unknown"),
    ] {
        let summary = summarize_patch_for_logging(patch);
        assert!(summary.starts_with(&format!("patch_summary: kind={kind} ")));
    }
}
