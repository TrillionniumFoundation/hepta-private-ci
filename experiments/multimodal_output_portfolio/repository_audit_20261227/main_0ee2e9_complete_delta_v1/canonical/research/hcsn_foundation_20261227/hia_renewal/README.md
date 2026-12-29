# Native Q24 affine renewal core for the actual two-state HCSNStem

## Qualification revision: explicit gates and separate output

The current qualifier uses explicit `require` checks instead of Python `assert`, and rejects qualification when `sys.flags.optimize != 0`. Every success report records `python_optimize`, source identity and the input/output directories. Core, ELF, coefficient rounding, all numerical tolerances and frozen numerical cases are unchanged.

`--directory` supplies read-only input artifacts. The required `--output` names a new directory; atomic directory creation rejects every existing path before a native object or output file is created. Output files use exclusive creation. Successful runs retain `QUALIFICATION.json`, `TRAJECTORIES.json`, `stdout.log` and `stderr.log`; Python failures after directory admission additionally retain `FAILURE.json`. Rejections before directory creation are retained in the caller's process log; both intentional regression rejections are recorded in `GATE_REGRESSION.json` with complete stdout/stderr. External native/library writes to the OS stderr descriptor remain in the durable process receipt.

Historical source and successful qualification/process receipts remain byte-for-byte under the `PRE_EXPLICIT_GATES_*` names. The earlier Float32-domain failure and floor-only correction are also retained. The historical Pocket4 folder `/home/alex/hcsn_direct_c7da57679085/hia_renewal` was verified against its original 18-file manifest after the revised runs.

Revised CPU qualification job `1a2b8b4dabc-49c7-83d` passed the same 6144-step and 77-point-per-dtype protocol with `python_optimize=0`. The trajectory SHA-256 remains `26327a1e89b56620bd27d52ee9f509b1caf18902cf7165421238b74c86c5bc5b`. Gate regression job `1a2b8b4e010-49c7-83f` passed exactly two tests: `-O` exits 1 without creating output; an existing output exits 1 with original bytes, names and modification times unchanged.

This optional profile executes the actual event-stem affine state transition in HIA-generated native code:

`b_next = db*b + g*a + rb`; `a_next = da*a + ra`.

Two scalar exports evaluate both results from the old state. Only this affine transition is native. Dense matrix projections, RMS normalization, Call/Put/Hit, exponentials, sigmoid/time preparation, gates, heads and whole-network execution remain outside it. It is distinct from the three-state `(x,v,b)` moving-implicit HIA profile. Neither profile changes global HIA slots.

## Pinned source and numerical domain

Coefficient source: `TrillionniumFoundation/hepta-private-ci`, revision `143a05e75e0c2bc3bb2b7d23196316dff5968eb0`, original `tools/hcsn/rsi_stem_20261227/model.py`; normalized frozen copy SHA-256 `ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26`. Original two-state source: [model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py).

Scale is `Q=2**24`. State and coefficient words are unsigned integers in `[0,Q]`. Preparation floors the five coefficients independently. The native functions round the complete affine numerator to nearest, with a halfway value rounded upward:

```text
b_word_next = (db_word*b_word + g_word*a_word + rb_word*Q + Q/2) >> 24
a_word_next = (da_word*a_word + ra_word*Q + Q/2) >> 24
```

Native checked arithmetic enforces all component ranges, `db+g+rb<=Q`, `da+ra<=Q`, `db+g<=floor(122*Q/125)`, and `da<=floor(122*Q/125)`. These checks precede the products. The largest valid numerator including rounding is `Q**2+Q/2`, below the unsigned 64-bit range. The next state therefore remains exactly in `[0,Q]^2`, without output clipping. Invalid native inputs trap; the Python adapter rejects the same invalid domains before entering an aborting native call.

## Why the contraction bound covers the pinned physical coefficients

The pinned model has `lambda=0.5+Hit` and **`g=0.75*0.25*Hit*integral`**, not an unrestricted coupling. Duration is at least `0.05`. The integral is

`I = integral_0^dt exp(-0.75*(dt-s))*exp(-lambda*s) ds`.

Since `0<=Hit<=1`, `I<=(1-db)/0.75`, so `g<=0.25*(1-db)` and

```text
db+g <= 0.25+0.75*exp(-0.0375) <= 323/332 < 122/125
da <= exp(-0.025) <= 40/41 < 122/125
```

The rational bounds use `exp(-x)<=1/(1+x)`. This source-specific argument gives an ordinary maximum-norm contraction; no weighted-coordinate conversion is being hidden. For example, at `lambda=0.5`, Hit is zero and g is zero.

Let epsilon=`1/Q`. For real physical coefficients, flooring changes the boundary affine result by at most `3*epsilon`, and final rounding adds at most `epsilon/2`; the ready counterpart is at most `2.5*epsilon`. With `rho=122/125`, complete sequence error satisfies `E_next<=rho*E+3.5*epsilon`. Nearest-quantized initial states satisfy `E0<=epsilon/2`, yielding the uniform bound **`8.692344029744458e-6`** for the same real physical coefficient sequence. This does not include arbitrary errors from external coefficient preparation or Float32 matrix arithmetic.

