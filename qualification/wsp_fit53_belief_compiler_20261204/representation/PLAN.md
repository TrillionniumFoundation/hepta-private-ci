# Fixed fit53 representation audit

This is a read-only finite diagnostic of the actual 85/48/4 checkpoint and the
two already disclosed schedules (world 0 and world 32). The native normalized
terminal-permutation qualification has already run. Its totals (442 + 350
states, 90 terminal swaps, unchanged continuation choices) are known before
this audit. This is not a blind test, model selection or a new quality claim.

## Frozen sources and inputs

Use only the source in `runtime_wsp/native08-source-recovery/later-source` and
the complete evidence in `runtime_wsp/native08-source-recovery/actual-run-20261204-v1`.
The exact input/source hashes and this plan digest are written to
`SOURCE_BINDING.json` before inspecting numeric audit rows. The pinned native
source commit is `1eaaf500e4cbe026ad17dbe411c2ae59ba6ed414`; the actual checkpoint
is fit53, not the synthetic fit11 fixture. Do not mutate inputs or re-run the
native qualification. Do not use old raw-graph values as normalized-law truth.

## Fixed questions and computations

1. Map the complete State and Public fields into the 43 public features,
   33 raw-law probability masses and 9 predictive bank coordinates. Identify
   omitted fields, determine whether they affect future rewards/transitions,
   and distinguish the raw encoder law from the normalized evaluation law.
2. Check the actual stored network dimensions, parameter count and available
   analytic inputs. Separate three continuation scores and one sigmoid belief
   from the two derived terminal action scores; do not call these financial
   option channels or independent trained Call/Put heads.
3. Reconstruct only the raw input feature program from retained States and
   pinned model/public values, with the source's separate binary64 products,
   left-to-right sums and explicit eight-lane normalization. Compare all nine
   reconstructed bank words to retained native bank words. If any differs,
   withhold claims of exact native 85-feature collisions and retain the
   mismatch. Native retained hidden/score words remain authoritative.
4. Group identical feature and hidden words in four domains: exact F64 input,
   input rounded once to F32, exact retained F64 hidden, and retained hidden
   rounded once to F32. Report group sizes and whether same-legal-mask members
   have disjoint certified terminal directions or optimal-action sets. F32
   rounding is a representation diagnostic, not a native all-F32 execution or
   a measured candidate quality result.
5. Use the retained normalized endpoint/branch enclosures and exact fee words
   to perform one outward-rounded Decimal Bellman enclosure over the finite
   native DAG. Terminal rewards are 0, 1-2p and 2p-1. Continuation rewards are
   sum(probability * (successor_value - represented_fee)). Every state must be
   covered in descending tick order. An action is uniquely certified optimal
   only when its lower bound strictly exceeds every other legal upper bound.
   Otherwise retain the set of actions not excluded by interval separation.
6. Compare the unchanged baseline and terminal-permutation decisions with
   these enclosed finite-domain optima. Report continuation-choice residuals
   separately from terminal-direction changes, and separate all-state counts
   from root value. No root-quality experiment or additional candidate edit is
   performed. A collision can establish a limitation only in its stated
   representation/arithmetic/finite-state domain; absence of a collision does
   not prove universal sufficiency or affine readout realizability.

## Fixed constraints

No random worlds, no new checkpoint, no hyperparameter tuning, no fitting,
no changes to policy scores, no gradient steps, no external provider/GPU job,
no live service or model activation. Expected local CPU work is bounded by
792 states, 853 retained branches and 33-dimensional mass propagation.
All mismatch/failure outcomes are retained. If a concrete implementation bug
blocks the diagnostic, preserve the first failure and make a separately named
correction; do not silently alter this plan or the frozen input set.
