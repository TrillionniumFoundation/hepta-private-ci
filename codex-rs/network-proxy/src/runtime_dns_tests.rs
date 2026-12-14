use pretty_assertions::assert_eq;

use super::NetworkProxyState;
use super::network_proxy_state_for_policy;
use crate::config::NetworkProxyConfig;

pub(crate) fn network_proxy_state_with_example_dns(
    config: NetworkProxyConfig,
) -> NetworkProxyState {
    let mut state = network_proxy_state_for_policy(config);
    // Use the real address classification with a non-local fixture answer.
    state.set_dns_lookup_for_test(|host, port| {
        assert_eq!(host, "example.com");
        Ok(vec![([8, 8, 8, 8], port).into()])
    });
    state
}
