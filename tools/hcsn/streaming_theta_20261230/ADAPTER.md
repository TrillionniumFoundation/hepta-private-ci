# Explicit streaming IntegratedHX experiment adapter

`StreamingIntegratedHX` is an opt-in subclass of the frozen
`integrated_operator_20261229_r2/model.py` model. It overrides only `memory()`.
Initialization, the byte embedding, fixed HX function, opposed renewal,
normalization, head, `features_from_preact()` and `forward()` are inherited.
The original model and its runners are unchanged. This closes a full-model
integration qualification gap left by the independent-memory qualification;
it does not adopt the candidate into a durable Cell owner.

## Actual entry point and state contract

From a new experiment run at the repository root:

```python
from tools.hcsn.streaming_theta_20261230.adapter import StreamingIntegratedHX

model = StreamingIntegratedHX(width=8)
model.load_state_dict(saved_state_dict, strict=True)
model.dt = 0.125  # Match the experiment metadata: dt is not in state_dict.
result = model(tokens, state=carried_state)
next_state = result["state"]
logits = result["logits"]
```

Here `tokens` is the same `[batch,time]` integer input accepted by the original
embedding; sequence length must be nonzero. `carried_state` is `None` or the
three-tensor tuple below. All floating computation uses F64.

| Item | Shape | Meaning |
| --- | --- | --- |
| `z` | `[B,W]` | Post-renewal state at the previous interval endpoint |
| `ready` | `[B,W]` | Readiness at that same endpoint |
| `q` | `[B,W,M]` | **Unweighted**, ordered theta-mode states at that endpoint |
| `rates`, `weights` | `[M]` | Fixed buffers in the original bank; M = 111 here |
| `logits` | `[B,T,256]` | Unchanged head applied to normalized features |

Default state remains `z=ready=0.5`, `q=0`. Continuation passes the entire returned
tuple. No mode weighting, normalization, reset or detachment is applied to `q`.
Training across chunks keeps its autograd graph unless the experiment deliberately
truncates it. The returned dictionary also retains `hidden`, `raw_features`,
`distance`, `channels` and `preact`.

The model has exactly two training parameters: `embedding.weight` and
`head.weight`. Its buffers are `rates`, `weights`, `feature_mean` and
`feature_scale`. A strict `state_dict` can be loaded in both directions, but
width, scalar `dt` and the source-bound fixed HX definition remain experiment
metadata. Inherited parameter freezing and cached-feature readout paths retain
their original meanings. A new runner must import this class explicitly; no
global class substitution or runner monkeypatch is performed.

## Frozen additional qualification

`ADAPTER_PROTOCOL.json` was written before the first full-model execution.
The new harness calls the actual unchanged original model as its reference.
It does not rerun the preceding 49 independent-memory checks or copy the model's
mathematical implementation into the test.

| Additional check group | Cases | Result |
| --- | ---: | --- |
| Entire returned dictionary, all trainable gradients, default/nonzero state | 10 | Passed |
| Explicit preactivation and preactivation/initial-state gradients | 1 | Passed |
| Full-model 1/6/10-step chunks versus a single 17-step reference, including gradients | 1 | Passed |
| Serialized strict checkpoint in both directions, poisoned destination restored, eval continuation | 1 | Passed |
| Original all-parameter and cached-head CE/Adam/clip update paths | 2 | Passed |

The forward cases use `(B,T,W,dt)` equal to `(1,1,1,0.125)`, `(2,7,3,0.125)`,
`(2,32,8,0.125)`, `(1,11,3,0.03125)` and `(1,11,3,0.5)`, each with default
and supplied nonzero state. Nontrivial feature means/scales exercise normalization
and checkpoint buffers. Random cotangents on every returned tensor test the
combined backward graph, including all three final-state tensors. Every actual
trainable parameter and all supplied initial-state gradients are compared.

The first and only execution passed **15/15** checks: **159 tensor value
comparisons and 50 gradient tensor comparisons**. Maximum absolute errors were
`2.886579864025407e-15` for values and `1.0658141036401503e-14` for gradients.
Maximum error/acceptance-budget ratios were `4.905213879943389e-05` and
`1.0269663136108213e-05`. Value tolerance was `atol=2e-11, rtol=2e-11`;
gradient tolerance was `atol=2e-10, rtol=3e-9`.

The optimizer cases use the original CE, Adam learning rates `0.003`/`0.03`,
and gradient norm clipping at `5`. Each reference/candidate arm performs one
real update: four updates total. Both trainable tensors change in the all-parameter
arm; embedding is exactly unchanged in the cached-head arm. Loss, gradients
before/after clipping, optimizer state, model state and the subsequent full
forward agree within their budgets. These are synthetic functional checks, with
no model-quality estimate or natural-data training claim.

Execution used Python 3.12.16, Torch 2.10.0+cpu, F64 and one Torch CPU thread.
Harness time was `5.969179563000125` seconds, including references, construction,
backward passes, serialization and optimizer updates. It is not an inference-speed
measurement. Sources and frozen upstream remained unchanged. See
`ADAPTER_EXECUTION.json`, `results/adapter_v1/RESULT.json`, and the executed source
and protocol snapshots in `results/adapter_v1/sources/`.

To reproduce in a fresh create-only directory:

```sh
python -m tools.hcsn.streaming_theta_20261230.qualify_adapter \
  --output /tmp/hepta-streaming-adapter-new-run
```

## Boundaries and remaining integration

Inherited `opposed_flow()` uses Python `math.exp`/`math.expm1` for part of its
scalar-time calculation. The full model is qualified for uniform positive scalar
`dt`; the independent memory function's nonuniform-time and time-gradient checks
do not extend to this complete model. Actual bank rates/weights remain fixed
buffers. This qualification covers gradients of actual trained parameters through
that bank, not trainable raw-rate gradients at extreme rates.

Only the memory branch loses its dense T-by-T lag/response tensors. Fixed HX,
the opposed prefix calculation and returned feature/output tensors still operate
on the requested sequence or chunk. Autograd retains intermediate states across
time. Neither constant-memory full-model training nor a speed crossover has been
established.

The scalar HIA contract in `DERIVATION.md` covers one mode update and readout.
The complete model also requires byte embedding, fixed HX special functions,
opposed renewal, normalization and the head; a scalar native memory result does
not establish complete-model native execution. Durable Cell integration still
needs profile binding, ordered mode-state persistence, versioned checkpoint
metadata, runtime admission/ownership and real-process continuation evidence.
The 49-check memory report and this 15-check integration report are separate
stages, not natural-data experiments or evidence of RSI.
