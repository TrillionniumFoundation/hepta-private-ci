# HIA correlated output-portfolio Hamiltonian microkernel

This experiment implements a **state-local two-process quadratic Hamiltonian
choice** in actual HIA assembly. The coefficients can be supplied by a learned
value model or a stochastic-control solver. The experiment does not train that
model and does not claim a global optimum of the full multimodal NDU problem.

The initial grid enumerator and the algebraically reduced native kernel both
matched the independent Fraction oracle on all **282 frozen cases**. The second
kernel reduced the retained ELF from **21,928 to 13,736 bytes (37.36%)** and
machine text from **9,566 to 2,008 bytes**. This is an implemented mathematical
reduction of the controller, with separate finite execution evidence.

## Mathematical contract

For two compatible simultaneous latent updates, let `p` and `1-p` denote
their nonnegative weights. The same kernel applies to other controls only when
their derived Hamiltonian has this precise quadratic form. It maximizes

\[
H(p)=p\mu_0+(1-p)\mu_1-
\frac{\gamma}{2}\left[p^2v_0+2p(1-p)c+(1-p)^2v_1\right]
\]

over `p = j/16`, `j = 0,...,16`. This is a local quadratic Hamiltonian,
including the shared-noise covariance `c`. It is not an average of a text
string and an audio waveform. In a full NDU HJB system, the coefficients must
come from the correct state dynamics, value derivatives and recursive driver.
Calling arbitrary modality scores `mu` does not establish that relationship.
Pure compute-time fractions with independently time-changed noise have a
different covariance law and require a separately derived Hamiltonian.

The external entry is

```
ndu_correlated_portfolio_grid16(m0:i16, m1:i16, v0:u16,
                              covariance:i16, v1:u16, gamma:u16) -> u8
```

Signed mean and covariance inputs are supported. Nonnegative diagonal variance
and risk aversion are enforced by the unsigned input types. The covariance
matrix is positive semidefinite exactly when `covariance**2 <= v0*v1` under
these diagonal constraints. An invalid covariance returns `255`; otherwise the
return is `j`, with feasible weights `(j/16, 1-j/16)`. Ties return the smallest
index. The caller must reject the sentinel before using a result as a weight.

Every candidate is compared using the exact scaled integer objective

\[
512H(j/16)=32[j\mu_0+(16-j)\mu_1]-\gamma
[j^2v_0+2j(16-j)c+(16-j)^2v_1].
\]

All arithmetic uses checked signed 64-bit operations after widening. Across the
entire typed input domain, the absolute quadratic form before multiplying by
`gamma` is at most `65535 * 256`; the resulting absolute penalty is less than
`2**40`. The absolute reward is at most `32768 * 512 = 2**24`. Consequently
the score and all displayed intermediate sums fit signed 64-bit arithmetic.
The covariance admission products also fit. This bound follows from
`j+(16-j)=16` and the maximum absolute supplied coefficient, and applies even
before the PSD check.

The source is an acyclic, unrolled comparison over all 17 candidates. By
induction, after candidate `j`, the retained score is the maximum over
`0,...,j` and the retained index is the first maximizer. The returned index is
therefore globally optimal **on this finite feasible set for these exact
coefficients**. This mathematical argument is separate from the compiler's
Core admission and from finite native execution observations.

## Continuous-action error

Set `A = v0 - 2*c + v1 >= 0`. When `gamma*A > 0`, the continuous optimum is

\[
p^*=\operatorname{clip}_{[0,1]}
\frac{\mu_0-\mu_1+\gamma(v_1-c)}{\gamma A}.
\]

For an interior optimum, the nearest grid point is at most `1/32` away and
`H(p*)-H(p) = gamma*A*(p-p*)**2/2`. For a boundary optimum, the grid contains
the optimum. Thus

\[
0\le H(p^*)-\max_{j=0}^{16}H(j/16)\le\frac{\gamma A}{2048}.
\]

If `gamma*A=0`, the objective is affine, and the grid contains an optimal
endpoint; a constant objective returns zero by the tie convention. This bound
does not include value-model approximation, coefficient estimation, time
discretization or encoder errors.

For a real-valued adapter, suppose each mean coefficient has quantization
error at most `epsilon_mu`, each covariance coefficient at most `epsilon_cov`,
and `gamma` is exact. On the simplex the resulting uniform Hamiltonian error
is at most `epsilon_mu + gamma*epsilon_cov/2`. The selected grid point has
additional regret at most twice this error. A production adapter must preserve
PSD, state the coefficient scale, and check its quantization and range bounds.

## Closed-form integer reduction

`build_closed_form.py` emits `selector_closed.hia` with exactly the same public
entry and input contract. Write

\[
\delta=\mu_0-\mu_1,\qquad D=\gamma A,\qquad
M=\delta+\gamma(v_1-c).
\]

If `D>0`, maximizing the Hamiltonian is equivalent to selecting the grid point
nearest `M/D`. For `M<=0`, select zero; for `M>=D`, select sixteen. For the
remaining `0<M<D` case, calculate `q,r = divmod(16*M,D)` and select
`q + (2*r>D)`. A strict inequality selects the lower grid index at an exact
half-grid tie, preserving the enumerator's convention without a floating-point
rounding dependency.

If `D=0` because `gamma=0`, the objective is affine with slope `delta`. If
`gamma>0` and `A=0`, PSD implies `v0=v1=c`, so the risk term is constant and the
same affine rule applies. Select sixteen exactly when `delta>0`; otherwise
select zero. This covers singular covariance and constant-objective cases.

