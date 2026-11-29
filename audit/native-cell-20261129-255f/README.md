# Native Cell A+B qualification evidence

This branch preserves original local evidence for the eight-stage native Cell feature execution and task-retention change. It is separate from the source branches so publishing evidence does not change a qualified source head.

The source base is `3069c3dfc115705fd38ec51ceb09caa9d81a1bda`. `OBSERVATION.json` records exact source pins, command outcomes, full-run timing where available, and limits of each result.

- Final V2 Circuit/Cell selection: 57 passed.
- Feature integration: 5 passed on the unchanged feature source, before the B-only wire-version edit.
- Full neuron library: 205 passed on unchanged neuron source, using the actually built helper.
- Original scoped read-only Clippy including tests: passed on final source.
- Automatic fix attempt: failed after changing inherited test reexports. The four unrelated automatic edits were preserved and restored; this failure is not relabeled as success.

Archives include failed attempts as well as successful ones. Their bytes and SHA256 values are in `OBSERVATION.json`; they are test evidence, not an installable model.

Intermediate source commits were independently replayed and checked for module/export/import assembly. Their own original CI status remains separate. There are no raw-root, host-launcher, or pending-work changes here. No scientific, consent, adoption, or payment claim follows from these engineering gates.
