# Exact Q48 carried state, version 1

This experimental adapter preserves the **actual u64 mode words** through
memory calls and checkpoint encoding. Its `state[2]` is an immutable
`ExactQ48State`, so this is an explicit return-type extension to the experiment
API. The other state tensors and all other model components remain Torch F64.
Only the scalar Q48 recurrence executes in the existing HIA image.

## Why the F64 state interface was insufficient

The earlier F64 consumer passed its finite qualification cases, but a small
state-export error can change whether a later step is in the accepted domain.
The independently executed counterexample is retained in
`exact_results/f64_counterexample_v1/RESULT.json`, with its standalone source
`reproduce_f64_boundary.py`. The frozen F64 consumer was not edited to obtain it.

Set `S=2^48`, `U=2^60=4096*S`, `rate=0.75/4097`, `dt=4097/S`. The actual host
coefficient preparation yields `A=S-1`, `G=4097`. Start at `Q0=U` and use
`Z1=281337571303426`, then `Z2=S`. Since `4097*Z1=4095*S+2`, the first
native numerator is `(U-1)*S+2`, so the exact next word is `Q1=U-1`.
The subsequent numerator is `U*S+1`, giving `Q2=U`. Both native calls are legal.

F64 export rounds `Q1/S` to 4096. Requantization therefore produces `U`, whose
next numerator is `(U+1)*S`. The unchanged output guard correctly rejects that
step. The standalone reproduction actually called the image twice directly
and three times through the original F64 adapter: the two-step call succeeded,
while the exported-prefix continuation was refused before an invalid native call.

The discrepancy is just **one word**, yet acceptance changes. A wider floating
tolerance cannot repair this state contract. The new path carries `U-1`
exactly and leaves the original native and host output guards intact.

## Exact state and profile identity

`Q48Profile` and `ExactQ48State` are frozen dataclasses with immutable tuples;
their scalar elements are checked for type and domain. Mode words are ordered
in `[batch,width,mode]` order and stored as integers in `[0,2^60]`.
The profile includes all of the following:

| Profile field | Binding |
| --- | --- |
| Numerical version | Q48 fractional scale, u64 carrier and inclusive state upper bound 2^60 |
| Ordered mode IDs | Explicit unique u64 identities in the serialized order |
| Ordered rates and weights | Their exact F64 byte encodings |
| Uniform duration | Its exact F64 byte encoding |
| Decay/gain words | Complete quantized A/G for every mode |
| Executable and source | SHA-256 identities of the specific image and HIA source |

Coefficient words are checked against the declared rate/duration calculation.
The decoder and consumer compare canonical profile **bytes**, including mode
order and floating encodings. Merely obtaining similar floating values does not
satisfy the binding. If a different environment's libm produces a different
quantized coefficient, restoration safely rejects that profile; cross-environment
recovery is not unconditional.

This profile binds the **memory numerical calculation**. It does not bind the
complete embedding/head/renewal parameters, an external clock, owner lineage,
admission or authorization. Full-model restore additionally requires a strict
model `state_dict`, original model source identity, width, duration and the first
two F64 carried-state tensors. The experiments store and check those separately.

## Binary codec

All integers and doubles use explicit little-endian encoding.

| State section | Representation |
| --- | --- |
| Magic/version/flags | 8 bytes, u16 version 1, u16 flags 0 |
| Shape | u32 batch, width, mode count |
| Payload sizes | u32 profile length, u64 word count |
| Numerical profile | Versioned header followed by ordered 40-byte mode records |
| State words | Exactly `batch*width*modes` complete u64 words |
| Integrity trailer | SHA-256 of every preceding byte |

The numerical profile header records magic, mode count, fractional/state bits,
F64 duration and the two 32-byte identities. Each mode record contains its u64
identity, F64 rate/weight, and u64 decay/gain words.

Decode validates version/flags, positive dimensions, mode and word caps,
shape/count agreement, profile length and exact total byte length before
allocating a word container. It then validates the integrity trailer, numerical
profile, expected profile and expected shape. Every decoded word must satisfy
the kernel's range. There is no pickle, implicit reshaping or trailing-byte
acceptance in this codec. Current bounds are 4,096 modes and 1,000,000 words.
Factory and model-buffer entry points check the caps before coefficient loops,
`tolist()` conversion or allocation of default zero words.

The digest detects corruption. It is not a message authentication code, an
owner credential, a secure transport or a durable transaction protocol.

## Explicit model API

```python
import torch
from tools.hcsn.streaming_theta_20261230.native.exact_inference_adapter import ExactNativeMemoryInferenceHX
from tools.hcsn.streaming_theta_20261230.native.exact_state import ExactQ48State

model = ExactNativeMemoryInferenceHX("/absolute/path/to/theta_mode.so", width=8)
model.load_state_dict(saved_model_state, strict=True)
model.dt = saved_dt
q = ExactQ48State.decode(saved_q_bytes,
    expected_profile=model.memory_profile(), expected_shape=(batch, model.width, len(model.rates)))
with torch.no_grad():
    result = model(tokens, (saved_z, saved_ready, q))
next_z, next_ready, next_q = result["state"]
next_q_bytes = next_q.encode()
```

