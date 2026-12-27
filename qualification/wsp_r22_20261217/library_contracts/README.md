# R22: reproduce the WSP library's serialized-parameter contracts

This directory runs five **unmodified upstream modules** from [wsp-toolkit](https://github.com/Exorust/wsp-toolkit/tree/ca2afba7a241038b22952af3921e6131fb4e285f), associated with [Weight-Space Programming Needs a Standard Library, arXiv:2612.22773v1](https://arxiv.org/abs/2612.22773v1). It also implements a small exact correction method for one observed serialization regression. Git blob identities and SHA-256 digests are in `UPSTREAM.json`; the upstream MIT license is retained.

The experiment concerns **what an editing primitive actually promises**. It uses six constructed linear cases, 32 predetermined synthetic SwiGLU cases and a static verification case. It does not reproduce the paper's agent benchmark, its success rates, its forward-pass metering, or any trained model. No Hepta quality, trading return or NDU improvement is inferred. All declared cases, including an extreme finite output and an unsuccessful steering direction, are retained.

## Reproduction

```bash
python reproduce.py
python repair_reproduce.py
```

The tested environment was Python 3.12.16, NumPy 2.3.5, SymPy 1.14.0. The selected modules form an isolated namespace package; the runner verifies their original Git blob hashes before import. No package installation, network access, gradient steps, LLM sampling or trained checkpoint is required. The small CPU checks completed in approximately 0.13 and 0.057 seconds respectively, excluding interpreter startup. These durations are test execution observations, not a speed comparison with training.

`PROTOCOL.json` predates the first execution. `FIRST_EXECUTION.json` records that execution's digest and why metadata was refreshed: exact license normalization and added rank/factor diagnostics. The fixtures, seeds and upstream candidate-generating code were unchanged. `REPAIR_PROTOCOL.json` was written after observing the constructed regression and before executing the new repair. Neither experiment is held out.

## Measured results

| Contract | Observed result | Consequence for Hepta integration |
|---|---|---|
| Small covariance eigenvalues versus an exact kernel | A full-rank protected matrix has a zero-dimensional kernel. The upstream routine still returns a successful target edit with mean background change `0.0003333333333333333`. Exact protected interpolation is infeasible. | Record the permissible background drift. A routine named `nullspace` does not establish exact preservation. |
| Pre-serialization versus stored parameters | For a non-axis-aligned exact kernel, the upstream F64 diagnostics report zero background drift. The stored F32 row has exact protected residuals `-1/67108864` and `-1/33554432`; mean absolute drift is `2.2351741790771484e-8`. | Verify the serialized candidate. A pre-cast zero is insufficient. |
| Dense update versus stored low-rank factors | All 32 cases differ between the returned dense F32 patch and the product of its separately rounded F32 factors: 569 of 1,536 words differ. Maximum relative Frobenius discrepancy is `8.095666304211089e-8`. | The two representations require different identities and forward contracts. This small discrepancy alone is not a quality failure. |
| Numerical versus exact rank | All 32 dense updates have numerical F32 rank one. In the four cases declared for exact rational checking, all four stored matrices have exact dyadic rank six. | Specify algebraic rank, numerical rank tolerance or factor count explicitly. Do not interchange them in a proof. |
| Static `ok` versus a budget decision | A finite, shape-compatible nonzero patch has `ok=true` while both requested rank and L0 budget flags are false. Both an explicit AND policy and an explicit OR policy reject it. | `ok` is a diagnostic. The trusted host owns the budget policy and evaluates every required flag. |
| Protected steering and finite values | Across the 32 predetermined synthetic cases, input/weight magnitudes were at most `3.9078990630368544`, but one returned finite patch had Frobenius norm `2,412,729,600`. One case's measured true SwiGLU target projection was negative. | Enforce actual parent-relative norm constraints before consuming a quality set. The linearized target and background penalty are not nonlinear behavior guarantees. |

The last row is a constructed small-sample example, not an estimate of failure prevalence in trained networks. At seed `20261231`, the fallback residual discriminant remains negatively separated and the source divides it by a floor of `1e-8`. The original implementation is retained, including this case. No enormous candidate was installed in Hepta.

The rank-truncated fixture is also retained. Its equality constraints are feasible without a rank cap and infeasible at the declared rank-one cap. The returned residual is a useful approximation, not an exact solution. Duplicate edit keys with different requested outputs are separately detected as inconsistent by the exact oracle.

## A small correction that actually changes the mathematical contract

`dyadic_repair.py` enumerates a declared neighborhood of stored F32 values and checks its linear equalities and squared-norm budget using exact fractions. The non-axis-aligned example starts from the upstream row near `(1,-2/13,-3/13)`. With the first coordinate frozen and each remaining coordinate allowed at most two adjacent F32 steps, it examines 25 candidates. Two satisfy all equalities. The selected row is:

```text
[1.0, -0.15384617447853088, -0.23076921701431274]
F32 words: 3f800000 be1d89da be6c4ec4
```

Its exact protected outputs are zero and its exact edit output is one. Its squared norm exceeds the real-valued minimum `14/13` by only `9/14636698788954112`. It passes the declared squared-norm budget `269231/250000`. At the exact real minimum budget `14/13`, the finite search correctly returns no candidate. A zero-radius search reports failure only within that neighborhood; inconsistent real linear equalities receive a different status before enumeration. The already exact axis-aligned case remains unchanged.

The finite search is optimal **only within its declared neighborhood**. It is deliberately capped at eight mutable coordinates, radius four and 100,000 candidates. It is not a scalable general neural-network solver. `FORMULAE.md` gives the exact feasibility and finite-search arguments.

An additional ordered F32 multiply/add diagnostic produces `(0,0,1)` both before and after repair in this tiny example. Thus the correction strengthens the stored real-linear identity, while this particular execution trace was already unchanged. We do not label it an FP32 execution improvement. A real Hepta kernel must still be checked under its own accumulation order, nonlinear operations and factorized path.

## How this changes the Hepta WSP interface

A proposal needs to identify the original checkpoint, immutable parent, support mask, serialized representation, arithmetic path, permissible background drift, exact budget policy and validation data. A trusted component recomputes these properties from the actual candidate before evaluating quality. In particular:

1. **State and circuit localization:** a covariance direction with little sampled activity may still carry a rare state or a control transition. The proposal must say whether preservation is exact, approximate or measured on a finite set.
2. **LoRA and actual execution:** parent-relative effective-matrix norms, factor norms and the unmerged `base(x) + B(Ax)` path are different quantities. An effective-matrix budget alone does not bound every intermediate rounding effect.
3. **Call/Put, First-Passage/Reset and Belief:** shared algebraic identities can become explicit equality/inequality constraints for a small circuit. Their satisfaction does not validate a trajectory simulator or eliminate a representation collision.
4. **Continuation Q and NDU:** local approximation error, classification accuracy and normalized patch size are supporting measurements. Adoption requires the declared trajectory-level objective and retention gates. A rejected or unavailable quality result remains rejected.

The direct numerical repair is an additional option after an analytic proposal, followed by actual kernel verification. It is especially appropriate for a small linear boundary/readout circuit with explicit invariants. It does not justify editing the current HeptaTrader model's masked rows without actual checkpoint geometry and validation data.

## Evidence

`RESULT.json` contains all fixtures, all 32 seeds, source identities, exact oracles, returned-patch diagnostics, synthetic forward measurements and environment information. `REPAIR_RESULT.json` contains every finite-search outcome, counts, exact rational values, candidate words and hashes. `MANIFEST.json` binds the files in this directory. Raw production weights and private market data are absent.
