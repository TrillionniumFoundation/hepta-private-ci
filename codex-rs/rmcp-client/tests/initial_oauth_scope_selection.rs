//! Resource scope selection through the public discovery API and real HTTP.
use codex_exec_server::Environment;
use codex_rmcp_client::OAuthDiscoveryTimeout;
use codex_rmcp_client::StreamableHttpOAuthDiscovery;
use codex_rmcp_client::StreamableHttpRedirectMode;
use codex_rmcp_client::discover_streamable_http_oauth;
use pretty_assertions::assert_eq;
use serde_json::json;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::ResponseTemplate;
use wiremock::matchers::method;
use wiremock::matchers::path;

async fn discover(
    challenge_scopes: Option<&str>,
    resource_scopes: Option<&[&str]>,
    authorization_scopes: &[&str],
    redirect_mode: StreamableHttpRedirectMode,
) -> anyhow::Result<StreamableHttpOAuthDiscovery> {
    let resource = MockServer::start().await;
    let authorization = MockServer::start().await;
    let resource_url = format!("{}/mcp", resource.uri());
    let mut challenge = format!(
        "Bearer resource_metadata=\"{}/resource-metadata\"",
        resource.uri()
    );
    if let Some(scopes) = challenge_scopes {
        challenge.push_str(&format!(", scope=\"{scopes}\""));
    }
    Mock::given(method("GET"))
        .and(path("/mcp"))
        .respond_with(ResponseTemplate::new(401).insert_header("www-authenticate", challenge))
        .expect(1)
        .mount(&resource)
        .await;
    let mut resource_metadata = json!({
        "resource": resource_url,
        "authorization_servers": [authorization.uri()],
    });
    if let Some(scopes) = resource_scopes {
        resource_metadata["scopes_supported"] = json!(scopes);
    }
    Mock::given(method("GET"))
        .and(path("/resource-metadata"))
        .respond_with(ResponseTemplate::new(200).set_body_json(resource_metadata))
        .expect(1)
        .mount(&resource)
        .await;
    Mock::given(method("GET"))
        .and(path("/.well-known/oauth-authorization-server"))
        .respond_with(ResponseTemplate::new(200).set_body_json(json!({
            "issuer": authorization.uri(),
            "authorization_endpoint": format!("{}/authorize", authorization.uri()),
            "token_endpoint": format!("{}/token", authorization.uri()),
            "code_challenge_methods_supported": ["S256"],
            "scopes_supported": authorization_scopes,
        })))
        .expect(1)
        .mount(&authorization)
        .await;

    let discovery = discover_streamable_http_oauth(
        &resource_url,
        /*http_headers*/ None,
        /*env_http_headers*/ None,
        Environment::default_for_tests().get_http_client(),
        OAuthDiscoveryTimeout::LOCAL,
        redirect_mode,
    )
    .await?
    .ok_or_else(|| anyhow::anyhow!("resource must advertise OAuth support"))?;
    resource.verify().await;
    authorization.verify().await;
    Ok(discovery)
}

#[tokio::test]
async fn initial_challenge_overrides_both_catalogs_and_keeps_dynamic_scopes() -> anyhow::Result<()>
{
    for redirect_mode in [
        StreamableHttpRedirectMode::Legacy,
        StreamableHttpRedirectMode::AgentPluginV1,
    ] {
        let discovery = discover(
            Some("files:read dynamic:extra files:read"),
            Some(&["resource:other"]),
            &["authorization:all", "offline_access"],
            redirect_mode,
        )
        .await?;
        assert_eq!(
            discovery,
            StreamableHttpOAuthDiscovery {
                scopes_supported: Some(vec!["authorization:all".into(), "offline_access".into()]),
                initial_scopes: Some(vec![
                    "files:read".into(),
                    "dynamic:extra".into(),
                    "offline_access".into()
                ]),
            }
        );
    }
    Ok(())
}

#[tokio::test]
async fn protected_resource_scopes_are_the_fallback_without_an_initial_challenge_scope()
-> anyhow::Result<()> {
    for challenge_scopes in [None, Some(""), Some("   ")] {
        for redirect_mode in [
            StreamableHttpRedirectMode::Legacy,
            StreamableHttpRedirectMode::AgentPluginV1,
        ] {
            let discovery = discover(
                challenge_scopes,
                Some(&["files:read", "files:write", "files:read"]),
                &["authorization:all"],
                redirect_mode,
            )
            .await?;
            assert_eq!(
                discovery,
                StreamableHttpOAuthDiscovery {
                    scopes_supported: Some(vec!["authorization:all".into()]),
                    initial_scopes: Some(vec!["files:read".into(), "files:write".into()]),
                }
            );
        }
    }
    Ok(())
}

#[tokio::test]
async fn authorization_catalog_alone_does_not_become_an_initial_grant_request() -> anyhow::Result<()>
{
    for resource_scopes in [None, Some([].as_slice())] {
        for redirect_mode in [
            StreamableHttpRedirectMode::Legacy,
            StreamableHttpRedirectMode::AgentPluginV1,
        ] {
            let discovery = discover(
                /*challenge_scopes*/ None,
                resource_scopes,
                &["authorization:all", "offline_access"],
                redirect_mode,
            )
            .await?;
            assert_eq!(
                discovery,
                StreamableHttpOAuthDiscovery {
                    scopes_supported: Some(vec![
                        "authorization:all".into(),
                        "offline_access".into()
                    ]),
                    initial_scopes: None,
                }
            );
        }
    }
    Ok(())
}

#[tokio::test]
async fn challenge_selection_is_not_intersected_with_an_empty_authorization_catalog()
-> anyhow::Result<()> {
    for redirect_mode in [
        StreamableHttpRedirectMode::Legacy,
        StreamableHttpRedirectMode::AgentPluginV1,
    ] {
        let discovery = discover(
            Some("dynamic:requested"),
            /*resource_scopes*/ None,
            &[],
            redirect_mode,
        )
        .await?;
        assert_eq!(
            discovery,
            StreamableHttpOAuthDiscovery {
                scopes_supported: None,
                initial_scopes: Some(vec!["dynamic:requested".into()]),
            }
        );
    }
    Ok(())
}
