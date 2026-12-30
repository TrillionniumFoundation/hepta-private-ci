# HCSN fixed-weight column-margin native component

Date: 2026-12-29 America/New_York; qualification receipt: 2026-12-30 UTC.

This is an independently compiled and executed HIA scalar component. It is not
the public MCP guard, a complete NDU evaluator, or a checkpoint-to-hazard proof.
The Runtime branch currently under CI remains unchanged.

## Mathematical contract and provenance

The exact-rational source specification is private-ci commit
`d68bc6326f9a086de786db667bac02e4a5046e0a`, file
`tools/hcsn/feedback_contraction_20261229_r2/gate.py`. Its unmodified retained
copy, `reference_gate.py`, has SHA-256
`90d55ed675c5d796022175456e0ce54ace28d8b93e964a66e369d748ef730072`.

For fixed positive weights, recovery lower bound `rho`, hazard lower bound `ell`,
and influence upper bounds `L`, the coordinate margin is

\[
\gamma_j=\rho_j+\ell_j-\frac{\sum_i\omega_iL_{ij}}{\omega_j}.
\]

Rows `i` identify receiving hazards; column `j` identifies the perturbed readiness
coordinate. `L[j,j]` must be zero. The checker admits exactly when the supplied
representable column satisfies `gamma_j >= gamma_min > 0`. A network-level
decision requires **every column** to return 1 with the same `n`, fixed weights,
requested margin, scale, state definition, parameter identity, and time unit.
A successful single column is not a complete network gate.

## Complete scalar ABI

Target: Linux x86-64 LP64, SysV AMD64 scalar C ABI. One exported function accepts
six unsigned 64-bit words and returns one unsigned 64-bit word:

```text
hcsn_column_margin(n, j, weights_packed, column_packed, rates_packed, gamma_units)
```

All rates use exact scale `S = 32768 = 2^15`, with physical rate equal to integer
units divided by S. Weights are exact positive **integers**. A common multiplier
cancels; there is no automatic optimization, normalization, or approximate
conversion from a different weight certificate.

| Argument or field | Encoding and supported domain |
| --- | --- |
| `n` | Integer 1 through 4 |
| `j` | Integer 0 through `n-1` |
| `weights_packed` | Four 16-bit lanes; lane i occupies bits `16*i..16*i+15`; active weights 1 through 65535; inactive lanes zero |
| `column_packed` | Same layout; lane i is **L[i,j]**, in rate units 0 through 32768; diagonal lane j and inactive lanes zero |
| `rates_packed` low 32 bits | Recovery units, 1 through 4294967295 |
| `rates_packed` high 32 bits | Hazard lower-bound units, 0 through 32768 |
| `gamma_units` | Requested positive margin units, 1 through 4294967295 |

The influence range includes exactly 1. Larger conservative influence bounds
are unsupported and must be rejected, not clipped. The original rational gate
supports dimensions and numbers outside this deliberately bounded ABI.

| Return | Meaning |
| --- | --- |
| 1 | Well-formed column has margin at least the positive requested threshold |
| 0 | Well-formed column has insufficient margin; this does not prove instability |
| 2 | Malformed or unsupported input, including invalid dimensions, zero active weight/recovery/threshold, nonzero diagonal/padding, or out-of-domain rates |

There is no floating-bit reinterpretation. The host marshaller rejects negative
numbers, booleans, floats, NaN, infinity, and integers wider than 64 bits before
calling native code. Unsigned native code cannot recover signed intent if a
different caller deliberately wraps a negative value into a valid unsigned word.

## Exact arithmetic, termination, and overflow

The implementation compares

\[
(\rho_u+\ell_u)\omega_j\geq
\sum_i\omega_iL_{u,ij}+\gamma_u\omega_j.
\]

Dividing by positive `S*omega_j` gives the desired rational inequality, including
equality at the positive threshold. The kernel uses checked integer arithmetic:
there is no floating arithmetic, division, rounding, or wrapping add/multiply.

The loop examines exactly four lanes. Dimensions are checked first; its counter
is 0 through 4 and shift amounts are only 0, 16, 32, 48. Because `0 <= j < n`,
the selected weight is assigned exactly once and is positive. Inactive lanes
must be zero; the diagonal contribution is zero. At most three products
contribute to the sum. For **all supported inputs**:

