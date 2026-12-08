use anyhow::Result;
use app_test_support::TestAppServer;
use app_test_support::TestAppServerBuilder;
use codex_app_server_protocol::BedrockDiscoverParams;
use codex_app_server_protocol::BedrockDiscoverResponse;
use codex_app_server_protocol::BedrockSetupParams;
use codex_app_server_protocol::BedrockSetupResponse;
use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::RequestId;
use codex_config::types::AuthCredentialsStoreMode;
use codex_login::AuthKeyringBackendKind;
use codex_login::login_with_bedrock_api_key;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::path::Path;
use std::time::Duration;
use tempfile::TempDir;
use tokio::time::timeout;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::ResponseTemplate;
use wiremock::matchers::header;
use wiremock::matchers::method;
use wiremock::matchers::path;

const READ_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 60);

// SQLite rejects group-writable homes. Request private permissions at creation
// so these fixtures work with a developer's umask without changing it globally.
fn private_codex_home() -> std::io::Result<TempDir> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;

        tempfile::Builder::new()
            .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
            .tempdir()
    }
    #[cfg(not(unix))]
    {
        TempDir::new()
    }
}

async fn bedrock_app_server(
    codex_home: &Path,
    environment: &[(&str, Option<&str>)],
) -> Result<TestAppServer> {
    bedrock_app_server_builder(codex_home, environment)?
        .build_initialized_with_timeout(READ_TIMEOUT)
        .await
}

fn bedrock_app_server_builder(
    codex_home: &Path,
    environment: &[(&str, Option<&str>)],
) -> Result<TestAppServerBuilder> {
    let aws_config = codex_home.join("aws-config");
    let aws_credentials = codex_home.join("aws-credentials");
    std::fs::write(&aws_config, "[profile engineering]\nregion = us-west-2\n")?;
    std::fs::write(
        &aws_credentials,
        "[engineering]\naws_access_key_id = engineering-id\naws_secret_access_key = engineering-secret\n\
         [finance]\naws_access_key_id = finance-id\naws_secret_access_key = finance-secret\n",
    )?;
    let aws_config_path = aws_config.to_string_lossy();
    let aws_credentials_path = aws_credentials.to_string_lossy();
    Ok(TestAppServer::builder()
        .with_codex_home(codex_home)
        .with_env_overrides(&[
            ("AWS_CONFIG_FILE", Some(aws_config_path.as_ref())),
            (
                "AWS_SHARED_CREDENTIALS_FILE",
                Some(aws_credentials_path.as_ref()),
            ),
            ("AWS_PROFILE", None),
            ("AWS_DEFAULT_PROFILE", None),
            ("AWS_WEB_IDENTITY_TOKEN_FILE", None),
            ("AWS_ROLE_ARN", None),
            ("AWS_ROLE_SESSION_NAME", None),
            ("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI", None),
            ("AWS_CONTAINER_CREDENTIALS_FULL_URI", None),
            ("AWS_CONTAINER_AUTHORIZATION_TOKEN", None),
            ("AWS_CONTAINER_AUTHORIZATION_TOKEN_FILE", None),
            ("AWS_ACCESS_KEY_ID", None),
            ("AWS_SECRET_ACCESS_KEY", None),
            ("AWS_SESSION_TOKEN", None),
            ("AWS_BEARER_TOKEN_BEDROCK", None),
            ("AWS_REGION", None),
            ("AWS_DEFAULT_REGION", None),
            ("AWS_EC2_METADATA_DISABLED", Some("true")),
        ])
        .with_env_overrides(environment))
}

