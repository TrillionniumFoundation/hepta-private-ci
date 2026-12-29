# History sufficiency at the direct-stem input boundary

Research date: 2026-12-28. This experiment is an incremental diagnostic for the
existing cell review, not a replacement architecture or an RSI benchmark.

## Engineering question and exact source boundary

The repository's `tools/hcsn/direct_stem_20261227/consumer.py::forward_checked`
accepts F32 inputs of shape `[batch,time,32]` and an optional per-layer
`(boundary,ready)` state. The upstream `HCSNStem.forward` returns a new state;
omitting that state on the next call causes the blocks to use their configured
initial values. The typed contract calls its 32 inputs caller-supplied,
dimensionless coordinates. It does not promise that a current observation is a
sufficient statistic for every task or that a head name provides memory.

This is a legitimate stateless invocation, not an implementation bug. The risk
is a caller treating independently evaluated windows as a continuous-history
cell without passing the returned state or an adequate history representation.
The diagnostic makes that contract error observable and separately measures
the retained history signal in the actual analytically programmed smoke stem.

`DirectProgram("smoke")` supplies every actual parameter from the existing
compiler: two blocks, width 64, input width 32, seven four-dimensional heads.
Its existing upstream-source check runs before evaluation. No weight is trained
or edited. The default backend reproduces the frozen renewal equations in NumPy
F32; it is not labelled native Torch or HIA. `--backend torch` builds a temporary
checkpoint with the original `build`, verifies/loads it with
`load_direct_stem`, and uses the original `forward_checked` for the entire
experiment. Temporary checkpoints are removed after the result is written.

## Predeclared task and information boundary

The plan is a constant in `diagnostic.py`. No selection or retuning is performed
after seeing the future results. All inputs are in the source contract's domain.

Let `C` be a fair sign, `A` an amplitude in `[0.35,0.85]`, and `Q` a query sign.
The first event contains `C*A` in the declared cue coordinate and the marker
`x[28]=1`. Intermediate events contain bounded nuisance coordinates. The final
event contains `Q` at coordinate 31. The desired noiseless response is `C*Q`.
A label is flipped with probability `p=1/8`, independently of the input.
Examples are generated in matched pairs with `C=+1,-1`. Nuisance, amplitude,
query, and the sampled flip are shared within each pair. Thus current inputs
are byte-identical while the two labels are opposite. Pair identity, label,
seed and sample position are never included in the readout features.

The order-sensitive task supplies `C*A,-C*A` as its first two cues. Reversing
this prefix changes the correct response but leaves its sum/mean unchanged.
All other coordinates are matched. Therefore a mean summary provably loses
the needed information on this task even though it has seen the whole stream.

| Task | Cue coordinate | Cues | Query | Train gap | Future test gap |
|---|---:|---|---|---:|---:|
| Development recall | 0 | one | +1 | 2 | 4 |
| Future context binding | 4 | one | random sign | 4 | 12 |
| Future order-sensitive recall | 0 | opposite pair | random sign | 4 | 16 |
| Future long-delay recall | 4 | one | random sign | 16 | 96 |

Gap counts the intervening nuisance events after the cue prefix and before the
final query. The time coordinates are model steps, not physical seconds.
Each task has 64 independent training pairs and 128 fresh test pairs. The seed
is `2026122801 + 100*task_index`, with `+1` for the test stream. This is 512
training examples and 1,024 test examples in total; pair members are dependent.
There are 39,552 full-stream event presentations across train and test.

The representation compiler, task specification, ridge coefficient and readout
grammar are fixed before all four tasks. Each new task receives a fresh readout
fit with the same 128-example budget, then that readout is frozen before its
future longer-gap window. This tests new-task decodability and horizon shift.
It does not test zero-shot instruction understanding, transfer of learned
improvers, or continuous learning of the shared stem.

## Methods and explicitly different retained information

All methods receive the same raw stream and current query. They differ in the
history they retain. The complete history is not secretly available to a
stateless method at readout time.

| Representation | Retained information at query | Logical persistent bytes/sequence |
|---|---|---:|
| Current observation | Final raw event only | 0 |
| Fast window 4 | Mean of last four raw events; equivalent bounded ring buffer | 512 |
| Stream mean | Mean of all events; running sum plus event counter | 136 |
| First-cue latch | First marked cue value and seen flag | 5 |
| Direct temporal hidden | Final hidden output after the full source trajectory; can be streamed with returned state | 1,024 |
| Direct reset at query | Original source stem on only the final event, `state=None` | 0 |

These are compact state payload sizes, not measured Python object or process
memory. Current inputs and temporary forward workspace are excluded. The report
also records process peak RSS where the host provides it. Fast-window and mean
features are computed using their equivalent array expressions in this small
batch experiment; no production streaming adapter is implemented here.

The latch is a deliberately task-informed, hand-coded sufficient statistic. It
is a strong information baseline, not a learned artificial neuron. It adds real
history access relative to the stateless baseline and does not have the general
functionality of a model. The comparison must not be described as an equal-
compute architecture contest.

