# 01 — HTTP transport value/body/cancellation boundary

Full fixed-85f source: codex-rs/http-client/src/transport.rs, all 169 non-final-empty lines. This is the concrete HttpTransport implementation re-exported by lib.rs, not an external provider response sample.

prepare builds the URL/method/headers/body through the supplied client; the request timeout is forwarded to the HTTP request. execute awaits send and then the complete bytes body, and propagates a body-read failure through map_error. A non-success response preserves status, URL, headers and a UTF-8 body when decoding succeeds. Successful stream returns a lazy bytes_stream with mapped transport errors; this file does not insert a receive-pump queue or persist a usage receipt.

The non-success stream path differs: res.text().await.ok() discards a failed body-read cause while returning TransportError::Http with the received status and body=None. This is a concrete loss of diagnostic causality, but it does not manufacture a successful HTTP status. It is distinct from the separately frozen backend-client unwrap_or_default repair. Current-main applicability/caller expectations for this lower-level path have not been checked here, so no new production fix or executed-failure claim is made.

map_error preserves a source-bearing without_url reqwest error only for connect errors. Timeout becomes the dedicated Timeout variant; other failures become a Network string. Body and JSON diagnostic logging are gated by request logging plus TRACE, while raw bytes log length. The generic mapping is not by itself a guarantee that every downstream log has been redacted.

Cancellation is ordinary Future drop: the lazy response stream and awaits can be cancelled; this source makes no external-request rollback, billing cancellation, replay, or completed-usage guarantee. No Rust test/provider call was run.

# 02 — HTTP error contract

Full fixed-85f source: codex-rs/http-client/src/error.rs, all 35 non-final-empty lines.

TransportError separates received HTTP status/url/headers/optional body, retry exhaustion, Timeout, Connection with an actual #[source] HttpError, and string-only Network/Build. StreamError is string/timeout only. These shapes explain why the non-success streaming body cause cannot be recovered from the current Http variant once its read was converted to None. No additional status or cause field is synthesized here.

This is an error representation contract, not authority to retry a request, authorize a provider, infer an unknown bill, or treat missing evidence as zero cost. It adds no counter or NDU objective. The source has no test body; no execution was performed.

# 03 — Public HTTP wiring and type ownership

Full fixed-85f source: codex-rs/http-client/src/lib.rs, all 59 non-final-empty lines. Its exact Git object is also present as support in the independent current-250f backend repair; this tranche claims the fixed-85f canonical path only once against the parent remaining set.

The crate exports HttpClient/HttpClientBuilder/HttpResponse and aliases the actual HTTP error, as well as HttpClientFactory, route policy/types, RouteAwareClientPool and request errors. It exports both request/response bodies and ReqwestTransport/stream traits, so the transport and route-aware implementation read in this tranche are real reusable product APIs rather than a research-only simulation.

Test support exports and cfg(test) module declarations identify existing regression entry points; their mere presence is not a pass. No native NDU leaf, media encoder, policy gradient, or shared utility/cost account is connected in this export file. Unread sibling implementations are not covered by this one source.

# 04 — Route-aware pooled request lifecycle

Full fixed-85f source: codex-rs/http-client/src/route_aware_client_pool.rs, all 808 non-final-empty lines, including external test-module declarations; the two external test files were not newly read in this tranche.

The builder owns the exact reqwest Request, defers sends until awaited, and redacts its Debug URL. The request factory resolves the actual current URL on every manual redirect. At send_with_resolver entry it derives one deadline, applies timeout_at around route resolution/client selection and request execution, then reduces the per-hop timeout to the remaining budget. Redirect replay is attempted only when request cloning is possible; POST/303 body rewriting is delegated to the separately read redirect helper. Redirect count is capped at ten. Cross-route changes remove Proxy-Authorization, and cross-origin security headers/referer rewriting run before sending the next request.

The cache lock is released before building a client and acquired again to resolve concurrent inserts. The map has a sixteen-route cap and evicts one existing key; this is not LRU or a global open-connection cap. The opt-in transport-backend retry requires HTTPS, a recognized negotiation failure and a cloneable request, shares the same deadline, and remembers a successful backend per origin/route. This review concerns integration/functional control flow only and does not analyze cryptographic protections or algorithms.

The returned Response is the send boundary: this module does not eagerly consume every response body. The configured request timeout continues to be a reqwest input, but this source alone is not evidence of a persisted full-body completion or a paid-work reversal after cancellation. Duration addition uses Instant::now()+timeout; extremely large public Duration inputs have no local checked_add admission. No current caller provenance or executed overflow is asserted; a follow-up must first establish an actual current input path before treating that as a production blocker.

Legacy custom-CA fallback is explicit opt-in; ordinary system-proxy routes propagate construction failures. The source does not alter permission/sandbox policy, train a model, or price NDU work. No tests or network requests were executed.

# 05 — Redirect replay and information boundary

Full fixed-85f source: codex-rs/http-client/src/route_aware_redirect.rs, all 142 non-final-empty lines; joined to the actual pool call sites in 04.

The helper selects recognized 301/302/303/307/308 handling, rewrites POST or 303 non-HEAD to GET and removes entity headers when dropping a body. Other bodies require a replay clone. The next URL is resolved from Location against the current response URL. In the pool, unsupported schemes and excess hops are rejected before a send.

