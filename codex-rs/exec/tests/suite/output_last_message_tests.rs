use core_test_support::responses;
use core_test_support::test_codex_exec::test_codex_exec;
use pretty_assertions::assert_eq;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn output_last_message_write_failure_exits_non_zero() -> anyhow::Result<()> {
    for json_mode in [false, true] {
        let test = test_codex_exec();
        let output_path = test.cwd_path().join("last-message.txt");
        std::fs::create_dir(&output_path)?;

        let server = responses::start_mock_server().await;
        let response_mock = responses::mount_sse_once(
            &server,
            responses::sse(vec![
                responses::ev_response_created("resp-output-failure"),
                responses::ev_assistant_message("m-output-failure", "fixture final answer"),
                responses::ev_completed("resp-output-failure"),
            ]),
        )
        .await;

        let mut command = test.cmd_with_server(&server);
        command
            .arg("--skip-git-repo-check")
            .arg("--output-last-message")
            .arg(&output_path);
        if json_mode {
            command.arg("--json");
        }
        command
            .arg("reply with the fixture")
            .assert()
            .code(1)
            .stderr(predicates::str::contains("Failed to write last message file"));

        let _request = response_mock.single_request();
        assert!(output_path.is_dir());
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn output_last_message_success_preserves_exact_contents() -> anyhow::Result<()> {
    let expected = "fixture final π\nsecond line";
    for json_mode in [false, true] {
        let test = test_codex_exec();
        let output_path = test.cwd_path().join("last-message.txt");

        let server = responses::start_mock_server().await;
        let response_mock = responses::mount_sse_once(
            &server,
            responses::sse(vec![
                responses::ev_response_created("resp-output-success"),
                responses::ev_assistant_message("m-output-success", expected),
                responses::ev_completed("resp-output-success"),
            ]),
        )
        .await;

        let mut command = test.cmd_with_server(&server);
        command
            .arg("--skip-git-repo-check")
            .arg("--output-last-message")
            .arg(&output_path);
        if json_mode {
            command.arg("--json");
        }
        command.arg("reply with the fixture").assert().success();

        let _request = response_mock.single_request();
        assert_eq!(std::fs::read_to_string(&output_path)?, expected);
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn failed_turn_keeps_existing_output_last_message_file() -> anyhow::Result<()> {
    let expected = "keep existing contents";
    for json_mode in [false, true] {
        let test = test_codex_exec();
        let output_path = test.cwd_path().join("last-message.txt");
        std::fs::write(&output_path, expected)?;

        let server = responses::start_mock_server().await;
        let response_mock = responses::mount_sse_once(
            &server,
            responses::sse(vec![serde_json::json!({
                "type": "response.failed",
                "response": {
                    "id": "resp-output-server-error",
                    "error": {
                        "code": "rate_limit_exceeded",
                        "message": "synthetic server error"
                    }
                }
            })]),
        )
        .await;

        let mut command = test.cmd_with_server(&server);
        command
            .arg("--skip-git-repo-check")
            .arg("--output-last-message")
            .arg(&output_path);
        if json_mode {
            command.arg("--json");
        }
        command.arg("reply with the fixture").assert().code(1);

        let _request = response_mock.single_request();
        assert_eq!(std::fs::read_to_string(&output_path)?, expected);
    }
    Ok(())
}
