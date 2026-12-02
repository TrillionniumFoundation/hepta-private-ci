# Actual native-neutral owner result

The native-neutral creator, idempotent reuse and owned guard have now passed the
approved minimal actual-checkpoint qualification. The scientific driver was
frozen at private-ci commit81fa513159e77709a79bec3165bb5fe6031c00e0 before the
three requests. Runtime source: f4ff8a2fd4f601ea71c9a9c9ccb43615642f3594.

Authoritative H job:1a2353ca3c3-50d7-1f3c, succeeded, exit0, no replay.
RESULT SHA256:956e1654a4ebbe904a56ec4c019a49f25dd58584fd92db7957a7aa7fabe89662.
SOURCE_SEAL SHA256:d8734362557d72644821423d2bab8ae5dc64b467f5e62f80ddff8580691d4c8d.
Exact debug binary:492340416 bytes, SHA256
86ec79252799c512eded09a5af53cf143a38baf1bec331cb1855dfa34639de99.
The binary was copied without stripping or rebuilding; all four ROG dynamic
library hashes match the old08 execution environment.

## Observed behavior

- Native CREATE used the actual original4324 lossless container/checkpoint and
  constructed the complete699128-byte canonical-neutral4373 container with zero
  model forwards. The appended49 words copy oldB; original4324 words are intact.
- Identical CREATE_REUSE returned the same ID and receipt except reused=true;
  its model-forward count is also zero. The manifest's declared ID and its
  independent domain-separated derivation both match the creator receipt.
- Exactly one owned normalized roundtrip ran on preselected ordinal78, OOD/14.
  Its345-state complete graph has13 changed terminal actions, no changed
  continuation structure, no certified-negative or unresolved states, and gross
  root improvement [0.031517013173288415,0.03151701317412817].
- The complete per-world quality JSON row, including each represented f64 word,
  equals the old08 row for this world. This is a quality-row comparison; it does
  not claim a new all-state hidden/head-word audit for the owner binary.
- The candidate changes28 tail words,196 bytes. Its full container SHA256 is
  1c45201e724e8b66cb73ad953c3fc593021509bd527e5c3a44992d7cf926d5de.
  The inverse and both neutral containers have full SHA256
  343f9ca713662f52787d119e8e3a09fbfe6bdc1a17dc79f376411e6c806776e9.
  Direct complete-byte comparisons pass, not only tensor/digest comparisons.
- Original workspace base4324, workspace neutral4373 and owned neutral4373
  remain unchanged. Artifact directories are0700; model/manifest files are0600,
  ownerUID1000 and singly linked.

The driver recorded0.947404391 CPU seconds and1.838156248 wall seconds after
standard-library imports and before final RESULT/MANIFEST serialization,
including native child rusage. These are workload duration observations, not a
calibrated NDU price. The three native child CPU durations were approximately
0.027794,0.028309 and0.058261 seconds.

## Scope and remaining boundaries

This closes actual-checkpoint qualification of native neutral construction and
its private capability connection to the existing tail-edit/inverse guard.
Local source qualification passed93 all-feature and75 no-default-feature scoped
tests, both clippy modes, format/package/ledger gates and the research build.
Formal full CI remains separately tracked; this is not a shipped release result.

Original08 whole128/59256-state science evidence is unchanged and independent.
This single-world owner qualification does not repeat or replace that evidence.
Old NumPy/native hidden-word parity failure remains recorded. No fresh512 input,
new world, gradient step, active production model switch or production rollback
was performed. Exact inverse artifacts do not establish active-pointer rollback
or process-crash compensation. Generic1024 and typed4324 edit budgets remain
unchanged.

The gate uses declared_edit_cost=0 and minimum_net_gain=2^-20 for this fixed
mechanism qualification. Calibrated per-inference cost and an actual registered
NDU scalarization/normalization binding remain open. The fixed-cohort aggregate
cost frontier and the125 zero-gross-root counterexample to positive-cost
all-state net noninferiority remain distinct.