- Rate sum is at most `4295000063`.
- Left product is at most `281472829128705`.
- Influence sum is at most `6442352640`.
- Right expression is at most `281477124030465`.
- Both comparison sides are smaller than `2^49` and fit unsigned 64 bits.

Invalid inputs return 2 before unbounded arithmetic. This is a source-level
boundedness and algebraic-equivalence argument under HIA semantics, not an
independent proof of all emitted machine instructions. The native qualification
is finite differential execution. The build receipt separately records the
trusted compiler, linker, loader, libc trap endpoint, and hardware assumptions.

## Conservative conversion and caller obligations

For exact nonnegative rational bounds, recovery and hazard lower bounds use
`floor(S*x)`; influence upper bounds and requested minimum margin use `ceil(S*x)`.
The host example accepts integers and `Fraction` only, rejecting floating input.
It does not transform a rounded measurement into an analytic full-domain bound.
Decreasing either lower bound or increasing influence/threshold can only make
admission harder at fixed positive weights. Therefore native admission with
these conversions implies the corresponding inequality for the original bounds.

Underflow of positive recovery to zero and overflow of any field are unsupported;
the caller must reject, not saturate. General rational weights can use a common
scaling only when the complete fixed vector is represented exactly in positive
16-bit integers. Independent rounding changes the certificate.

The caller must still establish the full-state lower/upper bounds, correct column
orientation, hazard independence of its own readiness bit, all original HCSN
assumptions, and `ell <= upper <= 1`. This checker does not receive `upper` and
does not compute the count-gain bound. The caller must bind the complete Markov
state, input domain, time units, policy/action dependencies, model bytes, graph,
caches, objective, and fixed weight vector. Finite sampled rows do not prove
global bounds. All columns must be checked against the same identities.

Task quality and exact rollback remain separate obligations. Contraction alone
does not imply improved trading return, correct Reset/Belief/Continuation Q, or
an NDU optimum. This component implements no checkpoint mapping, bound derivation,
perturbation-to-hazard analysis, optimizer, public route, or model transaction.

## Actual execution

The hosted HIA assembler and direct backend emitted machine code, linked by GNU
ld, and the resulting ELF symbol was actually called through ctypes. No C, Rust,
LLVM, assembly-source code-generation fallback, or whole-worker self-hosting was
used. The build receipt's `native_emitted_not_executed` is the build-stage status;
the separate qualification receipt records the subsequent native execution.

| Executed differential group | Cases |
| --- | ---: |
| Exhaustive bounded two-coordinate grid | 5184 |
| Deterministic structured random cases | 3000 |
| Eleven malformed-input classes | 2200 |
| Maximum fields and integer boundaries | 40 |
| Positive-threshold equality, neighbors, and weight-rescaling controls | 15 |
| **Total exact-oracle agreements** | **10439** |

There were 2838 admissions, 5401 insufficient-margin rejections, and 2200 invalid
inputs. All 8239 well-formed cases also matched the unchanged original HCSN gate's
exact coordinate margin. Five exact outward-conversion checks and eleven host
input-rejection checks were additional **Python** checks, not native executions.

Two asymmetric matrices were each executed with correct columns and incorrect
rows, adding **12 native calls**. Equal-weight star statuses were `[0,1,1]` with
columns versus `[1,1,1]` with rows. Nonuniform weights `[4,1,2]` gave `[1,0,1]`
versus `[1,1,1]`. Both expose false admission from the row mistake. The scalar
checker cannot determine that a caller mislabeled a row; external matrix-layout
binding is still necessary.

The artifact has 17824 bytes, 4740 bytes of machine text, one export, a 1248-byte
function frame, and only `abort` as an unresolved import. This bound/source
qualification does not claim an independently proved machine-code refinement.

## Reproduction

```sh
python qualify.py --hepta /path/to/hepta-language --output fresh_qualification
```

The output directory must not already exist. The original local compiler
checkout was `/workspace/scratch/131612d1dcfb/language`, with backend implementation
SHA-256 `b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98`.
Receipts bind the source, driver, retained reference, seed, executed case stream,
native core/object/text/artifact, compiler implementation, and linker toolchain.
