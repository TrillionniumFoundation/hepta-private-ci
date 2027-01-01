# Preserve current blocked-request diagnostics at configuration commit

Status: SOURCE_ONLY; normal Rust TEST/FIX/FMT has not run for this successor.
force_reload, update_domain_list and reload_if_needed copy both blocked and blocked_total from the final write guard immediately before replacement.
The existing replace_config_state path already has this property and is unchanged.
Four real record/drain/reload interleaving fixtures use a one-shot test-only gate before the final write lock; no production await is added.
The source peer reviewed both final candidates and the original semantics with the same test gate. All fixtures remain UNRUN.
These are diagnostic events and a cumulative count, not a fee or NDU ledger.
JSON event comparison excludes serde(skip) execution_id; the tests do not claim coverage of that field, saturation, or all reload combinations.
This repair does not impose a global order on reload proposals or atomically combine credential-broker and configuration state.
The separate original 6b737 gate cannot qualify these new source bytes.
Normal gate remains just test --locked -p codex-network-proxy, then just fix --locked -p codex-network-proxy, then just fmt.
No model, provider, HIA, fee or budget behavior is enabled by this source publication.
