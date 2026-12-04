# Certify the actual stored CTMC transition approximation

The actual fit53 checkpoint stores three 33-state generators and twelve
transition matrices. This study establishes outward finite-matrix bounds for
their agreement. A separately implemented interval calculation verifies all
13,068 entries. It also records and corrects a small but real premise error in
the subsequent policy-transfer constant. No checkpoint weight is edited.

## What was established

The initial SciPy numerical audit found maximum entry disagreement of about
2.46e-14 and maximum row-L1 disagreement of about 7.15e-14. Those observations
are retained as numerical results, not treated as certificates.

The literal F64 generators have row-sum defects, at most about 2.77e-17.
Interpret all off-diagonal words exactly, and form conservative G* by setting
each diagonal to the negative exact row sum of its off-diagonal entries.
The primary certificate uses 512-bit outward integer arithmetic and
uniformization, with lambda 128, explicitly bounded exponential and Poisson
tails, and at most 372 matrix powers per drive. All twelve matrices pass the
predeclared entry-error 1e-10 and row-L1-error 1e-9 requirements. The computation
takes 16.533710 seconds on one CPU.

The literal represented G is not silently relabeled as G*. Its diagonal
perturbation has a separate Duhamel/Gronwall bound, at most
`t*delta/(1-t*delta)` when `t*delta<1`. Every table result retains the exact
rational perturbation, entry, row-L1 and row-normalized-kernel bounds.

The independent implementation uses a different construction: 384-bit
outward integers, time divided by 1024, an alternating exponential series,
128 Poisson powers and ten matrix squarings. All 13,068 resulting enclosures
are contained in the primary enclosures. It reproduces every reported exact
error fraction and explicitly checks all 396 row sums are positive. This
audit takes 7.040656 seconds, imports none of the primary code, and performs
no model evaluation or training. It compares rigorous intervals, not two
rounded floating estimates.

## Retained error and exact correction

The primary matrix proof passes. Its original final transfer formula uses
the rational fee cap 0.24, which is too small for one represented native fee.
The complete 853-branch census contains the exact fee

`4323455642275677 / 18014398509481984 = 0.24000000000000005` (display rounded).

This exceeds exact 6/25 by `21/450359962737049600`. The original transfer
arithmetic therefore matches a false strict premise. The source, plan and
result are preserved unchanged; their old transfer constant is superseded.

The arithmetic-only successor checks every fee is in [0,1/4], every branch
strictly increases integer tick within 0..6, every transition row has positive
sum, and all 13,068 certificate entries reproduce the reported normalized
error bounds. It does not recompute an exponential or run a model. Using
payoff span 7/2 gives the corrected **root policy-gain transfer error bound
3.4016305397455153e-12**, with its exact rational retained. The successor
takes 0.536625 seconds and agrees exactly with the independent audit.

## What this means for the actual model

For a fixed observation-history policy, fixed initial latent and decoder law,
and at most six physical transition ticks, per-tick row-L1 difference epsilon
gives trajectory total-variation difference at most `6*epsilon/2`. The
corrected payoff span bounds a root policy value by `21*epsilon/2`; a comparison
of two fixed policies is bounded by `21*epsilon`.

Only the environment transition description changes in this transfer. The
policy's own raw-table features and action mapping remain frozen. Replacing
the model's feature-construction tables could change its actions and is not
covered by this theorem. The endpoint propagation is included in the same
six ticks. The theorem does not give uniform rare-history posterior bounds
or transfer the full counterfactual-state noninferiority gate.

The frozen checkpoint d64fe724…b8f0c is a previously edited continuation
incumbent. The recovered true training-final 608e4f54…b937 differs only in
147 Q-head words; these generator and transition fields are identical.
The bound compares two representations of this same learned finite-grid
law. It does not prove the physical constructor, continuum first-passage
limit, agreement with the independently recovered benchmark generator,
decoder population truth, or market profitability. In particular, precise
numerical agreement of T with exp(tG) is not evidence that learned G is the
right environment model.

## Reproducibility

`verify_archive.py` verifies all published manifest entries and exact
cross-result arithmetic without repeating model calls or claiming to rerun
private inputs. The primary matrix archive, numerical arrays, native fee
source and checkpoint are bound in `PRIVATE_EVIDENCE_PINS.json`; the programs
and sealed plans retain exact input locations, sizes and hashes. The
independent result and detailed mathematical review are included unchanged.
The original fee-cap failure is a first-class retained result.

No active model, service, broker order or production admission changes.
