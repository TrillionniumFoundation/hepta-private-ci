# Cell history source in the Agentd plasticity bootstrap

## Change

The optional process bootstrap can now select one original Cell history source
through `cell_history`, alongside the existing legacy `neuron` descriptor.
Exactly one source is required. Legacy Sparse recovery keeps its original path.

The Cell descriptor uses schema `hepta.agentd.cell-sparse-history.v1`. It contains
the original journal and independent witness locations, frozen admission
definitions, the expected witness head, and an exact historical action query.
Native owners reopen and verify this material; the descriptor does not supply an
eligibility trace or a replacement checkpoint.

The selected action retains its original action subject, native Sparse
eligibility, effective composed weights and generation after later journal work.
The existing NDU and artifact checks still bind the independent outcome and
parameter-signal values to that original action. The current shared journal head
is not substituted for the action subject. Temporal and unknown schemas reject.

## Qualification

The actual `codex-hepta-agentd` package and library test binary compiled from
base `305348a50f1679a5c3e1c618a7143ae3824d9773` with the exact fifteen-file
candidate overlay in [QUALIFICATION.json](QUALIFICATION.json). The original
190-member Rust workspace, Cargo manifest and lock were retained; this run did
not use the earlier reduced qualification workspace.

```text
just test -p codex-hepta-agentd --lib --offline --locked --test-threads=1 \
  -E 'test(plasticity_process_bootstrap) | test(plasticity_owner_evidence)'
just fix -p codex-hepta-agentd --offline --locked
```

The test command passed **17 tests**, with **267 skipped**, followed by a
successful scoped `just fix`. The selected tests cover the existing resolver
checks, native Cell history JSON recovery, original parameter signals after later
actions, witness/definition/agent/subject substitution rejection, source-file
alias rejection, and existing bootstrap boundary checks. All fifteen candidate
source hashes stayed unchanged after lint. This is scoped Agentd qualification,
not a full workspace test sweep.

The first actual package attempt stopped because the original locked
`aes v0.9.3` archive was absent from the offline cache. Exact locked dependency
acquisition closed that gap. The next attempt compiled for 896 seconds before
`hepta-fleet` reached its compile-time include of
`docs/modules/MODULES.json`, absent from the Rust-only sparse materialization.
The file was recovered from the same pinned Git blob
`e4a5965a06b0af917130bd929158e714684a91bc`; its SHA256 is
`be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`.
No substitute input, dependency change or workspace projection was introduced.

Clippy also applied two automatic fixes in the unrelated existing
`compaction_checkpoint_host.rs`; those changes are excluded from this
publication. Detailed host and job logs, earlier failures and source-bound
receipts remain in the private Library. The public JSON records the exact source
and input identities, commands, results and limits.

## Review stages and remaining boundary

The six-file addition is divided into three review stages: native descriptor
codec and recovery; the Cell branch and its behavioral tests; then the process
source selector and caller wiring. The final tree contains the complete route.
The previously landed nine-file historical-action/resolver layer is retained.

The real Cell branch was exercised using original file-backed owner and witness
fixtures and native NDU/artifact resolvers. The actual process loader and selector
compiled in their original package. A live process startup with production owner
data, a subsequent learning proposal and adoption, and an external task outcome
were not executed by these tests. This change does not establish model
capability, multimodal task performance or complete RSI closure. The run covers
Linux Cargo builds; Bazel, macOS and Windows remain outside this qualification.
