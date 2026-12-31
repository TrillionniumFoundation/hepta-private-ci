# Explicit HIA memory consumer in IntegratedHX inference

`NativeMemoryInferenceHX` is a new experimental consumer of the already
validated `theta_mode.so`. It inherits the original source-pinned IntegratedHX
and overrides only `memory()`. The scalar Q48 mode update executes through
`ctypes` in the actual HIA-generated machine code. All other model components
remain the original Torch implementation. The earlier native generator,
validator, HIA source, README and result were unchanged during this stage.

## Opt-in use

```python
import torch
from tools.hcsn.streaming_theta_20261230.native.inference_adapter import NativeMemoryInferenceHX

model = NativeMemoryInferenceHX("/absolute/path/to/theta_mode.so", width=8)
model.load_state_dict(saved_state_dict, strict=True)
model.dt = 0.125
model.eval()
with torch.no_grad():
    result = model(tokens, state=carried_state)
next_state = result["state"]
```

The image must match the validated SHA-256
`a2d1a32490b4286f2cad05c277a6df31de977c4e1de32a6194dda2472ee406a1`
and the host must be Linux x86-64. The original learned parameters, buffers,
normalization, return dictionary, mode order and three-tensor F64 state API are
retained. Model `state_dict` loads strictly; the explicit image, width and
uniform scalar `dt` belong in experiment metadata. Serialize `state_dict` and
the carried tensors, not the Python object containing a live ctypes library.

This adapter requires an explicit `torch.no_grad()` or `torch.inference_mode()`
context. `eval()` alone is insufficient. It rejects a gradient-enabled call and
does not detach tensors automatically, define a surrogate gradient, or select
another backend. The separate Torch streaming adapter remains the qualified
trainable experiment path.

## Host domain checks before the ABI

All floating inputs and bank buffers must be finite F64 CPU tensors. Shapes are
`drive[B,T,W]`, `q[B,W,M]`, `rates[M]` and `weights[M]`; `T`, `B`, `W` and `M`
must be positive and match the model. Rates and the Python scalar duration must
be positive. This profile accepts `q` in `[0,4096]`, drive in `[0,1]`, and
prepared decay/gain coefficients in `[0,1]`. Weights retain their original
finite linear-readout semantics.

The host calculates `exp(-rate*dt)` and `-expm1(-rate*dt)/rate`, then rounds
coefficients, drive and initial state to Q48. Before **each** native call it
checks integer argument bounds and the exact output-domain inequality

\[
QA+ZG < (2^{60}+1)2^{48}.
\]

This is equivalent to the native contract
`floor((Q*A+Z*G)/2^48) <= 2^60`; arbitrary-precision Python integers avoid
overflow in the check. The host then calls the real kernel and checks the
returned word bound. Invalid input cannot wrap through ctypes' unsigned ABI,
and an out-of-domain next state is rejected before reaching the aborting native
guard. Caller input tensors are not mutated. A rejection after earlier valid
steps discards local work and does not publish a partially updated carried state.

The host also owns batch/time/width/mode loops, quantization, F64 export,
weighted reduction and finite-readout checks. It evaluates a substantial guard
expression for every scalar call. These costs are part of this implementation;
no acceleration or complete-bank native execution claim follows from it.

## First execution of the frozen protocol

`INFERENCE_PROTOCOL.json` fixed value tolerances at `atol=2e-9, rtol=2e-11`
before execution. The first run passed **21/21** checks with **25,197 actual
valid native calls**: 21,867 in the parent process and 3,330 in the new child.
The earlier 192,389-call kernel qualification, 49-check memory qualification
and 15-check Torch model qualification were not rerun.

| Additional group | Cases | Observed result |
| --- | ---: | --- |
| Complete original versus native-memory model output dictionaries | 5 | Passed |
| Monolithic and 7+10-step continuation through a fresh OS process | 1 | Passed |
| Explicit host refusals, including later-step output overflow | 15 | Passed |

The full-model cases use widths 1–3, batches 1–2, lengths 1–16, durations
0.03125/0.125/1.0, default and nonzero states, nontrivial normalization, and
initial mode states around 2048. Every returned tensor is compared, including
logits and all three final-state tensors. Across **72 tensor comparisons**, the
maximum absolute difference was `5.729816621169448e-11`, with maximum
error/acceptance-budget ratio `0.0013333203942759919`.

