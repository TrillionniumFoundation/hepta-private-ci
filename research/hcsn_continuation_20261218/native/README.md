# Executed HIA primitive for a renewal mass transition

The installed HIA service emitted and executed `renewal_mac_q31` on the frozen
16-node killed-diffusion mass transition. All **330 cases** completed with the
expected behavior: **324 returns and six guarded aborts**. The observed scalar
calls reconstruct 16 forward masses and a signed real state VJP. This closes
the narrow blocker “no current native HIA execution of a relevant transport
primitive.” It does not close a native whole-layer or training-speedup claim.

The input freeze precedes native execution. `protocol.json` intentionally keeps
`native_execution_observed: false`: that field describes the pre-execution
freeze, not the later result. The actual outcome is in `native_result.json` and
its immutable HIA receipts in `native_receipts.json`.

## Exact operation and range proof

Let `Q = 2**31`. The exported scalar ABI has three unsigned 64-bit arguments and
one unsigned 64-bit result. It computes

\[
\operatorname{mac}_Q(c,a,b)=c+\left\lfloor ab/Q\right\rfloor
\]

only when `0 <= c <= 2*Q` and `0 <= a,b <= Q`. Other typed inputs take an
explicit trap branch. On the accepted branch,

\[
ab\le Q^2=2^{62}<2^{64},\qquad
c+\lfloor ab/Q\rfloor\le3Q<2^{64}.
\]

Thus the checked multiply, shift by 31, and checked addition do not overflow
for admitted inputs. Each caller-side accumulation must separately establish
that its next input accumulator remains at most `2*Q`; `build_payload.py` checks
that property for every frozen call. The ABI does not promise an unrestricted
dot product or arbitrary signed integer arithmetic.

## Connection to the actual HCSN kernel

The frozen source is `moving_boundary.py` from commit
`665bc25d58735ef0386a850aac973df9d71dc903`, SHA-256
`59581a0dde71039ef11cc944bc8cbd36c9051f6e53c6ceccd2aa351906c4f25f`.
It generates the positive killed kernel and quadrature weights used here:

\[
m_i=K_{\Delta t}(x_0,x_i)w_i,\qquad
P_{ij}=K_{\Delta t}(x_i,x_j)w_j,\qquad
m'_j=\sum_i m_iP_{ij}.
\]

The fixed profile has 16 nodes, cutoff 3, duration 0.75, diffusion 0.6,
relative drift -0.12, and initial margin 0.38. Every factor lies in `[0,1]`.
The transition is not renormalized. The forward panel uses 256 scalar MAC
calls. For a signed cotangent `g`, the fixed-matrix real state VJP is

\[
\bar m_i=\sum_jP_{ij}g_j
=\sum_jP_{ij}g_j^+-\sum_jP_{ij}g_j^-.
\]

The frozen cotangent has four nonzero entries, so its two nonnegative lanes
require 64 MAC calls. Lane subtraction, loop orchestration, kernel preparation,
and floating-point normalization are currently performed by the host. The
remaining cases are four admitted edges and six rejected edges, including
the maximum unsigned 64-bit value.

The HIA evaluator invokes scalar cases independently using frozen accumulator
arguments. `verify_native.py` checks that every actual result is exactly the
next recorded accumulator in its forward or VJP lane. That establishes the
observed finite composition; it is not a native batched loop benchmark.

## Numerical error qualification

For nonnegative real factors represented by the saved binary64 inputs, let
`A_i=floor(Q*a_i)` and `B_i=floor(Q*b_i)`. The sum of per-product floors obeys

\[
0\le\sum_i a_ib_i-Q^{-1}\sum_i\lfloor A_iB_i/Q\rfloor
\le\sum_i\left[(a_i-A_i/Q)b_i+(A_i/Q)(b_i-B_i/Q)\right]+N/Q.
\]

The checker uses exact Python rational arithmetic for the saved binary64
factors. The signed VJP uses the sum of the two nonnegative lane bounds.

