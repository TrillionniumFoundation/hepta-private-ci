use anyhow::Context;
use anyhow::Result;
use anyhow::ensure;
use pretty_assertions::assert_eq;

/// Keeps the configured executor control connection out of an HTTP proxy fixture.
pub(super) fn no_proxy_for_executor_control() -> Result<String> {
    let endpoint = std::env::var_os("CODEX_TEST_REMOTE_EXEC_SERVER_URL");
    let endpoint = endpoint
        .as_deref()
        .map(|value| {
            value
                .to_str()
                .context("CODEX_TEST_REMOTE_EXEC_SERVER_URL must be valid UTF-8")
        })
        .transpose()?;
    no_proxy_with_executor(endpoint)
}

fn no_proxy_with_executor(endpoint: Option<&str>) -> Result<String> {
    let mut no_proxy = codex_network_proxy::DEFAULT_NO_PROXY_VALUE.to_string();
    if let Some(endpoint) = endpoint {
        let endpoint = url::Url::parse(endpoint).context("parse test executor control URL")?;
        ensure!(
            matches!(endpoint.scheme(), "ws" | "wss"),
            "test executor control URL must use ws or wss"
        );
        let host = match endpoint
            .host()
            .context("test executor control URL needs a host")?
        {
            url::Host::Domain(host) => host.to_string(),
            url::Host::Ipv4(host) => host.to_string(),
            url::Host::Ipv6(host) => host.to_string(),
        };
        ensure!(
            !host.contains('*'),
            "test executor control host must not be a wildcard"
        );
        if !no_proxy.split(',').any(|value| value.trim() == host) {
            if !no_proxy.is_empty() {
                no_proxy.push(',');
            }
            no_proxy.push_str(&host);
        }
    }
    Ok(no_proxy)
}

#[test]
fn local_proxy_fixture_keeps_original_exclusions() -> Result<()> {
    assert_eq!(
        no_proxy_with_executor(/*endpoint*/ None)?,
        codex_network_proxy::DEFAULT_NO_PROXY_VALUE
    );
    Ok(())
}

#[test]
fn docker_proxy_fixture_excludes_only_the_control_host() -> Result<()> {
    assert_eq!(
        no_proxy_with_executor(Some("ws://172.17.0.2:31987/control"))?,
        format!("{},172.17.0.2", codex_network_proxy::DEFAULT_NO_PROXY_VALUE)
    );
    Ok(())
}

#[test]
fn ipv6_proxy_fixture_uses_the_address_without_port_or_brackets() -> Result<()> {
    assert_eq!(
        no_proxy_with_executor(Some("wss://[2001:db8::10]:31987/control"))?,
        format!(
            "{},2001:db8::10",
            codex_network_proxy::DEFAULT_NO_PROXY_VALUE
        )
    );
    Ok(())
}

#[test]
fn existing_loopback_exclusion_is_not_duplicated() -> Result<()> {
    assert_eq!(
        no_proxy_with_executor(Some("ws://127.0.0.1:31987"))?,
        codex_network_proxy::DEFAULT_NO_PROXY_VALUE
    );
    Ok(())
}

#[test]
fn invalid_control_endpoint_is_not_silently_ignored() {
    assert!(no_proxy_with_executor(Some("not a URL")).is_err());
    assert!(no_proxy_with_executor(Some("http://executor.invalid")).is_err());
    assert!(no_proxy_with_executor(Some("ws://*.invalid")).is_err());
}