All inputs are widened before subtraction or multiplication. On the full typed
domain, `A<=196606`, `D<2**34`, `abs(delta)<=65535`,
`abs(M)<=65535*98304<2**33`, and `abs(16*M)<2**37`. On the interior branch,
`0<=r<D`, so `2*r<2**35`. These bounds justify the checked `i64` intermediates;
positive division and remainder on that branch implement the exact quotient
and remainder used by the mathematical argument.

## Frozen workload and observations

`build_inputs.py` deterministically creates `selector.hia`, `workload.json`,
`objective.json` and `cost_policy.json`. The oracle evaluates the unscaled
Hamiltonian using Python `Fraction`, independently of native integer scaling.
The frozen workload has **282 distinct cases**: **227 valid covariance cases**
and **55 invalid covariance cases**. It includes signed extremes, singular
covariance, zero risk aversion, exact ties, negative correlation, and a fixed
random seed. It is a synthetic arithmetic qualification, not a held-out model
quality benchmark.

For `(mu0,mu1,v0,v1,gamma)=(2,1,4,4,1)`, the exact grid selections illustrate
why correlation is necessary:

| Covariance `c` | Selected `j` | First process weight |
| --- | ---: | ---: |
| -3 | 9 | 0.5625 |
| 0 | 10 | 0.625 |
| 3 | 16 | 1.0 |

Live execution evidence is stored in `evidence/`. Core admission, direct
shared-object emission, and native execution were obtained from the retained
HIA tool contract on 2026-12-26 America/New_York. Both baseline and candidate
observations independently matched the Fraction oracle in **282/282 cases**.
`verify_results.py` checks the frozen input hashes, actual outputs and complete
case counts; `evidence/native_cases.csv` retains every actual output.
The native evaluation result is in `evidence/evaluation.json`. The build result
alone reports `native_execution_observed=false`; the later execution reports
provide the distinct execution evidence.

The two identical-artifact runs had observed medians of 3043.5 ns and
3115.5 ns per call, including ctypes FFI overhead, with no warmup and one
observation per case. These numbers document this run and do not establish a
performance improvement. The final ELF was 21,928 bytes and its machine text
9,566 bytes. No executable binary is checked into the repository. The retained
measurement artifact contains additional raw process records; the repository
keeps the complete native observation subreports and excludes those process
records and private machine paths.

The declared objective requires Core admission and encoding consistency.
Encoding consistency rederives bytes with the same implementation; it is not an
independent machine-refinement proof. The current independent Safe Core
profile supports at most 64 operations of one unsigned acyclic function. This
signed, larger enumerator is outside that profile; the smaller closed-form
kernel also uses signed integers. No all-input Core-to-machine refinement claim
is made. The first functional qualification uses identical baseline and
candidate artifacts. A second evaluation uses the enumerator as baseline and
the closed form as candidate under the same frozen context and input workload.
Its declared improvement metric is artifact size. No deployment was requested.

The paired second evaluation independently matched both actual native outputs
to the Fraction oracle in **282/282 cases**. `verify_comparison.py` validates
that comparison and writes `evidence/comparison_cases.csv` and
`evidence/comparison.json`.

| Observation in the paired run | Grid enumerator | Closed form |
| --- | ---: | ---: |
| Correct actual native outputs | 282/282 | 282/282 |
| Retained ELF bytes | 21,928 | 13,736 |
| Machine text bytes | 9,566 | 2,008 |
| Native stack frame bytes | 2,608 | 576 |
| Observed median call time, ns | 3,169.5 | 2,600.5 |

The observed median ratio is about 1.219, with a single ordered pass, no warmup,
one call per input and ctypes FFI overhead included. This observation is not an
end-to-end model speedup or a statistically established latency improvement.

Four additional exact half-grid cases were executed in a separate ephemeral
Linux x86-64 workspace using a byte-for-byte SHA-pinned copy of the retained
closed-form ELF. All four actual outputs matched the rational oracle and used
the lower tied index. They are recorded in `evidence/exact_ties.json`, separate
from the original 282-case workload; no timing claim uses these extra controls.

## Discovered HIA boundary and integration

The observed `hia-backend-v1` profile is the direct Linux x86-64 backend with
integer/Boolean scalar external arguments and at most one scalar result. The
build reports `codegen_backend=hia-direct`, no LLVM code generation, and no
external assembler. Shared-object linking uses the discovered linker profile.
This profile does not expose floating-point tensor or GPU operations. Existing
repository software floating-point kernels are a separate implementation route;
their existence does not change the observed native opcode contract.

Use this kernel after a joint-state controller computes a valid pairwise
Hamiltonian. A complete integration still needs arbitrary modality counts,
budget and deadline constraints, correct state-dependent recursive utility,
learned dynamics/value calibration, and measured real generator quality. The
new native arithmetic evidence closes the concrete code-generation question
for this small controller, while leaving those model and system obligations
explicit.

Recreate the frozen inputs with:

```bash
python3 research/ndu_portfolio_20261226/hia/build_inputs.py
python3 research/ndu_portfolio_20261226/hia/build_closed_form.py
python3 research/ndu_portfolio_20261226/hia/verify_results.py
python3 research/ndu_portfolio_20261226/hia/verify_comparison.py
```

For a fresh native run, discover current HIA manifests, retain these exact
inputs, create a bounded context, import the assembly, obtain Core admission,
emit a shared image, obtain encoding verification, and evaluate the entire
frozen workload. Retain the issued context, build, verification and evaluation
identities. A source digest or a previous receipt does not substitute for a
fresh observed run under a changed backend.
