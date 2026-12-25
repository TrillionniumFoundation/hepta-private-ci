# Indexed moving-boundary oracle: observed qualification result

**PASS: 570 of 570 frozen checks; all 473 scientific rows are present.**
The unchanged oracle was executed once on the current execution-host CPU,
under the pre-execution host amendment. The scientific source, reference,
protocol, and appendix match the original frozen SHA-256 and Git identities
before and after execution. This is an observed result for the specified
indexed-contract subfamily, replacing a previously source-only repository
record with actual numerical evidence.

## Execution identity

- Baseline source commit: `359b2a2a6b4780c0892a60f4ae981833722ba480`.
- Source SHA-256: `f95f70a3e3701091127db84cda698dba659636b4051b9ace4d38d277e5d1e372`.
- Result SHA-256: `84c40622a0f3bc81c85b0d671b2fdb6b877c91e29455cd9086f131a7ab279511`.
- Oracle start: 2026-12-05 08:43:52 UTC.
- Runtime: Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0,
  Linux x86_64 with glibc 2.41.
- All four declared numerical thread environment variables were set to one.
- External timeout: 180 seconds; not reached; process return code zero.
- Process wall time: 7.6924 seconds. Scientific computation before JSON
  serialization: 3.1906 seconds. These are oracle timings, not training speeds.
- No integration warning, fatal exception, nonfinite scientific value, package
  installation, GPU computation, stochastic sampling, or training occurred.

`HOST_AMENDMENT.md` records the only execution-contract change: current CPU
instead of the frozen ROG CPU location. This run does not fulfill that original
facility clause and is not reported as ROG, Colab, or Kaggle evidence.
The original protocol and source were not edited or re-sealed.

## What was checked

The explicit contract indexes all coupons and maturity principals by absolute
calendar time, A(t)=exp(c t), with proportional recovery and the complete
equity rollover cash flow. Under this contract the prices and boundary obey

\[
d(t,V,\tau)=A(t)d_*(V/A(t),\tau),\quad
E(t,V)=A(t)E_*(V/A(t)),\quad
B(t)=A(t)b_*,
\]

where the fixed template is rebuilt with r_eff=r-c. The debt discount becomes
r+premium-c. Reusing the nominal r template while merely moving its boundary
is not this transformation.

The oracle retains the independent calendar and remaining-maturity derivatives
in the debt PDE, and the calendar derivative plus all financing terms in the
equity PDE. It compares prices against independent SciPy inverse-Gaussian or
Levy hitting-law cash-flow integration, including defective hitting probability
when the relative drift points away from the boundary.

| Scientific row group | Required | Observed |
|---|---:|---:|
| Parameter domains | 5 | 5 |
| Independent cash-flow quadrature | 45 | 45 |
| Debt PDE at both finite-difference steps | 270 | 270 |
| Equity PDE at both finite-difference steps | 90 | 90 |
| Boundary, terminal value, and smooth pasting | 15 | 15 |
| First passage and both derivative meanings | 45 | 45 |
| Zero-growth consistency | 3 | 3 |
| **Total** | **473** | **473** |

## Numerical accuracy against the frozen gates

| Quantity | Maximum observed discrepancy | Frozen gate |
|---|---:|---:|
| Cash-flow price, normalized | 1.4518e-14 | 1e-8 |
| Quadrature error estimate | 2.6980e-10 | 1e-8 |
| Debt PDE, normalized residual | 8.4029e-9 | 2e-5 |
| Equity PDE, normalized residual | 1.1041e-7 | 2e-5 |
| Equity right derivative at the boundary | 2.2200e-9 | 1e-6 |
| First-passage probability versus independent law | 1.1103e-16 | 1e-10 |
| Fixed-margin boundary-speed derivative | 9.3482e-10 | 1e-7 + 1e-6 times absolute derivative |
| Fixed-initial-value chain derivative | 1.1791e-7 | 1e-5 + 1e-5 times absolute chain derivative |

Every per-row gate, including boundary values, terminal values, reference
first-passage consistency, derivative positivity and its applicable score
bound, passed. The complete rows retain each PDE term, each cash-flow component,
all quadrature error estimates, both finite-difference scales, and the
individual derivatives in `result.json`.

## Negative controls detect actual omitted mechanisms

Each deliberately incorrect calculation had to exceed 1e-6 at some frozen
point. All four did:

| Deliberate error | Largest observed discrepancy |
|---|---:|
| Omit calendar derivative from debt PDE | 0.1599384 normalized residual |
| Omit calendar derivative from equity PDE | 0.0355529 normalized residual |
| Ignore boundary velocity in relative drift | 0.0986993 first-passage probability |
| Omit the changing initial optimal boundary from fixed-V0 derivative | 13.2232602 derivative difference |

The last two checks establish why passing only a current margin is insufficient
to infer how a changing boundary affects future events. For fixed relative
margin, changing c changes relative drift. For fixed physical V0, changing c
also changes b_eff(c), hence the starting relative margin. The total derivative
includes both effects. The fixed-margin score bound does not bound that total
derivative.

## Scope of closure

The previously unexecuted **finite-grid indexed-price and moving-wall oracle**
now has a complete, immutable result and raw logs. No tolerance, fixture,
finite-difference step, or quadrature setting was changed after observation.
The original ROG execution location remains a declared deviation.

This supports the explicit constant-index-growth subfamily, including its
near-zero relative drift fixture. It does not make arbitrary content-dependent
moving boundaries or nonlinear neural drift closed-form, establish general
optimal-policy verification, or demonstrate a trained network advantage.
Quadrature estimates and finite-difference residuals are numerical evidence on
the frozen grid, not global rigorous error bounds. The smooth-pasting test
concerns equity, not a zero derivative of the default-probability channel.

## Artifacts

- `result.json`: every scientific row, gate, summary, and runtime identity.
- `stdout.log`, `stderr.log`: raw subprocess streams; stderr is empty.
- `execution_started.json`, `execution_receipt.json`: arguments, timeout,
  environment settings, hashes, timing, exit status, and input immutability.
- `HOST_AMENDMENT.md`: host-only change declared before execution.
- `run_once.py`: one-shot external launcher with overwrite rejection.
- `MANIFEST.json`: byte sizes and hashes for all new artifacts.

No old source or result was overwritten and no commit was made by the reviewer.