The original `features_from_preact()` already passes q0 into `memory()` and
returns `final_q` directly. That interface allows the typed state to pass through
without copying the original model. For `state=None`, the original all-zero
F64 initializer is accepted as an exact zero state. Any **nonzero F64 q tensor**
is explicitly refused: lost native low bits cannot be reconstructed by labeling
a rounded tensor exact. Callers constructing a nonzero initial state must supply
its actual integer words and intended profile.

The adapter requires an explicit `no_grad` or `inference_mode` context. It never
reintroduces gradients or silently chooses another backend. Readout converts a
temporary view to F64, which may round, but the next step and returned typed
state use the preserved integer words. Inherited F64 export diagnostics are not
used as exact-state evidence and their unused zero values do not imply that
the F64 readout has no rounding.

## What exact restoration establishes

For the same ordered quantized coefficients and drives, the native update is a
deterministic map on integers. Exact codec restoration supplies the identical
input word at the continuation boundary. Induction then gives identical later
words and the same output-domain acceptance decisions for that continuation.
F64 readout does not enter this induction.

The complete Torch model can produce slightly different floating reductions
when its opposed-flow calculation is partitioned differently. Consequently,
the qualification separately checks exact fresh-process restoration against a
control using the **same partition**, and checks full versus partitioned model
outputs with their predeclared F64 tolerance. It does not claim universal
bitwise equality across arbitrary full-model partitionings.

Exact restoration also does not make every input sequence legal. For the
counterexample's profile, starting from `U` and immediately using `Z=S` still
requires `U+1` and must be refused. The original output guard remains necessary.

## Evidence and current audit status

The first execution of the frozen protocol passed **35/35** checks and made
**21,205 actual valid native calls**: 18,762 in the parent and 2,443 in two new
OS processes. No tolerance applies to word or codec-byte comparisons.

| New check group | Cases | Observed result |
| --- | ---: | --- |
| Exact edge-word codec roundtrip and immutability | 1 | Passed |
| Malformed codec/profile/shape/integrity refusals | 18 | Passed |
| Allocation and mode-count caps | 2 | Passed |
| Consumer type/profile/domain refusals before native execution | 9 | Passed |
| Exact boundary trajectory and new-process continuation | 1 | Passed |
| Full original-model comparisons with default/nonzero/high states | 3 | Passed |
| Full-model checkpoint with same-partition process control | 1 | Passed |

The boundary process restored `1152921504606846975` (`U-1`) and actually called
the native image to produce `1152921504606846976` (`U`). Its complete final
codec bytes equaled the uninterrupted exact trajectory's bytes. The unchanged
guard separately refused a state/drive pair whose actual next word is `U+1`.

For the full-model checkpoint, the new-process result had exactly the same
final codec bytes as the parent control with the same 8+11 partition. All
corresponding F64 output tensors also agreed exactly in this run. Compared
with the 19-step monolithic native-memory model, the maximum F64 difference
was `1.7763568394002505e-15`; this particular case also had zero final-word
difference. The narrower same-partition exact guarantee remains the contract.

Across **63 F64-view tensor comparisons**, the maximum absolute difference
was `6.366462912410498e-11`; the largest error/acceptance-budget ratio was
`0.0014814645620076722`. F64-view thresholds were fixed before execution at
`atol=2e-9, rtol=2e-11`. The tested whole-model cases used 111 modes, widths
1–3, batches 1–2, and default/nonzero/high states. These comparisons concern
numerical integration, not learned quality.

The parent and both children checked source/image identities before and after
execution. Children also checked the binary-state digest, complete codec
roundtrip bytes, strict model-state restoration and numerical-profile identity;
the parent verified the child source, input/output codec and whole-model fixture
digests. Both children exited with code 0. Executed source/protocol bytes stayed
unchanged. Independent source review identified preallocation cap improvements,
which were implemented before this protocol's first execution.

Python 3.12.16 and Torch 2.10.0+cpu ran with one Torch thread. Harness elapsed
time was `19.510801526999785` seconds, including controls and two subprocesses;
this is not a speed benchmark. No optimizer update or training run occurred.
The old 49-check, 15-check, 21-check and scalar native qualification suites were
not rerun. The independent F64 boundary reproduction is a separate five-call
experiment retained with its original source and result.

`EXACT_EXECUTION.json` and `exact_results/local_v1/RESULT.json` contain the
execution receipt and detailed results. The protocol is `EXACT_PROTOCOL.json`;
executed source and protocol snapshots are retained in the result directory.

| Current obligation | Status after this stage |
| --- | --- |
| Demonstrate the F64 acceptance-boundary failure | Reproduced in the unchanged F64 consumer and actual native image |
| Preserve actual mode words through new memory calls and binary restore | Closed for the explicit exact-state experimental path and tested profiles |
| Reject incompatible/malformed numerical state before native execution | New bounded codec/consumer checks passed |
| Original F64 consumer's boundary behavior | Remains an explicit limitation of that historical approximate interface |
| Atomic whole-model checkpoint, owner/clock/lineage binding | Still outside this codec and experiment |

Reproduce this new qualification without invoking older suites:

```sh
python -m tools.hcsn.streaming_theta_20261230.native.qualify_exact_state \
  --image /absolute/path/to/theta_mode.so \
  --output /absolute/new/exact-state-result-directory
```

This work targets exact restoration of one bounded memory primitive in an
experimental consumer. Durable Cell ownership, atomic whole-model checkpoints,
clock/lineage binding, native whole-bank control/readout, lowering refinement,
learned-quality experiments and RSI efficacy remain separate obligations.
