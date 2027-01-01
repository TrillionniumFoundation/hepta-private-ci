use super::MAX_ALLOW_PREFIX_TEXT_BYTES;
use super::TRUNCATED_MARKER;
use super::format_allow_prefixes;
use pretty_assertions::assert_eq;

#[test]
fn formatted_prefixes_limit_utf8_bytes_without_splitting_a_character() {
    for (unit, repetitions) in [("xé", 2_000), ("界", 2_000), ("😀", 1_300)] {
        let token = unit.repeat(repetitions);
        let rendered = format!("- [{}]", serde_json::to_string(&token).expect("JSON token"));
        assert!(rendered.len() > MAX_ALLOW_PREFIX_TEXT_BYTES);
        assert!(rendered.chars().count() < MAX_ALLOW_PREFIX_TEXT_BYTES);

        let output = format_allow_prefixes(vec![vec![token]]).expect("formatted prefix");
        let body = output
            .strip_suffix(TRUNCATED_MARKER)
            .expect("oversized UTF-8 text must be marked");
        assert!(body.len() <= MAX_ALLOW_PREFIX_TEXT_BYTES);
        assert!(rendered.starts_with(body));
        let next_character = rendered[body.len()..]
            .chars()
            .next()
            .expect("some input remains");
        assert!(body.len() + next_character.len_utf8() > MAX_ALLOW_PREFIX_TEXT_BYTES);
        assert!(output.len() <= MAX_ALLOW_PREFIX_TEXT_BYTES + TRUNCATED_MARKER.len());
    }
}

#[test]
fn formatted_prefixes_preserve_the_exact_ascii_byte_boundary() {
    let token = "a".repeat(MAX_ALLOW_PREFIX_TEXT_BYTES - 6);
    let rendered = format!("- [\"{token}\"]");
    assert_eq!(rendered.len(), MAX_ALLOW_PREFIX_TEXT_BYTES);
    assert_eq!(
        format_allow_prefixes(vec![vec![token.clone()]]).expect("exact boundary"),
        rendered
    );

    let oversized_token = format!("{token}b");
    let oversized_rendered = format!("- [\"{oversized_token}\"]");
    let output =
        format_allow_prefixes(vec![vec![oversized_token]]).expect("one byte over boundary");
    assert_eq!(
        output,
        format!(
            "{}{TRUNCATED_MARKER}",
            &oversized_rendered[..MAX_ALLOW_PREFIX_TEXT_BYTES]
        )
    );
}
