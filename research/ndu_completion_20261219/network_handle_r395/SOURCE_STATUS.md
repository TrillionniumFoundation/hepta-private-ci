# Network listener owner cancellation repair

Status: SOURCE_ONLY; normal Rust TEST/FIX/FMT has not run for this successor.
Production change: retain HTTP/SOCKS handles in self while wait is suspended, remove each consumed handle before another await, and abort the full owned listener set before joining.
The public handle API and original HTTP-first typed error are retained.
Five real owner fixtures are defined and independently reviewed, all UNRUN.
The source peer accepted this exact candidate with explicit runtime, cooperative-task, descendants and post-drain limits.
An abort request is not synchronous join completion. RPC cancellation is not assumed to cancel independently spawned output tasks.
The original 6b737+four-overlay gate is separate; its result cannot qualify these new source bytes.
Whole before/after identity, the new test path and the final branch lease are checked before publishing.
Normal gate remains just test --locked -p codex-network-proxy, then just fix --locked -p codex-network-proxy, then just fmt.
No model, provider, HIA, fee or budget behavior is enabled by this source publication.
