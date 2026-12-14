const MAX_PROCESS_LOG_BYTES: usize = 8_192;
const TRUNCATION_MARKER: &str = "...[truncated]";

pub(super) fn bounded_process_log(bytes: &[u8]) -> String {
    let mut text = String::from_utf8_lossy(bytes).into_owned();
    if text.len() > MAX_PROCESS_LOG_BYTES {
        let mut boundary = MAX_PROCESS_LOG_BYTES - TRUNCATION_MARKER.len();
        while !text.is_char_boundary(boundary) {
            boundary -= 1;
        }
        text.truncate(boundary);
        text.push_str(TRUNCATION_MARKER);
    }
    text
}

#[cfg(test)]
#[path = "real_synapse_process_diagnostics_tests.rs"]
mod tests;
