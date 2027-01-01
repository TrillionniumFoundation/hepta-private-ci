# Distinguish projection and inhibition in population configuration identity

Base: `67303c23bf170fc0d9193865455efd0d262e9e1b`.

## Reproduced defect

`PopulationSparseConfigV2::digest` serialized three adjacent tables as triples
of 64-bit values without table lengths. Two valid configurations could therefore
share the complete 420-byte preimage and SHA256
`8108423dcf9407431c342d50601065c43864520b88d6dfaa6272d8f51cb9fb67`:

- Both have six base projections from temporal coordinate 0, with weight Q/2.
- One adds temporal projection `(1, 0, Q/4)`.
- The other instead adds inhibitory edge `(1, 0, Q/4)`.

The actual Rust implementation produced different first-tick activations but
the same identity. A checkpoint made under the first configuration then resumed
successfully under the second, bypassing the intended `ConfigDrift` refusal.
The two new defect regressions failed on the original production source; five
other selected controls passed. The original failure output is retained.

## Change and compatibility

The explicit domain
`hepta.neuron.population-sparse-config.q24.v2.length-framed.v1` binds the three
table lengths before their entries. Canonical edge ordering and all numerical
rules are preserved. An old unframed V2 checkpoint is refused as `ConfigDrift`;
there is no automatic migration or fallback to an ambiguous identity. The
durable V1 sparse profile and its journal encoding are unchanged.

Four regressions cover distinct-law identity, cross-configuration continuation,
canonical edge permutations through two ticks, and refusal of the actual old
identity. This addresses parameter identity for the pure V2 mechanism. The
repository has no ordinary production caller or durable encoding for V2, so it
does not establish deployed exploitation, production adoption, learning gains,
or any payment qualification.

## Actual validation

- Rust 1.96.0, nextest 0.9.152 and just 1.59.0.
- `just test --offline --locked -p codex-hepta-neuron` on the full checkout first
  stopped before tests because the cached registry lacked unrelated workspace
  dependency `gix-imara-diff`. That failure remains in the archive.
- A three-crate source projection used the unchanged neuron, infer-core and types
  crate sources, original crate manifests and original `just`/nextest runner.
  Its 27 resolved dependency names, versions, sources and checksums match the
  original lock. Only workspace membership and unused patches were reduced.
- The original nextest configuration initially refused absent unrelated package
  filters. The scoped run then retained the original applicable 30s × 2 watchdog
  and local profile; the command explicitly set zero retries. The projected
  manifest, lock and scoped configuration are all retained.
- Original-source selected run: **5 passed, 2 failed**. Final candidate whole
  neuron crate: **144 passed, 0 failed, 0 skipped**, with zero retries.
- Strict `just clippy --offline --locked -p codex-hepta-neuron -- -D warnings`
  passed, including tests, on the same projected source.
- Original `just fmt` and `git diff --check` passed. Formatting changed whitespace
  and two trailing struct-literal commas. Exact tested preformat sources and the
  formatting diff are retained. Tests were not rerun after formatting, following
  the repository instruction; final published bytes need their own normal CI.

`OBSERVATION.json` identifies the 15-member execution archive. The archive's
manifest covers every other member by size and SHA256; all were read back and
verified after archive creation. This local result does not substitute for
full-workspace, Bazel, Windows, macOS or exact published-head CI acceptance.