#[tokio::test]
async fn discover_bedrock_profiles_and_environment_credentials() -> Result<()> {
    let codex_home = TempDir::new()?;
    let mut app_server = bedrock_app_server(
        codex_home.path(),
        &[
            ("AWS_PROFILE", Some("engineering")),
            ("AWS_ACCESS_KEY_ID", Some("environment-id")),
            ("AWS_SECRET_ACCESS_KEY", Some("environment-secret")),
            ("AWS_SESSION_TOKEN", Some("environment-token")),
            ("AWS_BEARER_TOKEN_BEDROCK", Some("environment-bedrock-key")),
            ("AWS_DEFAULT_REGION", Some("us-west-2")),
        ],
    )
    .await?;

    let response: BedrockDiscoverResponse = app_server
        .request(|request_id| ClientRequest::BedrockDiscover {
            request_id,
            params: BedrockDiscoverParams {},
        })
        .await?;
    assert_eq!(
        serde_json::to_value(response)?,
        json!({
            "profiles": [
                {"name": "engineering", "region": "us-west-2"},
                {"name": "finance", "region": null}
            ],
            "environmentCredentials": [
                {"type": "accessKeys", "region": null},
                {"type": "bedrockApiKey", "region": null}
            ]
        })
    );

    let response: BedrockSetupResponse = app_server
        .request(|request_id| ClientRequest::BedrockSetup {
            request_id,
            params: BedrockSetupParams::Environment {
                region: " us-east-2 ".to_string(),
            },
        })
        .await?;
    assert_eq!(response, BedrockSetupResponse {});

    let config: toml::Value = toml::from_str(&std::fs::read_to_string(
        codex_home.path().join("config.toml"),
    )?)?;
    assert_eq!(
        config,
        toml::toml! {
            model_provider = "amazon-bedrock"
            [model_providers.amazon-bedrock.aws]
            region = "us-east-2"
        }
        .into()
    );
    assert!(!codex_home.path().join(".env").exists());

    Ok(())
}

#[tokio::test]
async fn setup_bedrock_environment_resolves_sdk_container_credentials() -> Result<()> {
    let credentials_server = MockServer::start().await;
    Mock::given(method("GET"))
        .and(path("/credentials"))
        .and(header("authorization", "container-authorization-token"))
        .respond_with(ResponseTemplate::new(/*s*/ 200).set_body_json(json!({
            "AccessKeyId": "container-access-key",
            "SecretAccessKey": "container-secret-key",
            "Token": "container-session-token",
            "Expiration": "2099-01-01T00:00:00Z"
        })))
        .expect(/*r*/ 1)
        .mount(&credentials_server)
        .await;
    let credentials_uri = format!("{}/credentials", credentials_server.uri());
    let codex_home = private_codex_home()?;
    let mut app_server = bedrock_app_server(
        codex_home.path(),
        &[
            (
                "AWS_CONTAINER_CREDENTIALS_FULL_URI",
                Some(credentials_uri.as_str()),
            ),
            (
                "AWS_CONTAINER_AUTHORIZATION_TOKEN",
                Some("container-authorization-token"),
            ),
        ],
    )
    .await?;

    let response: BedrockSetupResponse = app_server
        .request(|request_id| ClientRequest::BedrockSetup {
            request_id,
            params: BedrockSetupParams::Environment {
                region: "us-west-2".to_string(),
            },
        })
        .await?;
    assert_eq!(response, BedrockSetupResponse {});
    credentials_server.verify().await;

    let config: toml::Value = toml::from_str(&std::fs::read_to_string(
        codex_home.path().join("config.toml"),
    )?)?;
    assert_eq!(
        config,
        toml::toml! {
            model_provider = "amazon-bedrock"
            [model_providers.amazon-bedrock.aws]
            region = "us-west-2"
        }
        .into()
    );
    assert!(!codex_home.path().join("auth.json").exists());
    assert!(!codex_home.path().join(".env").exists());

    Ok(())
}

#[tokio::test]
async fn setup_bedrock_environment_rejects_failed_sdk_credentials_without_changes() -> Result<()> {
    let credentials_server = MockServer::start().await;
    Mock::given(method("GET"))
        .and(path("/credentials"))
        .respond_with(ResponseTemplate::new(/*s*/ 403))
        .expect(/*r*/ 1)
        .mount(&credentials_server)
        .await;
    let credentials_uri = format!("{}/credentials", credentials_server.uri());
    let codex_home = private_codex_home()?;
    let config_path = codex_home.path().join("config.toml");
    let dotenv_path = codex_home.path().join(".env");
    let existing_config = "# Existing configuration must survive failed setup.\n";
    let existing_dotenv = "UNRELATED=preserved\n";
    std::fs::write(&config_path, existing_config)?;
    std::fs::write(&dotenv_path, existing_dotenv)?;
    let mut app_server = bedrock_app_server(
        codex_home.path(),
        &[(
            "AWS_CONTAINER_CREDENTIALS_FULL_URI",
            Some(credentials_uri.as_str()),
        )],
    )
    .await?;

    let request_id = app_server
        .send_raw_request(
            "account/bedrock/setup",
            Some(json!({"type": "environment", "region": "us-west-2"})),
        )
        .await?;
    let error = timeout(
        READ_TIMEOUT,
        app_server.read_stream_until_error_message(RequestId::Integer(request_id)),
    )
    .await??;
    assert_eq!(
        serde_json::to_value(error.error)?,
        json!({
            "code": -32600,
            "message": "No AWS credentials found. Please Configure AWS credentials or complete AWS sign-in, then try again."
        })
    );
    credentials_server.verify().await;
    assert_eq!(std::fs::read_to_string(&config_path)?, existing_config);
    assert_eq!(std::fs::read_to_string(&dotenv_path)?, existing_dotenv);
    assert!(!codex_home.path().join("auth.json").exists());

    Ok(())
}

