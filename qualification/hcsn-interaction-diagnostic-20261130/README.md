# Frozen HCSN train/dev interaction diagnosis

This fresh NumPy run identifies two separate limitations in one original
`n8-s17011` HCSN case: an additive PFT readout misses an available cross-lane
interaction, while a correct Boolean weight program still inherits errors in
the parent's component decisions. It uses the original sealed 192 training and
64 development rows. It does not access the final test, rerun the HCSN parent,
train the parent, load the archived `.pt` heads, or demonstrate a live user
training system.

## What was fixed before observation

`PROTOCOL.json` was written after source inspection and file hashing, before
opening the numerical arrays or observing local metrics. It specifies exactly
two new fits, one candidate, no parameter grid, no subsequent selection and
retention of every result. `LAUNCH.json` pins the protocol and executed runner.
The run completed on 2026-11-30; the underlying feature caches and parent are
historical inputs.

Both new arms use a common 20-coordinate mean computed from the two training
lanes. With `A = a - mean` and `B = b - mean`, their feature maps are:

| Arm | Feature map | Dimensions | Fitted coefficients | Normalization scalars |
|---|---|---:|---:|---:|
| Centered concatenation | `[A, B, 1]` | 41 | 123 | 61 |
| Fixed symmetric interaction | `[A+B, A*B, 1]` | 41 | 123 | 61 |

The multiplication is coordinatewise. Both maps use their own training-only
RMS scale with floor `1e-6`, reused unchanged on dev. Each makes one dense solve
of `(X.T X + 0.2 I) W = X.T Y`, where `Y = 2*[AND,OR,XOR]-1`; all coefficients,
including bias, are regularized. They use the same labeled rows and solver
shape, and each constructs 346,368 Gram/RHS product terms. The interaction map
adds 20 additions and 20 multiplications per row. Equal readout dimensions and
fit budgets do not imply identical complete workflow cost.

This candidate follows the declared task's symmetry and the absence of joint
terms in concatenation. It is a manually specified diagnostic feature program.
No feature coordinate, regularizer or candidate was chosen using dev scores.

## Actual observations

All entries below are correct counts; train has 192 rows and dev has 64.

| Arm | Train AND | Train OR | Train XOR | Dev AND | Dev OR | Dev XOR |
|---|---:|---:|---:|---:|---:|---:|
| New centered concatenation | 179 | 182 | 112 | 63 | 56 | 32 |
| New fixed sum/product | 179 | 181 | 165 | 64 | 56 | 55 |
| Original pinned PFT candidate, reference only | 177 | 181 | 104 | 63 | 54 | 33 |
| Original strict rule on cached parent logits, reference only | 177 | 180 | 167 | 63 | 56 | 55 |

The primary comparison improves dev XOR from 50.0% to 85.9375%, or 23 net
correct rows. Its paired changes are 28 previously incorrect rows fixed and
5 previously correct rows broken. AND gains one net row. OR fixes two rows
and breaks two, leaving its accuracy unchanged. This is no guarantee of
per-example preservation or old-task retention.

For XOR, training signed-target MSE changes from `0.9373951173` to
`0.3504829961`; dev MSE changes from `1.0703208863` to `0.4376292603`.
The full result retains all rule metrics, source-group accuracies, Brier scores,
cross entropy, exact coefficient hashes and raw numerical outputs.

The two reference rows have distinct purposes. The PFT reference evaluates the
exact pinned historical candidate with its archived normalization; it is not
refitted. The strict reference applies the original published-in-repository
coefficient matrix to the cached parent margins. It performs no supervised
fitting. These references are not matched-budget alternatives to the two new
fits, and this run does not compare their original training times.

## Why exact analytical operators need not yield accurate task decisions

The original `SmallHCSN` source defines 20 coordinates as four receiver neurons,
each exposing `[value, risk, signed_event_rate, event_rate, margin]`. Value is
a discounted continuation calculation, risk is a first-event probability,
and the signed event rate carries the signed content channel through the
population flow. The raw signed density tensor is not exposed directly to the
readout. Only the final step's receiver features enter this experiment.

The strict rule uses the two parent classification margins `x` and `y`:

```text
AND = (x + y - abs(x-y)) / 2
OR  = (x + y + abs(x-y)) / 2
XOR = abs(x-y) - abs(x+y)
```

For all 192 train and 64 dev rows, component margins are nonzero and these rules
agree with the Boolean composition of the parent's two predictions. This is
an actual check of the operator's conditional correctness. It does not make
those component predictions true.

