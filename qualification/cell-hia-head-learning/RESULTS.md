# Result: native head parameters learn on the frozen goal task

The first formal phase-151 run passed every predeclared gate. Five parameters
were updated by actual native HIA score, plasticity and bounded-add operations,
with each native output supplying the next hosted prediction. The resulting
candidate scored **4,096/4,096** on the independent fixed synthetic goal panel.
Its parent scored **2,040/4,096**. Both matched float learners also scored 100%.
This closes the finite native-parameter-learning gap for this head and domain;
it does not establish an architectural advantage or general self-improvement.

## Source, model freeze and actual execution

The five source/protocol files were frozen at
`3eb47fcb3a2a331f6229492875f63a5de43f3eb0` and independently fetched from GitHub
with exact byte comparison before execution. Concurrent repository work had
advanced the observed execution HEAD to
`3467bd04764b03b64e6d7519b4f444cd2850c0ce`; all five source files remained
byte-identical to the frozen revision. The runner also verified committed
inputs and their hashes at execution. These two commit identities are recorded
separately, rather than claiming the repository stayed on its earlier HEAD.

The original 256 training rows were hash-verified and independently regenerated
from the pinned phase-1 task source. Original parent and dataset files were
unchanged. Training and confirmation ran in separate processes. Before any
phase-151 generation, `FREEZE.json` and `MODEL_FREEZE_VERIFIED.json` fixed the
candidate bytes. Confirmation reloaded the exported native head and preserved
all frozen training artifacts.

| Identity | SHA-256 |
| --- | --- |
| Protocol | `b974fa13e60029e147d03c8a51dee45ae2ae51aff8dbc6426eae926b6d540807` |
| Candidate freeze | `4210b9a86f62cbc6bce5cce79c7ed1c98fadd8da89a67040cde0771df72cdb1a` |
| Exported native head | `ac06c9a5e12ac4ce6f65d63cbc2f6fcbc452efa89979e14145bac5b1c073c264` |
| New learner update rule | `db601ab46dd5e0d6edbe1ad65054620f8c6148f408c2910385456b26a3d58000` |

All five integer logit-difference parameters changed from zero, ending at
`[12631769, 16455633, -34226729, 7916317, -970537] / 2^24`.
The fifth entry is the bias. The restored two-logit artifact produced exactly
the same measured logits as these coordinates on the confirmation panel.

## Native work and numerical checks

| Formal work | Native score calls | Native plasticity calls | Native parameter-add calls |
| --- | ---: | ---: | ---: |
| 344 composed arithmetic cases | 344 | 344 | 1,720 |
| 2,048 training updates, eight passes over 256 rows | 2,048 | 2,048 | 10,240 |
| Total | **2,392** | **2,392** | **11,960** |

The total is **16,744 actual native calls**. Nine additional invalid requests
were refused by the composed wrapper before any native call; they are not
counted as native refusal executions. Six arithmetic cases exercised parameter
box projection. Every score, delta and updated parameter in the finite corpus
and full training trace equaled the independent exact `Fraction` reference.
The maximum integer discrepancy was zero. No delta clipping or global radial
rescaling activated, as required by the admitted-domain argument. Actual
training stayed inside the parameter box without activating its boundary.

The old scalar homeostasis function was reused as the exact bounded adder with
rate one. Its activity/target arguments carry the positive/negative native
delta. This is an explicit arithmetic reuse, not evidence that a biological
homeostatic mechanism caused the learning result. The three shared objects are
previously qualified artifacts: this run does not claim a fresh compilation.

| Numerical comparison over the training trajectory | Observed maximum |
| --- | ---: |
| Native versus float, quantized inputs, parameter L2 | `1.741220796878485e-6` |
| Native versus float, original inputs, parameter L2 | `1.7413080854685991e-6` |
| Binary64 versus 80-digit represented-input reference, parameter L2 | `2.465964183571381e-15` |
| Host sigmoid versus 80-digit value at native states | `1.5750844912536687e-16` |
| Quantized probability versus that 80-digit value | `2.9793493647068148e-8` |

