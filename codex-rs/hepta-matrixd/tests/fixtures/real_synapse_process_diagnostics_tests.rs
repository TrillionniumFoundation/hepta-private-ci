use super::MAX_PROCESS_LOG_BYTES;
use super::TRUNCATION_MARKER;
use super::bounded_process_log;

#[test]
fn ascii_logs_preserve_the_exact_limit_and_bound_truncated_output() {
    for length in [0, 1, MAX_PROCESS_LOG_BYTES - 1, MAX_PROCESS_LOG_BYTES] {
        let input = vec![b'a'; length];
        assert_eq!(bounded_process_log(&input), "a".repeat(length));
    }

    let input = vec![b'a'; MAX_PROCESS_LOG_BYTES + 1];
    let prefix = "a".repeat(MAX_PROCESS_LOG_BYTES - TRUNCATION_MARKER.len());
    let result = bounded_process_log(&input);
    assert_eq!(result, format!("{prefix}{TRUNCATION_MARKER}"));
    assert_eq!(result.len(), MAX_PROCESS_LOG_BYTES);
}

#[test]
fn multibyte_logs_retreat_to_a_complete_character_before_the_marker() {
    let prefix = "a".repeat(MAX_PROCESS_LOG_BYTES - TRUNCATION_MARKER.len() - 1);
    for character in ["é", "界", "🦀"] {
        let input = format!("{prefix}{character}{}", "b".repeat(MAX_PROCESS_LOG_BYTES));
        let result = bounded_process_log(input.as_bytes());
        assert_eq!(result, format!("{prefix}{TRUNCATION_MARKER}"));
        assert!(result.len() <= MAX_PROCESS_LOG_BYTES);
    }
}

#[test]
fn invalid_utf8_is_lossy_and_truncates_on_a_character_boundary() {
    assert_eq!(bounded_process_log(&[b'a', 0xff, b'b']), "a�b");

    let prefix = "a".repeat(MAX_PROCESS_LOG_BYTES - TRUNCATION_MARKER.len() - 1);
    let mut input = prefix.as_bytes().to_vec();
    input.push(0xff);
    input.extend(vec![b'b'; MAX_PROCESS_LOG_BYTES]);
    let result = bounded_process_log(&input);
    assert_eq!(result, format!("{prefix}{TRUNCATION_MARKER}"));
    assert!(result.len() <= MAX_PROCESS_LOG_BYTES);
}