The checkpoint case serializes strict model state, the three F64 carried
tensors, width, duration and suffix tokens. A new OS process loads the same
hashed image and checkpoint and executes the 10-step suffix. It exits with
code 0. The composed result differs from native monolithic execution by at
most `4.547473508864641e-13`, and from the original full model by at most
`5.729816621169448e-11`. The checkpoint is a temporary synthetic fixture;
its input/output hashes and process evidence are retained in the result.

The 15 refusal checks include gradient-enabled mode, F32, non-CPU tensors,
wrong state shape, nonfinite values, invalid state/drive/rate/duration,
gain above one and next-state overflow. First-step invalid requests make no
native calls. The later-step overflow case makes exactly 111 valid first-step
calls, then rejects before the next offending call. Input state remains unchanged.

Execution used Python 3.12.16, Torch 2.10.0+cpu, one Torch thread and the
previously built image from compiler commit
`62649f3b05e84ef1309837de52958ca6df8fb923`. The harness took
`5.779292797999915` seconds including original-model controls and child-process
startup. This elapsed time is not a performance comparison. No optimizer update
or training run was performed. See `INFERENCE_EXECUTION.json` and
`inference_results/local_v1/RESULT.json`; executed sources and the frozen
protocol are retained alongside the result.

## F64 checkpoint precision and the remaining typed-state obligation

The native kernel carries integer Q48 words internally during a memory call.
The original model API exports F64 tensors. Integer words greater than `2^53`
are not all exactly representable in F64; this can occur for physical states
above 32. Export followed by requantization can therefore change low words.
The high-state case and checkpoint case both recorded a maximum difference of
**64 Q48 words**, or `2.2737367544323206e-13` in physical state units.

The fresh-process experiment demonstrates restoration and numerical consistency
of the declared **F64 model-state API**. It does not establish bitwise recovery
of every native Q48 low bit. A later typed HIA checkpoint must save the actual
u64 words together with ordered modes, coefficient/rate/duration identity,
profile/version identity and the executable identity. That is a separate ABI
and owner-integration change; this adapter preserves the existing F64 contract.

### Additional boundary counterexample

A subsequent independent review found that the rounding can change **domain
acceptance**, not only the numerical difference. The actual unchanged native
image and F64 adapter reproduced this case in
[`exact_results/f64_counterexample_v1/RESULT.json`](exact_results/f64_counterexample_v1/RESULT.json),
using [`reproduce_f64_boundary.py`](reproduce_f64_boundary.py).

Let `S=2^48`, `U=2^60`, `dt=4097/S`, and `rate=0.75/4097`.
The host prepares `A=S-1`, `G=4097`. Starting at `Q0=U`, the two
drive words `ceil(4095*S/4097)` and `S` produce the exact legal trajectory
`Q1=U-1`, `Q2=U`. Exporting the intermediate state as F64 rounds it to
`U/S`; restoring that F64 state predicts `U+1` on the next step and the
unchanged host guard rejects it before a native call. Five valid native
calls were executed across direct and adapter paths; no invalid native call
was made.

The earlier 21 checks remain their original finite evidence. They do not
establish chunk acceptance equivalence over the entire bounded state domain.
An authoritative checkpoint must retain the full integer words and profile
identity; increasing the numerical tolerance does not resolve this issue.

The separate [versioned exact-state consumer](EXACT_STATE.md) now implements
that contract and passed its new 35-check qualification, including this boundary
trajectory through a fresh process. It is an explicit API extension; the
original F64 consumer and its frozen execution evidence remain unchanged.

Native lowering refinement, signed or wider-state profiles, host-loop removal,
native bank ownership/readout, durable Cell ownership and real learned-quality
experiments remain separate obligations. This stage supplies an executed
experimental model consumer for one HIA primitive; it does not establish a
complete HIA model, production Cell adoption or RSI.

To reproduce using the existing validated image and a new result directory:

```sh
python -m tools.hcsn.streaming_theta_20261230.native.qualify_inference_adapter \
  --image /absolute/path/to/theta_mode.so \
  --output /tmp/hepta-native-inference-new-run
```