| Observed finite composition | Error | Proven bound for this input |
| --- | ---: | ---: |
| Forward mass vector, L1 | 5.75585753219562e-8 | 1.2346743628028508e-7 |
| Real state VJP, Linf | 5.804023328537711e-10 | 2.6078379289315606e-9 |

These errors exclude the upstream floating-point kernel approximation, grid
quadrature, finite cutoff, and modeling error. They compare the integer
composition against the exact rational products of the saved floating-point
factors. The discrete integer map has no claimed literal real derivative.
Parameter VJPs for drift, diffusion, reset margin, or a moving boundary are
outside this primitive's execution scope.

## Native evidence and its limits

The current selected service returned catalog SHA-256
`61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`.
Its scalar target accepts integer and Boolean values; it does not advertise
native `f32`/`f64`, exponential, normal-CDF, or a Torch tensor ABI. Newer source
documentation is not evidence that a different runtime producer is selected.

| Identity or gate | Observed result |
| --- | --- |
| Canonical Core SHA-256 | `dd1d8b26a48bb054aade21f14909a0c6e5c265a9aa4eb267f9f5ea165b6c71e6` |
| Retained object SHA-256 | `50d6ac1d67ff70e6d3e325ae0bffce11048356b45b058a81a9e202c88e02914d` |
| Final shared ELF SHA-256 | `ade35f42a505d3813e7d0dce47955e6935e3ff0b3b6393fd60d7336259534019` |
| Core admission | Proved under the installed admission check |
| Reemission/encoding check | Proved for the exact retained object and final ELF |
| Independent machine refinement | Unsupported: `int.mul.checked` is outside the installed Safe Core operation subset |
| Finite native execution | All 330 cases complete; expected return/abort behavior |
| Runtime adoption | None |
| Net training-speed benefit | Not established |

The independent-refinement request and its unsupported result are retained.
The Safe Core guide accepts addition/subtraction and bitwise/Boolean operations,
but no multiplication operation. Replacing checked multiplication with wrapping
multiplication would not establish that missing proof. The mathematical range
argument above is a source-level result, not a machine-checked ISA theorem.

Baseline and candidate intentionally name the same ELF for qualification. The
outcome is `unchanged`, not an optimization win. Native timing includes scalar
ctypes FFI overhead. Failed transport observations were reconciled under their
original identities, with no replay of the native evaluation. External model
and discovery costs remain explicitly incomplete; no end-to-end timing claim
is inferred from this receipt.

`native_observations.json` is the complete `native_runs` field from the retained
measurement artifact, including all candidate and baseline observations. Its
exact source byte interval and full artifact identity are recorded in
`native_receipts.json`. The larger per-case VM diagnostic artifact and full
cost ledger remain addressable by their original HIA artifact references.

## Recheck the delivered evidence

From this directory:

```sh
python verify_native.py
```

This verifies the frozen file digests, exact compact workload integers, return
and trap observations, accumulator chains, and rational error bounds. It reads
saved evidence and does not rerun cloud or native jobs. `build_payload.py` uses
exclusive file creation to preserve the input freeze; run it in an isolated
copy with no existing generated files if a new experiment is intended.

## Current cloud path

`cloud_readiness.json` records an actual T4 evaluation on the configured `rog`
controller at `2026-12-19T01:01:27.315512+00:00` (December 18 in New York).
Three Colab candidates were authenticated, ready, and T4 eligible; three
Kaggle candidates returned `HTTP_ERROR`. Account aliases and identity hashes
are omitted from the published evidence. Eligibility is not an allocation.

The current launch contract is `hepta-compute plan --provider colab` with one
frozen Python source, followed by `execute`, `inspect`, and `collect` using the
same request ID. Output artifacts use paths relative to the task's `work/`
directory. Collection verifies original task identity and content hashes,
then releases only that task's owned runtime. This readiness check allocated
no GPU. A meaningful frozen Torch forward/backward/learning task is a separate
experiment with its own request, source hash, device arithmetic evidence, and
terminal collection receipt.