#[tokio::test]
async fn setup_bedrock_profile_and_environment() -> Result<()> {
    let codex_home = TempDir::new()?;
    let config_path = codex_home.path().join("config.toml");
    let dotenv_path = codex_home.path().join(".env");
    std::fs::write(
        &config_path,
        "[model_providers.amazon-bedrock]\nhttp_headers = { X-Existing = \"preserved\" }\n\
         [model_providers.amazon-bedrock.aws]\nprofile = \"old\"\nregion = \"us-east-1\"\n",
    )?;
    let existing_dotenv = "# existing configuration\nUNRELATED=value\nAWS_ACCESS_KEY_ID=old-id\n\
         export AWS_SECRET_ACCESS_KEY=old-secret\nAWS_SESSION_TOKEN=stale-token\n";
    std::fs::write(&dotenv_path, existing_dotenv)?;
    let mut app_server = bedrock_app_server(
        codex_home.path(),
        &[
            ("AWS_ACCESS_KEY_ID", Some("environment-id")),
            ("AWS_SECRET_ACCESS_KEY", Some("environment-secret")),
            ("AWS_DEFAULT_REGION", Some("us-east-1")),
        ],
    )
    .await?;

    let response: BedrockSetupResponse = app_server
        .request(|request_id| ClientRequest::BedrockSetup {
            request_id,
            params: BedrockSetupParams::Profile {
                profile: " engineering ".to_string(),
                region: " us-west-2 ".to_string(),
            },
        })
        .await?;
    assert_eq!(response, BedrockSetupResponse {});
    let config: toml::Value = toml::from_str(&std::fs::read_to_string(&config_path)?)?;
    assert_eq!(
        serde_json::to_value(&config["model_providers"]["amazon-bedrock"]["aws"])?,
        json!({"profile": "engineering", "region": "us-west-2"})
    );
    assert_eq!(std::fs::read_to_string(&dotenv_path)?, existing_dotenv);

    let response: BedrockSetupResponse = app_server
        .request(|request_id| ClientRequest::BedrockSetup {
            request_id,
            params: BedrockSetupParams::Environment {
                region: "us-east-1".to_string(),
            },
        })
        .await?;
    assert_eq!(response, BedrockSetupResponse {});
    assert_eq!(std::fs::read_to_string(&dotenv_path)?, existing_dotenv);
    let config: toml::Value = toml::from_str(&std::fs::read_to_string(&config_path)?)?;
    assert_eq!(
        serde_json::to_value(&config["model_providers"]["amazon-bedrock"]["aws"])?,
        json!({"region": "us-east-1"})
    );

    let config: toml::Value = toml::from_str(&std::fs::read_to_string(&config_path)?)?;
    assert_eq!(
        config,
        toml::toml! {
            model_provider = "amazon-bedrock"

            [model_providers.amazon-bedrock]
            http_headers = { X-Existing = "preserved" }

            [model_providers.amazon-bedrock.aws]
            region = "us-east-1"
        }
        .into()
    );

    let managed_home = TempDir::new()?;
    let managed_config_path = managed_home.path().join("config.toml");
    std::fs::write(&managed_config_path, "")?;
    login_with_bedrock_api_key(
        managed_home.path(),
        "managed-bedrock-api-key",
        "us-east-1",
        AuthCredentialsStoreMode::File,
        AuthKeyringBackendKind::default(),
    )?;
    let auth_path = managed_home.path().join("auth.json");
    let expected_auth = std::fs::read_to_string(&auth_path)?;
    let mut app_server = bedrock_app_server(
        managed_home.path(),
        &[(
            "AWS_BEARER_TOKEN_BEDROCK",
            Some("environment-bedrock-api-key"),
        )],
    )
    .await?;
    let mut expected_config: toml::Value =
        toml::from_str(&std::fs::read_to_string(&managed_config_path)?)?;
    expected_config
        .as_table_mut()
        .expect("config should be a table")
        .extend(toml::toml! {
            model_provider = "amazon-bedrock"
            [model_providers.amazon-bedrock.aws]
            profile = "engineering"
            region = "us-west-2"
        });
    let response: BedrockSetupResponse = app_server
        .request(|request_id| ClientRequest::BedrockSetup {
            request_id,
            params: BedrockSetupParams::Profile {
                profile: "engineering".to_string(),
                region: "us-west-2".to_string(),
            },
        })
        .await?;
    assert_eq!(response, BedrockSetupResponse {});
    assert_eq!(
        toml::from_str::<toml::Value>(&std::fs::read_to_string(&managed_config_path)?)?,
        expected_config
    );

    let request_id = app_server
        .send_raw_request(
            "account/bedrock/setup",
            Some(json!({"type": "environment", "region": "us-east-1"})),
        )
        .await?;
    let error = timeout(
        READ_TIMEOUT,
        app_server.read_stream_until_error_message(RequestId::Integer(request_id)),
    )
    .await??;
    assert_eq!(
        error.error.message,
        "Codex-managed Bedrock credentials are already configured and take priority over AWS environment credentials. Run `codex logout` and try again."
    );
    assert_eq!(std::fs::read_to_string(&auth_path)?, expected_auth);
    assert_eq!(
        toml::from_str::<toml::Value>(&std::fs::read_to_string(&managed_config_path)?)?,
        expected_config
    );
    assert!(!managed_home.path().join(".env").exists());

    Ok(())
}