For a representation `Z`, every fitted readout uses the same declared grammar
`[Z, Q*Z, Q, intercept]`. The interaction explicitly supplies a simple known
task-composition operation to all methods. Features are centered and scaled
using training data only, with a fixed scale floor of `1e-6`. Ridge coefficient
is `0.01` per training example; the intercept is unpenalized. Decisions use the
sign of the fitted score. Probability estimates clip `(score+1)/2` to `[0,1]`.
Feature widths and fitted coefficient counts differ and are reported. No
hyperparameter sweep, selective seed dropping or post-test head tuning occurs.

## Conditional theorem and proof

For any representation `Z=f(history)` and square-integrable target `Y`,

`inf_h E[(Y-h(Z))^2] = E[Var(Y | Z)]`.

Proof: condition on `Z` and expand the square around `E[Y|Z]`. The cross term
has conditional expectation zero, leaving `Var(Y|Z)` plus the nonnegative
`(h(Z)-E[Y|Z])^2`. Conditional expectation attains the infimum. The statement
allows arbitrary measurable heads; adding more downstream heads cannot recover
information that the chosen representation has discarded.

For the binary label above, any representation identical for the two matched
histories has posterior `P(Y=+1|Z)=1/2`, because `C` is a fair independent sign.
Its Bayes classification error is `1/2` and its optimal probability Brier loss
is `1/4`. With the first cue and query retained, the posterior is either `p` or
`1-p`; the Bayes classification error is `p=1/8`, and the optimal Brier loss is
`p*(1-p)=0.109375`.

The same collapse proof applies to the order-sensitive stream mean and to a
finite window after both cues leave the window. It also applies to any
deterministic stateless model of the identical final event, including the
source stem invoked with `state=None`. It does not prove that every recurrent
model reaches the full-history bound or that a weak linear probe establishes
absence of information in a distinct recurrent representation.

## Measurements and meaningful numerical checks

The report retains all 24 task/representation comparisons. It records observed
test accuracy and clean-rule accuracy separately. `expected_label_error`
integrates a fresh flip from the known generative distribution conditional on
each test input; it is not an estimate inferred from the observed label.
`expected_brier` similarly integrates the label noise. Observed finite-sample
accuracy can exceed or fall below `1-p` without contradicting the Bayes bound.
No confidence interval that treats pair members as independent is used.

Before fitting, checks verify:

1. Whole-sequence and split-sequence evaluation agree when the real-shaped
   recurrent state is passed across the split.
2. The two opposite-history members produce identical output when evaluated
   with a reset at the final query.
3. Opposite two-cue prefixes give identical stream means.
4. The F32 channel functions agree with the existing independent scalar
   reference, including both sides of the boundary.
5. The affine state update agrees with the existing independent 512-step RK4
   integrator on selected channel values.
6. Optional Torch validation compares hidden output, all seven raw heads and
   every final state against the real artifact consumer on a frozen fixture.

The source hashes, compiler parameter count, input-byte hashes, seeds, actual
sample/event counts, CPU wall time, per-feature extraction time, fit time,
software versions and logical state sizes accompany the result. Timings are
single-run diagnostics, not statistically qualified latency benchmarks.

## Reproduction

From the repository root, with NumPy installed:

```bash
OPENBLAS_NUM_THREADS=1 python3 research/cell_rsi_audit_20261228/stem_aliasing/diagnostic.py --output research/cell_rsi_audit_20261228/stem_aliasing/local_result.json
```

On a second environment with Torch already available, use the source consumer
for every model evaluation, including an explicit NumPy/Torch comparison:

```bash
OPENBLAS_NUM_THREADS=1 python3 research/cell_rsi_audit_20261228/stem_aliasing/diagnostic.py --backend torch --output research/cell_rsi_audit_20261228/stem_aliasing/colab_result.json
```

`--torch-check` alone keeps the default NumPy experiment but adds the original
consumer parity fixture. Output timing and environment fields naturally differ
between runs. No GPU is required and no cloud job is claimed until its result
and runtime receipt exist.

## Interpretation and next implementation decision

The first local run retained a clear negative result: the programmed smoke
stem's temporal hidden signal is small and the fixed ridge readout is close to
chance on the future tasks, even though a simple explicit history statistic
retains the useful cue. Mean memory also fails the opposite-cue ordering task.
The numerical persistence check can pass while task memory remains weak.
Full numerical results are in the adjacent receipt; no result is removed.

This does not characterize the large presets, trained HCSN weights, nonlinear
decoders, all memory tasks or the full Hepta agent. It does identify two concrete
acceptance requirements for a cell adapter: state continuity must be explicit
when a task requires history, and the retained state must be evaluated for
task-relevant information across the actual expected horizon. Carrying the
right-shaped state alone is insufficient. History/source/generation identity
binding remains the responsibility of the existing owning runtime, not this
numerical research script.

Relevant primary research, independently checked in this audit:

- Sun et al., *Learning produces an orthogonalized state machine in the
  hippocampus*, Nature, 2025-02-12:
  https://www.nature.com/articles/s41586-024-08548-w . This motivates testing
  similar observations with different latent histories; it does not validate
  the artificial task or the HCSN mechanism.
- Mesbahi et al., *Position: Lifetime tuning is incompatible with continual
  reinforcement learning*, ICML 2025:
  https://proceedings.mlr.press/v267/mesbahi25a.html . This supports separating
  tuning from future evaluation. It is a position paper with empirical examples.