Cross-origin means scheme/host/effective-port inequality. Authorization, Cookie, Proxy-Authorization, WWW-Authenticate and cookie2 are removed at that boundary. Referer is first removed, suppressed for HTTPS-to-HTTP, stripped of userinfo/fragment, and reduced to origin-only on cross-origin hops. These are exact forwarding rules, not a claim that all outbound data is universally non-sensitive. Relative-location parsing does not authorize a provider or settle cost. No execution.

# 06 — Provider-shared auth recovery identity

Full fixed-85f source: codex-rs/model-provider/src/shared_state.rs, all 45 non-final-empty lines.

A process OnceLock owns a Mutex-protected vector of (complete ModelProviderAwsAuthInfo, Weak<AwsAuthRecovery>). No refresh configuration returns None. Calls discard entries whose weak strong_count is zero, then compare complete AWS configuration and upgrade the matching Weak while holding the mutex; otherwise they create one recovery owner and cache only a Weak. The provider, not this table, owns the returned strong Arc.

This avoids a permanent strong reference that would keep a recovery alive after all real users release it. The vector is pruned opportunistically; it is not a proven global provider-count cap. A failed weak upgrade can be replaced with a fresh owner, which is consistent with no remaining live strong owner. The poisoned mutex explicitly recovers its inner state. No secret values were fetched, no authorization was performed, and no cryptographic analysis was undertaken. This is provider session state, not encoder initial state or a global NDU controller.

# 07 — Actual models metadata endpoint and timeout scope

Full fixed-85f source: codex-rs/model-provider/src/models_endpoint.rs, all 445 non-final-empty lines, including its four inline test definitions.

OpenAiModelsEndpoint implements the real ModelsEndpointClient trait. It resolves the provider/auth model, applies managed residency, computes the exact /models URL and request telemetry, then builds a transport for the caller's request-time HttpClientFactory and that URL. The five-second tokio timeout surrounds transport construction plus ModelsClient.list_models; auth().await, provider conversion and resolve_provider_auth occur before this timeout. The file therefore does not establish a five-second wall bound for every preceding authentication operation.

Per-attempt telemetry derives success from received success status and absence of a transport error, uses the imported redaction/debug-context helpers, and records presence/name rather than API-key values. Log-only and trace-safe calls are separate. Model metadata fetch is not a media inference, a joint event law, a measured training reward, or an authoritative spending debit.

Inline tests define command-auth detection, exact URL/policy propagation and managed-residency override. They use a local wiremock server and are only read here, not run. No quality or live-model claim is inherited from their definitions.

# 08 — Session telemetry, token facts and estimated-cost scope

Full fixed-85f source: codex-rs/otel/src/events/session_telemetry.rs, all 1319 non-final-empty lines.

SessionTelemetry wraps an optional MetricsClient plus metadata. counter/histogram/duration calls return silently when disabled and warn on client errors; shutdown and snapshot expose results, while reset_runtime_metrics intentionally collects/discards a delta snapshot and runtime_metrics_summary may return None. These are observability semantics, not a durable exactly-once financial or physical-work ledger.

record_responses consumes actual ResponseEvent::Completed token_usage supplied by the caller and writes input/cache/output/reasoning/total fields to a tracing span. sse_event_completed likewise records a supplied TokenUsage. record_turn_cost accepts an already formed estimated_usd string and interrupted/speed/reasoning metadata; it does not calculate price, verify a provider bill, charge a shared budget, or form a conditional NDU joint law. This is the concrete endpoint of the earlier audited turn-cost worker; no additional cost authority is inferred.

Request/websocket timers observe caller futures/events. log_request records a result only after its await returns, so dropping that future before return has no completion record in this function. record_websocket_event parses text, classifies failures, skips ping/pong and records timing; it does not own a receive queue. Generic log_sse_event may format provider-controlled errors, whereas the separate log_redacted_sse_event emits fixed categories. Caller selection matters; the existence of the redacted API does not retroactively redact every generic call. No new current-main leakage reproduction is claimed.

The user_prompt path first concatenates all text inputs even when prompt content logging is disabled, then logs length with a redacted marker; image/local-image counts are telemetry only, not media bytes entering an encoder. Tool result logging receives a diagnostic string from caller-provided log_output after completion; truncation belongs to the separate emit_tool_result implementation, and this wrapper alone does not cap caller allocation or guarantee observation on cancellation. Duration fields reject nonfinite/negative values and clamp to a representable integer range; this is a telemetry conversion, not a scheduler timeout policy.

No tensor, decoder, NDU controller or global actor-training objective is called from this source. No provider/model/test execution occurred.

# 09 — Shared telemetry event macros

Full fixed-85f source: codex-rs/otel/src/events/shared.rs, all 68 non-final-empty lines.

The namespace helper uses a nonempty explicit namespace or DEFAULT_FUNCTION_NAMESPACE. log_event includes account id/email alongside conversation, version, originator, terminal, model and slug on the log-only target. trace_event omits account id/email and uses the trace-safe target, but both macros include every field supplied by the caller. Thus trace-safe naming does not itself sanitize arbitrary error.message or payload fields; the caller contract remains material.

log_and_trace_event deliberately emits two distinct events with shared and target-specific fields. timestamp uses current jiff Timestamp formatting. These are diagnostic emissions, not one durable accepted work record, a deterministic physical clock, or an NDU risk/cost calculation. No execution.
