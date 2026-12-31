# Independent Bellman recursion and child-pruning review

`REVIEW_ZH.md` contains the exact mass-Bellman proof, original policy-rank and zero-branch rules, conditional child-pruning invariants, quantization counterexample and propagation bound, complexity limits, and static source review.

`RETAINED_CHECKS.json` records an independent read-only inspection of the fixed V8 run. The inspection checked all retained query keys, original policy descriptors, answer-field equality and counter sums. It did not invoke the solver, regenerate alpha vectors, repeat reference dot products, or run a native model.

`verify_retained.js` provides the same record-inspection operations as a JavaScript factory body taking `(protocol, result)`. The standalone file is supplied for review and reproduction; it was not separately executed as another qualification run. Its input must be the identified retained JSON, whose original Git blobs are included in the preserved archive.

The archive includes the ten exact Git source/result objects read during this review, their Git-blob identities and SHA-256 digests, and this independent report. All materialized objects were checked against their original Git blob IDs. The six finite authored models, zero-probability formal boundary and CPU/V8 arithmetic do not inherit the existing strict native ABI or production owner qualifications.

This review adds zero model calls, zero native calls and zero scientific samples. It makes no claim that any failed task-quality candidate is repaired.
