# Native population identity backport qualification

This candidate-stack change copies the exact three-file correction from main
PR #7521 (`908dead79f407e6bf88e73a9b7b63fbe3b6f6671`). It preserves the
standalone native readout and model-port work qualified in #7535, #7543, #7544
and #7549. Its immediate parent is producer-binding backport #7553,
`966f911660b4a22c4d952a68a526d43b79d76828`, tree
`40adf5ea86700b1482e0f1c4d91a18dc7a7e7f96`.

## Failure and change

The old V2 configuration digest concatenated three tables whose entries each
contain three 64-bit fields. A valid projection edge could move into the
inhibition table without changing the serialized identity, although executing
the two configurations produces different activation vectors. A checkpoint
from the first configuration was accepted under the second.

The correction adds the lengths of all three tables and an explicit
`hepta.neuron.population-sparse-config.q24.v2.length-framed.v1` identity domain.
Canonical edge ordering remains unchanged. Old unframed V2 checkpoints return
`ConfigDrift`; there is no silent acceptance or automatic migration. The V1
profile is unchanged.

The original main preimages, exact candidate parent preimages and corrected
source blobs are recorded in the execution archive. All three parent preimages
match byte for byte. The final three source blobs also match main #7521 exactly.

## Actual validation

The selected build uses the original three crates (`hepta-types`,
`hepta-infer-core`, `hepta-neuron`) and all 27 original selected package
identities. The projection lock is byte-identical to the previously published
contract qualification lock. The original `just test` recipe runs nextest;
no direct `cargo test`, retry, timeout adjustment or assertion weakening is used.

- Old-code regression control: 8 tests run, **5 passed and 3 failed**. Two
  failures demonstrate the identity/resume defects. The third checks the
  intentional refusal of unframed V2 checkpoints. The filter excludes 221
  unrelated tests in this control only.
- Corrected complete Neuron crate: **229 passed, 0 skipped, 0 retries**. This is
  205 original tests, 3 artifact tests, 10 learner tests, 7 model-port tests and
  4 added population tests. Existing real child-process tests use the original
  compiled helper, SHA256
  `db6f92b8e218c6a8707d4788385f09e3009965a56fa5691a069c2b38dbf5b80b`.
- Original strict Clippy, `just fix`, `just fmt`, `just fmt --check` and final
  strict Clippy all passed. No tests ran after fix/format. All 150 selected
  component source files retain their tested bytes after those steps.

The first baseline compilation was killed by SIGKILL before tests ran. Its log
is retained. Only completed, reproducible build caches and an already-extracted
upstream archive were then removed; the exact same source, profile and test
command produced the regression result above. The record does not attribute
SIGKILL to a uniquely established cause.

## Scope

The execution archive includes commands, raw logs, the JUnit result, dependency
identities, complete selected-component source pins, parent proofs and before/
after source snapshots, each covered by an internal manifest. It qualifies
this Linux Neuron component composition. The immediate parent's unrelated
LearningArtifacts producer change retains its independent #7553 qualification;
it is not compiled by this three-crate projection. This is not a full workspace,
Bazel, cross-platform, production-owner adoption or useful-work reward result.
The research candidate remains separate from main.