On dev the parent classifies lane A correctly in 59/64 rows and lane B in
60/64. There are 55 rows with neither component wrong, five with only A wrong,
four with only B wrong, and none with both wrong. Exactly those nine one-sided
component mistakes account for all nine strict XOR errors. The original
train-only RNG formula reconstructs the component labels, and their composed
labels are checked against the sealed cache before this attribution is used.

That ceiling applies to the strict composition of those component decisions.
It is not a proven ceiling for every readout of the full features. In a
separately labeled post-observation comparison of existing predictions, the
learned sum/product arm and strict rule disagree on four dev XOR rows: the
same total correct count does not mean the same errors. No fitting or feature
selection followed that comparison.

The additive PFT and the two new fitted heads solve different representation
problems. For a purely additive score `f(a)+g(b)`, general XOR cannot be realized
over all four binary combinations. Adding a fixed interaction changes the
functions available to a linear readout. Solving the old additive normal
equations more accurately cannot add that missing function.

## Conditioning and redundancy

| Training-matrix quantity | Centered concat | Centered sum/product |
|---|---:|---:|
| Rank at relative singular-value threshold `1e-12` | 41 | 41 |
| Rank at relative threshold `1e-6` | 41 | 41 |
| Condition number of normalized X | 337,888.16 | 338,538.95 |
| Condition number of `X.T X + 0.2 I` | 18,687.00 | 18,794.17 |
| Energy participation rank | 2.2623 | 2.3375 |
| Components containing 99% of energy | 6 | 7 |
| Max absolute normal-equation residual | 1.99e-13 | 1.99e-13 |

The accuracy change accompanies a changed representation, with very similar
conditioning and solve residuals. It is not evidence that one solver is more
accurate or faster.

Across the 384 training-lane observations, the centered original 20-coordinate
features have full rank at `1e-12`, rank 18 at `1e-6`, condition number about
2.43 million, and 99% of unscaled energy in two directions. That last statistic
depends on the physical units. The normalized 41-column matrices above also
have low energy participation, and receiver pairs 0/1 and 2/3 have correlations
above 0.999 within every semantic channel. These are concrete indications of
redundancy in this particular parent and data family, not proof that the full
system has intrinsically only two useful degrees of freedom.

## Measured cost and scope

The actual child process used 0.127524 user-plus-system CPU seconds and
0.164286 seconds from launch through exit. Its internal measured scope,
starting before the NumPy import, was 0.0858286 wall seconds and 0.0856782 CPU
seconds. Process peak RSS was 27,865,088 bytes. Thread environment variables
were fixed to one. The files record all phase timings.

Individual fit timings are single observations in a fixed order; first-use
library overhead is visible. They must not be interpreted as a speed ratio.
No BP fit, original parent training or parent feature forward was executed.
This fast cached-feature calculation establishes neither total training savings
nor an end-to-end system speedup. Historical feature-forward observations are
not charged as fresh execution.

## Implication for Hepta

This gives a concrete reason to test typed interaction operators at a Cell
message boundary. A small, fixed composition can be more useful than spending
more precision or iterations on an additive readout. Any production use needs
a new feature-program/normalization binding, actual operator execution and
cost accounting, independent retention/evaluation, and admission of a new
candidate. It cannot reuse the old PFT candidate's identity or existing Chain
receipt after changing the feature map.

The run does not discover a topology, produce a self-organizing circuit, or
show that a language such as HIA alone improves learning. It also leaves the
parent's recognition mistakes and representational learning unresolved.
Gradient-free local solves and weight programs may be useful components of a
hybrid training system; these observations do not establish replacement of all
backpropagation or aggregation into a new foundation model.

The dev set is historical, reused, and only four source groups from one parent
seed. The original task family and rules were known when the fixed diagnostic
was designed. This is a mechanistic finding for subsequent independent
evaluation, not new final-test evidence. No final-test file was opened.

## Files and reproduction

The package contains the predeclared protocol, executed NumPy runner, exact
launch settings and clocks, unmodified result JSON and numerical outputs,
post-observation reference comparison, and a content manifest. Input data and
model checkpoints are not duplicated. All nine opened source/data files have
exact byte hashes in the protocol and result. The original train cache is
`a78c3d54...037362b`; dev is `ff99500b...a30ba63`; the complete hashes are retained.

With those original files available in the directory layout specified by the
protocol, use a fresh output directory:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
python3 -B run_diagnostic.py \
  --input-root /tmp/pft-cross-repo-d965 \
  --output /tmp/hcsn-diagnostics-replay
```

The runner checks every declared input hash and the original seal before
fitting. It imports NumPy and standard-library modules only. It does not import
the historical Torch source, deserialize model pickles or construct a test
split. The `originals/programs-v1/PROTOCOL.json` file names the original train,
dev and test source IDs as metadata; only train and dev numeric arrays and
train/dev RNG label reconstruction are used.
