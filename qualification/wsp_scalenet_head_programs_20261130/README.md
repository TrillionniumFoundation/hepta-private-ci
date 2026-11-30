# Fixed gradient-free head-program generator

The pure NumPy generator emits the30 predeclared center/head programs from
original weights, existing CCA weights and matched TRAIN embeddings.
It performs one shared Procrustes SVD and positive per-view weight-norm matching.
It neither evaluates losses nor chooses a candidate, and calls no model.

PROOF.md gives the alignment derivation, exact real-arithmetic gauge boundary,
epsilon counterexample, finite computed-loss minimum scope and original-BP
objective-computation difference. The outer experiment must bind real inputs,
evaluate every stored candidate and gate the unique TRAIN winner on DEV.

Three new deterministic CPU control groups already passed on Python3.14.4 /
NumPy2.4.1. Torch was not imported. No private model/data, GPU, gradient, encoder,
objective or old control was used. Full child cost was.340883 CPU seconds /
.418599 wall seconds. Complete original receipts and pins are retained.
This PR's workflow checks source/receipt identity and formatting only.
