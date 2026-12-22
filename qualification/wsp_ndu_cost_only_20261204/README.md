# Native cost-only Q32 NDU on the fixed four-policy graph

The actual original Rust NDU implementation was invoked on every distinct
legal-path fee/terminal signature from the complete two-world graph:
**2661 paths, 12996 Q32 output words, 10332 fee conversions and 2661 complete
receipt digests all pass independent exact verification.** The study also
computes four frozen policies over 792 native states and 5219 accumulated-cost
states using exact outward probability intervals.

The joint Belief+Q edit is noninferior to the frozen derived baseline throughout
both comparison domains and lies within 4e-12 of the unrestricted augmented
Bellman optimum at both roots. However, **it strictly loses to the accepted
Belief-only policy at two OOD counterfactual states and ten accumulated-cost
contexts**. Root performance does not replace the retention gate.

## Source qualification: read before interpreting “original”

The historical label `original` in frozen inputs means the fixed **derived
research baseline** with SHA-256
`d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c`.
It is not the recovered original training endpoint
`608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`.
The source-recovery audit reports exactly 147 Q-word differences and identical
other fields. Frozen names, plans, data and results are preserved; this note
corrects their interpretation without relabeling an executed experiment.

The native probabilities here are the already qualified **row-normalized stored
model law**. They are not the separately recovered synthetic environment truth
law. The two scenarios were previously exposed. This is a finite mechanism and
arithmetic qualification, not independent generalization or market evidence.

## Read and replay

- [Chinese report](REPORT.zh.md)
- [Frozen mathematical contract](THEOREM.md)
- [Frozen prospective plan](PLAN.md) and [exact source/input seal](PLAN.json)
- [Scope and source interpretation](SOURCE_SCOPE.md)
- [All negative Belief-retention counterexamples](COUNTEREXAMPLES.json)
- [Portable arithmetic replay](REPLAY.md)

```bash
python verify_bundle.py /absolute/path/to/this/directory
```

The archive stores large outputs losslessly compressed. The verifier restores
them only in a temporary directory, checks all identities, repeats the frozen
exact graph calculation and independently verifies all native output words
and digests. It makes no model, cloud, training or native-execution call.

Native receipts retain `DENY_ALL`; no online module, learned parameter, guard,
production admission or active pointer changes. Previous linear owner acceptance
and rejection are retained verbatim and are not replaced by this new objective.