#[tokio::test]
async fn setup_bedrock_rejects_invalid_or_conflicting_credentials() -> Result<()> {
    let codex_home = TempDir::new()?;
    let mut app_server = bedrock_app_server(codex_home.path(), &[]).await?;

    for (params, expected_error) in [
        (
            json!({"type": "profile", "profile": "engineering", "region": "us-west-1"}),
            "Amazon Bedrock does not support region `us-west-1`",
        ),
        (
            json!({"type": "profile", "profile": " ", "region": "us-west-2"}),
            "AWS profile name must not be empty.",
        ),
        (
            json!({"type": "profile", "profile": "missing", "region": "us-west-2"}),
            "failed to load credentials for AWS profile `missing`:",
        ),
        (
            json!({"type": "environment", "region": "us-west-2"}),
            "No AWS credentials found. Please Configure AWS credentials or complete AWS sign-in, then try again.",
        ),
    ] {
        let request_id = app_server
            .send_raw_request("account/bedrock/setup", Some(params))
            .await?;
        let error = timeout(
            READ_TIMEOUT,
            app_server.read_stream_until_error_message(RequestId::Integer(request_id)),
        )
        .await??;
        assert!(
            error.error.message.contains(expected_error),
            "expected {expected_error:?}, got {:?}",
            error.error.message
        );
    }
    assert!(!codex_home.path().join(".env").exists());
    assert!(!codex_home.path().join("config.toml").exists());

    let home = TempDir::new()?;
    std::fs::write(
        home.path().join("config.toml"),
        "forced_login_method = \"chatgpt\"\n",
    )?;
    let mut app_server = bedrock_app_server(home.path(), &[]).await?;
    let request_id = app_server
        .send_raw_request("account/bedrock/discover", Some(json!({})))
        .await?;
    let error = timeout(
        READ_TIMEOUT,
        app_server.read_stream_until_error_message(RequestId::Integer(request_id)),
    )
    .await??;
    assert_eq!(
        error.error.message,
        "Amazon Bedrock login is disabled. Use ChatGPT login instead."
    );
    assert!(!home.path().join(".env").exists());

    Ok(())
}

