# Small residual Circuit: executed result and limitations

The development-selected graph adds one sender, the local head trained on German
demonstrations, and rejects a second edge. On the fixed public test panel it adds
10 correct decisions to the pooled base. This is a small example of selecting a
useful nonlinear message edge under a declared cost penalty. It does not establish
the spontaneous emergence of a neural tissue or a foundation model.

## Selection and final outcomes

The protocol was written in `CIRCUIT_PROTOCOL.md` before execution. The base and
local heads, 114 admitted demonstrations, 472 development instances and 2,318 test
instances are unchanged from the primary experiment. Nine closed-form receiver
fits cover the growth candidates and the two required baselines. No sweep over
message definitions, penalties, seeds or teacher models was performed.

The base gets 133/472 development decisions correct. The selected single edge gets
136/472 and improves `accuracy - 0.0025 * mean_messages` by 0.00477225, exceeding
the predeclared acceptance threshold 1/472. Adding the best second edge reduces
development utility by 0.00360699, so growth stops. All receiver fallback-margin
selections choose zero; the observed fallback is therefore caused by absent
sender messages, not a demonstrated calibrated receiver confidence threshold.

| Final configuration | Test correct / 2,318 | Accuracy | Mean messages/query | Score MSE |
| --- | ---: | ---: | ---: | ---: |
| Frozen pooled base | 530 | 22.8645% | 0 | 0.01839247 |
| Selected growth graph: sender 1 | 540 | 23.2959% | 0.6415 | 0.01839655 |
| Dense potential graph, top two may transmit | 543 | 23.4254% | 1.7821 | 0.01839051 |
| Fixed random graph: senders 1 and 3 | 540 | 23.2959% | 1.2420 | 0.01839017 |
| Growth graph with shuffled messages | 531 | 22.9077% | 0.6415 | 0.01839912 |
| Dense graph with shuffled messages | 534 | 23.0371% | 1.7821 | 0.01841823 |

The growth graph's accuracy gain is only 0.4314 percentage points. Its accuracy
does not exceed the random graph, and its test MSE becomes slightly worse than
the base. The dense graph has the largest raw test correct count. The selected
graph has the highest test utility under the fixed, artificial message penalty;
that penalty is not a measured network cost or an economic reward function.
Translations share source requests, so the 2,318 rows are not 2,318 independent
tasks. No statistical significance or durable online improvement is claimed.

All methods are allowed at most two messages on a query and allocate 240 receiver
columns. The dense graph can use four distinct blocks across queries, whereas
the static graphs can use at most two. This matches the communication ceiling,
not their effective function classes. Every method computes all four local heads
before routing; reduced logical messages do not establish reduced forward FLOPs.

The nonlinear top-action and margin gates are essential to the interpretation.
If all messages and the receiver were linear maps of the same shared feature
vector, composing them would simply yield another linear readout. Even the gated
construction remains a function of that fixed representation; it cannot recover
information the encoder discarded. The 240-column residual receiver is a NumPy
research prototype, outside the current native 64-feature statistics contract.

## Reproduce and inspect

```bash
python3 -B research/decentralized_cell_learning/circuit_growth.py
```

`results/circuit_calibration.json` contains all development candidates, thresholds,
rejections, objective values and measured fit costs. The chosen graph and receiver
hashes are saved before final test scoring. `results/circuit_growth.json` includes
the final metrics, language breakdowns, runtime and provenance. The compressed
`results/circuit_models.npz` contains the frozen heads, fitted receivers and final
test predictions. The nine receiver fits took 36.64 ms in this execution; all
preparation, calibration and final evaluation costs are recorded separately.

The first attempt reached final artifact serialization and failed because a
prediction key named `base` collided with the base-weight argument. The repair
only prefixes prediction artifact keys. The failed attempt and its pre-test
calibration file are preserved. The rerun's chosen graphs, thresholds and receiver
hashes exactly match the first attempt; no first-attempt test results were
inspected or used for selection. Consequently this is one unchanged protocol with
a serialization repair, not a claim that test computations ran physically once.
See `results/circuit_execution_failure.json` for the retained failure record.
