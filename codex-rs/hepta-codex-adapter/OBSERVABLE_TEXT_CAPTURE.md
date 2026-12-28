# Completed observable text for Cell learning ingress

The HMI adapter can now mint an immutable observation from its private live event state:

```rust,ignore
let observed = requests.capture_observed_text_turn(
    &terminal.scope,
    original_request_id,
    original_submitted_text,
)?;
```

Call this after draining the actual terminal event and before retiring its output scope. Capture requires a current, unfenced owner/output scope; the exact pending request and canonical input digest; the actual matching text-only UserMessage; a completed, error-free terminal; and final text for every observed AgentMessage. Started-only items and deltas arriving after a final remain incomplete until a genuine later final arrives. A new pending submission clears its own evidence.

The returned type has private fields, getters and serialization. It has no public arbitrary constructor or deserializer. A caller-created public terminal event cannot supply or replace the observed input or text. It retains bounded original text items in the adapter's first-text-observed order, plus the concatenated output, binding and exact scope.

Three identities serve distinct purposes. The origin binds the request and actual turn within the principal/device/logical session and server thread/session, excluding reconnect/output generations. Content binds the origin and original input/output. Provenance additionally binds the full observed owner/output scope. Repeated capture does not mint a new independent sample.

The source text is an observation, not the complete prompt or provider-internal trajectory. All downstream replay uses still require the actual source owner's current authorization. This API does not persist data, call a teacher, train a Cell, evaluate task quality, or adopt a model. The direct utility evaluator must obtain separate actual paired outcomes; unknown teacher action support cannot be replaced by an invented propensity.

Qualification command, fixed controls and retained failure policy are in the associated research protocol. Results are added only after actual execution.