#[test_case::test_case(false; "environment replaces editable command auth")]
#[test_case::test_case(true; "profile replaces editable command auth")]
#[tokio::test]
async fn setup_bedrock_replaces_user_command_auth(use_profile: bool) -> Result<()> {
    let codex_home = private_codex_home()?;
    let config_path = codex_home.path().join("config.toml");
    let dotenv_path = codex_home.path().join(".env");
    std::fs::write(
        &config_path,
        "[model_providers.amazon-bedrock]\nhttp_headers = { X-Existing = \"preserved\" }\n\
         [model_providers.amazon-bedrock.auth]\ncommand = \"unused-bedrock-auth-command\"\n",
    )?;
    let existing_dotenv = "UNRELATED=preserved\n";
    std::fs::write(&dotenv_path, existing_dotenv)?;
    let mut app_server = bedrock_app_server(
        codex_home.path(),
        &[
            ("AWS_ACCESS_KEY_ID", Some("environment-id")),
            ("AWS_SECRET_ACCESS_KEY", Some("environment-secret")),
        ],
    )
    .await?;
    let params = if use_profile {
        BedrockSetupParams::Profile {
            profile: "engineering".to_string(),
            region: "us-west-2".to_string(),
        }
    } else {
        BedrockSetupParams::Environment {
            region: "us-west-2".to_string(),
        }
    };
    let response: BedrockSetupResponse = app_server
        .request(|request_id| ClientRequest::BedrockSetup { request_id, params })
        .await?;
    assert_eq!(response, BedrockSetupResponse {});

    let config: toml::Value = toml::from_str(&std::fs::read_to_string(&config_path)?)?;
    let mut aws = json!({"region": "us-west-2"});
    if use_profile {
        aws["profile"] = json!("engineering");
    }
    assert_eq!(
        serde_json::to_value(config)?,
        json!({
            "model_provider": "amazon-bedrock",
            "model_providers": {
                "amazon-bedrock": {
                    "http_headers": {"X-Existing": "preserved"},
                    "aws": aws
                }
            }
        })
    );
    assert_eq!(std::fs::read_to_string(&dotenv_path)?, existing_dotenv);
    assert!(!codex_home.path().join("auth.json").exists());
    Ok(())
}

#[tokio::test]
async fn setup_bedrock_rejects_command_auth_from_cli_without_writes() -> Result<()> {
    let codex_home = private_codex_home()?;
    let config_path = codex_home.path().join("config.toml");
    let dotenv_path = codex_home.path().join(".env");
    let existing_config = "# Command-line authentication cannot be edited here.\n";
    let existing_dotenv = "UNRELATED=preserved\n";
    std::fs::write(&config_path, existing_config)?;
    std::fs::write(&dotenv_path, existing_dotenv)?;
    let mut app_server = bedrock_app_server_builder(
        codex_home.path(),
        &[
            ("AWS_ACCESS_KEY_ID", Some("environment-id")),
            ("AWS_SECRET_ACCESS_KEY", Some("environment-secret")),
        ],
    )?
    .without_auto_env()
    .with_args(&[
        "-c",
        r#"model_providers.amazon-bedrock.auth.command="unused-bedrock-auth-command""#,
    ])
    .build_initialized_with_timeout(READ_TIMEOUT)
    .await?;

    for params in [
        json!({"type": "environment", "region": "us-west-2"}),
        json!({"type": "profile", "profile": "engineering", "region": "us-west-2"}),
    ] {
        let request_id = app_server
            .send_raw_request("account/bedrock/setup", Some(params))
            .await?;
        let error = timeout(
            READ_TIMEOUT,
            app_server.read_stream_until_error_message(RequestId::Integer(request_id)),
        )
        .await??;
        assert_eq!(error.error.code, -32600);
        assert!(
            error
                .error
                .message
                .starts_with("Amazon Bedrock login cannot replace command authentication because ")
        );
        assert!(
            error
                .error
                .message
                .ends_with(" sets `model_providers.amazon-bedrock.auth`")
        );
        assert_eq!(error.error.data, None);
        assert_eq!(std::fs::read_to_string(&config_path)?, existing_config);
        assert_eq!(std::fs::read_to_string(&dotenv_path)?, existing_dotenv);
        assert!(!codex_home.path().join("auth.json").exists());
    }
    Ok(())
}
