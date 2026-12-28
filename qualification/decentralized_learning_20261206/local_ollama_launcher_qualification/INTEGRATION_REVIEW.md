# Local-provider launcher integration review

This change adds explicit local-provider configuration to the isolated lifecycle owner. It composes with common parent b93fdebbc7253ac300cc1e8879595bc2bde6b5b5; the two existing source paths were checked against their unchanged base blobs before publication. No borrowed account store is passed to Agentd in local mode. The generated provider uses a fixed loopback Responses endpoint, no OpenAI authentication and zero configured request/stream retries. Model names, numeric client limits and mode exclusivity are validated before creating the new task root.

The complete two product source files and qualification report were statically reviewed. Model names cannot inject TOML, paths or external URLs. The existing owned-process startup/stop, new-root fence, binary identity, socket-length and private-output checks remain. This is the same-user trusted-host lifecycle profile; it does not add inference or learning authority.

## Actual qualification

The independent source at 780177fcc42ea65f4410d14116d9c342ab3dc871 plus these three paths passed nine native launcher cases. Scoped fixes, formatting and executable construction completed. These are exact component results; no claim of tests on this composed Git head is made.

ACTUAL_AGENTD_ZERO_TURN.json additionally retains a separate original real-Agentd run, job 1a24ca93077-e37d-14ad0. The actual local-provider Agentd became ready at spawn generation 1, then the supervisor stopped its own child normally after the declared one-second healthy interval. The owned sockets disappeared; the new runtime home had no auth.json. Binary/config hashes and original stdout/receipts are retained. Its measured whole wrapper wall time was 22.900 seconds (see exact result for full precision). This run started zero turns and generated zero teacher outputs. It did not repeat the nine test cases.

## Unclosed teacher gate

Actual startup is separate from an actual usable teacher capture. The observed Ollama 0.35.1 Responses converter does not emit the explicit final-answer phase required by the existing capture contract. Its Responses conversion also drops the original Chat done_reason; therefore completed status alone cannot exclude context or token truncation. No local teacher generation has been used to bypass those facts. A task-specific provider adapter preserving the same original Chat stream, terminal reason and private native association is a separate pending implementation.

Client context-window metadata is not a server KV or hard output limit. This patch does not download a model, change existing model parameters, adopt a candidate or provide independent useful-work credit. OBSERVATIONS.json contains the earlier read-only readiness observations, not a substituted generation result.
