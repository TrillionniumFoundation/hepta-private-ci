use super::*;

use std::time::Instant;

use codex_hepta_context_compiler::ContextCompilerV2ErrorExt;
use codex_hepta_context_compiler::ContextCompilerV2RetryClass;
use codex_hepta_context_compiler::source16d_product::Source16dContextCompilerV2ErrorExt;

fn assert_error_codes(error: &ContextCompilerV2Error, current_code: &str, source_code: &str) {
    assert_eq!(ContextCompilerV2ErrorExt::stable_code(error), current_code);
    assert_eq!(
        Source16dContextCompilerV2ErrorExt::stable_code(error),
        source_code
    );
    assert_eq!(
        ContextCompilerV2ErrorExt::retry_class(error),
        ContextCompilerV2RetryClass::Never
    );
}

#[test]
fn input_backpressure_obeys_the_original_process_deadline() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let fixture = tokenizer_fixture(
        temporary.path(),
        "#!/usr/bin/python3\nimport time\ntime.sleep(5)\n",
        Duration::from_millis(200),
    );
    let input = vec![b'x'; 1024 * 1024];
    let started = Instant::now();
    let error = fixture
        .tokenizer
        .count_tokens(&input)
        .expect_err("a nonreading tokenizer must time out");
    assert!(started.elapsed() < Duration::from_secs(3));
    assert!(matches!(error, ContextCompilerV2Error::TokenizerTimedOut));
    assert_error_codes(
        &error,
        "CTX_V2_TOKENIZER_TIMED_OUT",
        "ctx_v2_tokenizer_timed_out",
    );
}

#[test]
fn overlong_output_is_rejected_before_the_child_can_block() {
    for stream in ["stdout", "stderr"] {
        let temporary = tempfile::tempdir().expect("tempdir");
        let maximum = if stream == "stdout" {
            MAX_TOKENIZER_STDOUT_BYTES
        } else {
            MAX_TOKENIZER_STDERR_BYTES
        };
        let script = format!(
            "#!/usr/bin/python3\nimport sys,time\nsys.stdin.buffer.read()\nsys.{stream}.write('x'*{})\nsys.{stream}.flush()\ntime.sleep(5)\n",
            maximum + 1
        );
        let fixture = tokenizer_fixture(temporary.path(), &script, Duration::from_secs(2));
        let started = Instant::now();
        let error = fixture
            .tokenizer
            .count_tokens(b"input")
            .expect_err("overlong output must be rejected");
        assert!(started.elapsed() < Duration::from_secs(3));
        assert!(matches!(
            error,
            ContextCompilerV2Error::TokenizerProtocolInvalid
        ));
        assert_error_codes(
            &error,
            "CTX_V2_TOKENIZER_PROTOCOL_INVALID",
            "ctx_v2_tokenizer_protocol_invalid",
        );
    }
}

#[test]
fn artifact_and_spawn_failures_keep_distinct_context_errors() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let drift = tokenizer_fixture(
        temporary.path(),
        EXACT_TOKENIZER_SCRIPT,
        Duration::from_secs(2),
    );
    std::fs::set_permissions(
        &drift.vocabulary_path,
        std::fs::Permissions::from_mode(0o600),
    )
    .expect("owner permits the deliberate artifact mutation");
    std::fs::write(&drift.vocabulary_path, b"changed vocabulary").expect("replace vocabulary");
    let error = drift
        .tokenizer
        .count_tokens(b"input")
        .expect_err("artifact drift must be rejected");
    assert!(matches!(
        error,
        ContextCompilerV2Error::TokenizerArtifactMismatch
    ));
    assert_error_codes(
        &error,
        "CTX_V2_TOKENIZER_ARTIFACT_MISMATCH",
        "ctx_v2_tokenizer_artifact_mismatch",
    );

    let temporary = tempfile::tempdir().expect("tempdir");
    let missing_interpreter = temporary.path().join("missing-tokenizer-interpreter");
    let unavailable_script = format!("#!{}\n", missing_interpreter.display());
    let unavailable = tokenizer_fixture(
        temporary.path(),
        &unavailable_script,
        Duration::from_secs(2),
    );
    let error = unavailable
        .tokenizer
        .count_tokens(b"input")
        .expect_err("spawn failure must be reported");
    assert!(matches!(
        error,
        ContextCompilerV2Error::TokenizerUnavailable
    ));
    assert_error_codes(
        &error,
        "CTX_V2_TOKENIZER_UNAVAILABLE",
        "ctx_v2_tokenizer_unavailable",
    );
}