The conservative final L2 bounds derived in the README are
`1.5398903327804833e-4` for represented inputs and
`2.2466681486877689e-4` for original inputs. The observed errors are below these
bounds. The argument is conditional on the declared host sigmoid approximation
bound, checked here against high-precision numerical calculations. It is not a
formal libm proof or an objective-convergence theorem. Both float controls use
the same new cyclic, bounded learner; neither is mislabeled as the original
population's batch-SGD update rule.

The training process reported 2.5049 seconds wall time and 2.2090 seconds CPU
time after its initial imports/source check. The outer process record reported
3.3729 seconds including process startup. These are execution observations,
not a performance benchmark or a comparison against another backend.

## Independent phase-151 confirmation

| Arm | Accuracy | Mean binary log loss |
| --- | ---: | ---: |
| Unchanged zero parent | 49.8046875% | `0.6931471805599453` |
| Native Q24 candidate | **100%** | `0.009118552867742838` |
| Matched float, original inputs | 100% | `0.009118553916646519` |
| Matched float, quantized inputs | 100% | `0.009118553942245334` |

The two predeclared one-sided Hoeffding statements used the Bonferroni allocation
of `alpha=.05`: native accuracy lower bound **0.9787796638165528**, and paired
accuracy improvement over the parent lower bound **0.45951245263310564**. The
empirical paired improvement was 0.501953125. Both confidence gates and the
fixed empirical accuracy threshold passed. There was no seed, phase, learning
rate or pass-count substitution.

Native and both float controls made exactly the same 4,096 decisions. The maximum
probability difference was `4.341888330122723e-8` against original-input float,
and `4.107337914227571e-8` against represented-input float. The roughly `1e-9`
log-loss difference is a rounding-scale observation, not evidence of superiority.
Confirmation inference used the host sigmoid and restored parameters and made
**zero native calls**. The native claim concerns the parameter-learning path.

The confidence statements concern the declared synthetic generator conditional
on its fixed world and random-stream assumptions. They are not a claim about
new worlds, recurrent learning, hidden-feature adaptation or external tasks.

## Additional exact invariant, outside the selection gates

For an interior probability and a binary label, round-to-nearest cannot reverse
the sign of `(y-p)*x_i`. Nonnegative learning-rate multiplication also preserves
that sign or yields zero. Because the old parameter lies inside the box, its
bounded addition cannot reverse the proposed direction. Therefore every
coordinate satisfies
`(2*y-1)*(theta_next_i-theta_i)*x_i >= 0`.
Their sum shows that the currently updated example's represented signed logit
does not decrease. Its own real-arithmetic binary log-likelihood consequently
does not decrease. Rounding or box boundaries can still stall an update.

The retained post-confirmation diagnostic evaluates this statement with exact
integer dot products over actual native outputs. All 2,048 current-example
signed logits strictly increased; their increments ranged from
`0.00019791539158831029` to `0.052458352203679226`. This is a supplementary
training-trace invariant, not a new confirmation gate. Other examples can be
harmed by an update, so it does not imply monotone average loss or convergence.

## Preserved failures and artifact completeness

Development attempt 001 trained successfully, then exposed a host export-check
shape error: its augmented five-column inputs were multiplied by the four-row
feature weight matrix. The fix uses the four cue columns plus the explicit
bias. The failed report and exact source snapshot remain in the archive.

Development attempt 002 completed its 512-row phase-150 panel with all native
and float decisions correct. Its formal accuracy-confidence gate correctly
failed: with 512 rows the prescribed lower bound is below 0.95 even at perfect
accuracy. This failure was retained and its gate was not relaxed. The formal
4,096-row panel was fixed before that development evaluation.

The evidence archive contains **75 raw files**, **3,066,351 uncompressed bytes**,
including both development attempts, formal process logs, source snapshots,
original inputs, all numerical/training records, exported candidates, native
machine inputs and independent confirmation arrays. No file was excluded.
Every archived member was read back and compared with its original bytes.
The archive is 2,757,242 bytes, SHA-256
`e0af1ac22eedf672c58605ce52a8a843663a5b0f0c72a513f4f8446aa52df30a`.

No original CellOwner, population policy or accepted model was changed by this
experiment. Native candidate production is now qualified for this narrow
learner. Adoption under a new immutable rule version, explicit state migration
and subsequent owner consumption remain a separate integration step.