## Explicit Float32 preparation admission

The default adapter requires the exact real-domain inequalities. Actual pinned Torch Float32 preparation has one overbox row in the frozen 77-point probe: at drive=-10 and time_pre=3, `da+ra=1+2.9802322387695312e-8`. The initial remote qualification rejected it, and the failed process and source are preserved.

The corrected adapter requires the caller to explicitly select `preparation="float32"` to admit a raw-domain budget of `2**-23`. Coefficients are still only floored; no clamp or projection is performed. The resulting words must pass every exact native guard. In the observed row the floored ready coefficient sum is exactly Q. The comparison report records the raw overshoot and selected budget. Other out-of-domain cases are rejected; no Python numerical fallback runs.

## Actual execution evidence

HIA Core input SHA-256: `07daac375ee9eb88502d45febe2612028bf8eced53cd5cf9b64edc494f7213e9`.

Canonical admitted Core SHA-256: `03bdddf15090268f1a4893aa629d7e149e641a448857cc8eecdde9c9785d8410`.

Native shared ELF: 13800 bytes, SHA-256 `2f2ee4cbc8bb4f4cd9b1c4589057ca07f61b5c16e79a02ab7efc84ddd642e028`. It uses HIA direct code generation and a linker, with no LLVM code generation or external assembler. The backend profile is `hia-backend-v1`, SHA-256 `18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76`.

The service workload contains 256 returned scalar cases representing four linked 32-step state trajectories, plus 12 invalid-input trap cases. Local/remote replay feeds each actual native result into the next step. The retained service evaluation completed its entire workload with baseline and candidate intentionally equal. Outcome `unchanged` is not a performance improvement.

Core admission and same-implementation encoding checks passed. No independent Core-to-machine semantic refinement proof is claimed. Finite replay and unchanged encoding are not whole-language soundness theorems.

The final Pocket4 CPU qualification uses Python 3.14.4 and Torch `2.13.0+rocm7.14.0`; GPU visibility is empty for this process. It performed 12852 native scalar calls:

| Check | Observed result |
|---|---:|
| Complete held-out deterministic trajectories | 12 × 512 = 6144 state steps |
| Native versus arbitrary-precision integer reference | exactly equal at every step |
| Boundary maximum error versus independent Float64 recurrence | 1.3383468335792514e-6 |
| Ready maximum error versus independent Float64 recurrence | 1.274517831273414e-6 |
| Independent RK4 versus affine recurrence | 2.6225910332300373e-11 |
| Maximum observed state-matrix row sum | 0.9753084069687921 |
| Frozen service trajectory replay | all 128 state steps identical |
| Invalid inputs rejected before FFI | 12 |
| Float64 coefficient agreement with pinned Torch, 77 points | 1.1102230246251565e-16 |
| Float32 coefficient agreement with pinned Torch, 77 points | 6.267209673449514e-8 |
| Native versus pinned Torch Float64 sequential scan | 3.8596588486372596e-7 |
| Native versus pinned Torch Float32 sequential scan | 2.980232238769531e-7 |

The complete long trajectories are saved in `TRAJECTORIES.json`, 725001 bytes, SHA-256 `26327a1e89b56620bd27d52ee9f509b1caf18902cf7165421238b74c86c5bc5b`. This trace was identical across the local and Pocket4 replays. CPU Torch RNG state remained unchanged. The nonfatal installed ROCm import warning about libnuma is retained in process logs.

## Reproduction and preserved failure

The runtime is `tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py`; its directory also holds the Core, workload, profile and encoded native artifact. Use `--directory` for those inputs, `--source-root` for the repository containing the exact frozen upstream model, and mandatory `--output` for a new result directory. The current Pocket4 source is `/home/alex/hcsn_direct_c7da57679085/hia_renewal_explicit_gates_v2`; its result directory is `/home/alex/hcsn_direct_c7da57679085/hia_renewal_qualification_explicit_gates_v2`. The original input folder remains `/home/alex/hcsn_direct_c7da57679085/hia_renewal`, and the pinned upstream root remains `/home/alex/hcsn_direct_c7da57679085/source`.

```bash
python tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py --directory tools/hcsn/direct_stem_20261227/hia_renewal --source-root . --output /absolute/new/qualification
python tools/hcsn/direct_stem_20261227/hia_renewal/test_explicit_gates.py --directory tools/hcsn/direct_stem_20261227/hia_renewal --output /absolute/new/gate-regression
```

Initial remote qualification job `1a2b8a08283-49c7-65a` rejected the Float32 preparation overshoot. Its exact initial source, diagnostics and execution identity are preserved. Corrected qualification job `1a2b8a2aca8-49c7-69e` passed. HIA service evaluation job `1a2b89acf5b-49c7-5df` used the same immutable native artifact throughout; the correction only made external Float32 admission explicit and did not change Core or native bytes.

This closes the bounded native two-state transition subtask. Full native matrix/normalization/channel/gate/head execution and semantic foundation-model qualification remain separate requirements.
