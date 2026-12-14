# Conditional construction of all 166 temporal-network parameters

## Result and exact scope

The supplied finite QVI temporal network can be compiled from realizable
boundary trajectories and output logits. The compiler reconstructs the full
active/refractory/escape law itself, solves eight linear controller systems
and one linear readout system, and writes all 166 trainable parameters.
It receives no teacher parameters, observations, controls or probability
states. Its small synthetic qualification passed, including autonomous
replay at two sequence lengths not supplied to the compiler.

This closes a conditional construction problem. It does not discover useful
hidden trajectories from raw labels. The targets carry much more information
than ordinary class supervision, and obtaining them may itself require an
optimization or teaching procedure. No training-speed comparison to BP,
held-out task score, or multimodal claim follows from this result.

The target architecture and its independent NumPy forward are pinned copies
of `../qvi_temporal_network/neuron.py` and `numpy_oracle.py`. Neither source
was modified. The NumPy copy has a dense full-law transition and was already
qualified independently against the Torch model in the parent experiment.
This module executes no Torch or task-training code.

## 1. Inputs, inverse kinematics and reconstruction of the complete law

The compiler accepts three arrays:

- `x`: `[B,T,5]` input sequences;
- `b`: `[B,T+1,8]` desired boundaries, including the initial boundary;
- `target_logits`: `[B,10]` desired absolute output logits.

The physical/grid constants are fixed, as in the target architecture. In
particular `dt=.0125`, `alpha=1.5`, and `[B_low,B_high]=[-.45,-.05]`.
Every sample must share the same initial eight boundaries. All boundary
states must lie in the open interval, and for every cell and time

\[
 v^*_{t,i}=\frac{b^*_{t+1,i}-b^*_{t,i}}{\Delta t},\qquad
 T^*_{t,i}=b^*_{t,i}+v^*_{t,i}/\alpha
 \in(B_{\rm low},B_{\rm high}).
 \tag{T1}
\]

Then the desired controller drive is uniquely defined by

\[
 d^*_{t,i}=\operatorname{logit}
       \frac{T^*_{t,i}-B_{\rm low}}{B_{\rm high}-B_{\rm low}}.
 \tag{T2}
\]

An endpoint, out-of-box inverse target or nonfinite value is rejected.
The algorithm does not clip the trajectory or its inverse sigmoid. A
numerically saturated sigmoid target may be physically admissible but
does not expose a finite recoverable drive to this compiler.

The initial full law is determined by the network: cubic reset deposition
at the fixed physical reset point, zero age mass and zero escape mass.
At every step the compiler evaluates the pinned local fields at the current
target boundary and advances the complete law with

\[
 \rho^*_{t+1,i}=\rho^*_{t,i}
       P(b^*_{t,i},v^*_{t,i}).
 \tag{T3}
\]

`P` is the actual dense finite-volume/age-queue transition. In particular
its release deposition uses the new coordinate frame
`b_t+dt*v_t=b_(t+1)`, and its escape coordinate is retained. The observations

\[
 C^*_{t,i}=\langle\rho^*_{t,i},\Phi_C(b^*_{t,i})\rangle,
 \qquad
 R^*_{t,i}=\langle\rho^*_{t,i},\Phi_R(b^*_{t,i})\rangle
 \tag{T4}
\]

are recomputed from these laws. They are never accepted as inputs. This
prevents an externally supplied feature table from silently replacing the
declared neuron dynamics.

The analytic fields remain the local frozen Brownian reset-QVI fields
sampled on the finite grid. They are not relabelled as exact Bellman values
of the finite transition matrix. Compilation is exact for the declared
finite recurrence, subject to the numerical tolerances below.

## 2. Eight linear controller systems

Let `bbar=2*(b-B_low)/span-1`. The desired drive equation is

\[
 d^*_{t,i}=w_i^T x_t+\beta_i
     -g_{Ci}C^*_{t,i}+g_{Ri}R^*_{t,i}
     +\ell_{ii}\bar b^*_{t,i}
     +\sum_{j<4}\ell_{ij}\bar b^*_{t,j},
 \tag{T5}
\]

where the raw-input term exists only for lower cells and the final sum
exists only for upper cells. Flattening batch and time gives these rows:

| Cell | Design row | Coefficients per cell |
|---|---|---:|
| Lower, `i=0..3` | `[x0..x4, 1, -C_i, R_i, bbar_i]` | 9 |
| Upper, `i=4..7` | `[1, -C_i, R_i, bbar_i, bbar_0..bbar_3]` | 8 |

All eight fits use unregularized SVD. Every design must have full column
rank under the declared relative singular-value threshold `1e-12`, and
every equation must meet the declared residual bound. The fitted effective
gains must satisfy `g_C>0` and `g_R>0`. Otherwise the compiler rejects the
target; it does not clip gains or switch to a constrained approximate fit.

Positive gains are decoded to the actual raw parameters with the stable
inverse

\[
 \operatorname{softplus}^{-1}(g)
       =g+\log(-\operatorname{expm1}(-g)),\qquad g>0.
 \tag{T6}
\]

The controller block therefore writes `4*9+4*8=68` effective coefficients,
which map one-to-one to the 68 corresponding trainable input, bias, gain
and link entries. Each of the 24 links has its original location: eight
self-links followed by the sixteen lower-to-upper links. No additional
cross-layer feature route is introduced.

## 3. Initial boundaries and the entire readout

The eight initial raw parameters are fixed by

\[
 a_i^*=\operatorname{logit}
   \frac{b^*_{0,i}-B_{\rm low}}{B_{\rm high}-B_{\rm low}}.
 \tag{T7}
\]

The actual head features are computed from the supplied trajectory:

\[
 F[b^*]=\left[
    \frac1T\sum_{t=1}^T\bar b^*_{t,4:8},
       \bar b^*_{T,4:8}\right].
 \tag{T8}
\]

This uses post-update boundaries, matching the source. The single
multi-output linear system

\[
 [F[b^*],\mathbf1]
 \begin{bmatrix}W_{\rm head}\\d_{\rm head}\end{bmatrix}
       =\text{target logits}
 \tag{T9}
\]

must have column rank nine and low residual. It writes 80 readout weights
and 10 offsets. Thus the complete accounting is **68 + 8 + 90 = 166**.
Absolute logit targets identify the readout offsets; ordinary class labels
or softmax probabilities would not by themselves identify an arbitrary
common-logit component in the same way.

## 4. Exact autonomous-replay theorem

Assume that (T1) is legal, all samples share the prescribed initial boundary,
and finite parameters satisfy the row equations (T5), (T7), and (T9)
exactly, with positive effective gains. Then the autonomous target network
reproduces the supplied boundary path, the reconstructed complete law and
the target logits.

**Proof.** Equation (T7) gives the target initial boundary. Its fixed reset
initialization gives the same complete initial law as reconstruction. Suppose
that the autonomous boundary and law agree with the reconstruction at time
`t`. Its local fields and their own-law expectations therefore agree with
(T4). Its raw input and current cross-cell boundaries also agree. Equation
(T5) consequently gives exactly the drive in (T2). Applying the sigmoid and
boundary relaxation produces the velocity in (T1) and the target next
boundary. The deterministic transition (T3), including new-frame release,
age queue and escape, gives the same next complete law. Induction proves
agreement at every time. The head then sees (T8), and (T9) gives the target
logits. No same-step implicit fixed point is invoked; this is the explicit
temporal schedule of the pinned source. ∎

Full rank is not needed for this replay implication alone. It is required
by this compiler to reject non-identifiable target sets and to support the
stronger parameter-identification statement below.

## 5. When identical behavior on new inputs follows

Suppose the supplied target trajectories/logits were generated by one
member of this same fixed-grid network family, with finite nonsaturated
inverse targets and positive gains. Its true linear coefficients satisfy
every reconstructed row system, because its law is precisely (T3).
If all eight controller systems and the head have full column rank, their
exact solutions are unique. The gains' mathematical softplus inverse and
the initial sigmoid inverse are also unique. Hence all 166 parameters are
the teacher's parameters.

In exact real arithmetic, this proves the same function for every admissible
input sequence and every positive sequence length supported by the same
architecture. It is parameter identification of a realizable teacher,
not statistical generalization from labels. Merely fitting finitely many
target trajectories without the rank and realizability assumptions would
not imply this result.

With floating-point residual tolerances, exact parameter identity is not
asserted. The measured parameter errors and autonomous holdout errors below
are the relevant numerical evidence. There is no claim of an all-input,
all-horizon numerical error bound from finite target agreement alone.

### Minimum norm and minimum change

The SVD computes the unregularized least-squares solution. Under full column
rank it is unique. If the equations are exactly realizable, it is therefore
also the minimum-norm solution and the minimum-change equality solution
from any prior, since there is only one feasible point. An optional prior
is used only to report the final raw-parameter edit distance; it does not
enter the primary qualification or change the unique answer.

For inexact supplied equations, the returned candidate minimizes squared
row residual and must pass the numerical acceptance checks. The code does
not claim to find the smallest edit among all points lying inside a
residual-tolerance tube. Rank-deficient nullspace editing, retention
constraints, regularization and robust noisy-target fitting are separate
problems and are explicitly rejected or left outside this implementation.

### Mathematical softplus and the Torch shortcut

The pinned NumPy contract uses `logaddexp(0,raw_gain)`. Torch's standard
softplus uses a large-input linear shortcut above raw value 20. Exact
real-arithmetic parameter-identification statements here concern the
declared mathematical/NumPy contract. The qualification teacher lies below
that shortcut. Backend roundoff or shortcut behavior at other raw values
does not acquire a bitwise-equivalence guarantee from this proof.

## 6. Synthetic qualification actually executed

`PROTOCOL.json` fixes the synthetic seed, inputs, contexts, numerical gates
and negative controls. The training context is 24 sequences of 32 steps.
The compiler receives only inputs, target boundaries and target logits.
Its prior is `None`. Teacher parameters and traced observations are retained
only for verification after compilation.

| Measurement | Result |
|---|---:|
| Reconstructed law vs teacher trace | `2.78e-16` maximum error |
| Recomputed C/R vs teacher trace | `2.78e-16` maximum error |
| Input-weight recovery | `8.36e-15` maximum error |
| Bias recovery | `5.96e-12` maximum error |
| Raw-gain recovery | `3.96e-11` maximum error |
| Link recovery | `2.90e-12` maximum error |
| Initial-boundary parameter recovery | `4.10e-16` maximum error |
| Readout-weight recovery | `2.55e-13` maximum error |
| Output-offset recovery | `2.48e-14` maximum error |

All 166 entries are written and are nonzero relative to the zero reference
in this fixture. Controller condition numbers range from about 1,306 to
24,237; the head condition number is about 36,233. Every controller row
has rank 9 or 8 as required, and the head has rank 9. These are ordinary
unscaled design-matrix condition numbers, not a claim that arbitrary target
sets have comparable conditioning.

The independent-input replay checks use the compiled parameters without
forcing the boundary trajectory:

| Holdout | Boundary error | Full-law error | Logit error |
|---|---:|---:|---:|
| 12 sequences × 16 steps | `2.22e-16` | `1.17e-15` | `2.11e-15` |
| 12 sequences × 64 steps | `2.11e-15` | `2.03e-15` | `4.97e-15` |

The longest checked probability-mass error is `2.34e-15`. These are fresh
synthetic inputs and different horizons of the same known teacher, not a
task holdout score. The replay uses the pinned independent dense NumPy
model; no new Torch replay is silently attributed to this local run.

All nine negative controls were rejected for the intended reason:
nonfinite inputs, bad shape, boundary-domain violation, sample-specific
initial states, impossible inverse target, deficient lower-controller
design, deficient head design, inconsistent logit equations, and a legal
kinematic path whose unique fit requires a negative effective Call gain.
The last fixture intentionally lies outside the positive-gain network
family while retaining valid law evolution; it checks the gain gate rather
than merely invalidating the boundary geometry.

### Complete cost accounting

On this local single-thread NumPy execution:

| Work | Seconds |
|---|---:|
| Generate teacher training targets | 0.1208 |
| Reconstruct target full laws and C/R | 0.1246 |
| SVD solve and parameter decoding | 0.0016 |
| Autonomous compiled-model acceptance replay | 0.1292 |
| **Complete compile, including reconstruction and replay** | **0.2555** |
| Full qualification, including holdouts and negative controls | 1.3398 |

Source hashes, exact timings, ranks, singular values, residuals and failures
are in `qualification/RESULTS.json`. Reporting only the linear-solve time
would omit most of this method's work. This experiment has no optimization
baseline and establishes no speedup over learning with BP.

## 7. Interface, artifacts and remaining blockers

`compile_parameters(x,b,target_logits)` returns parameters, diagnostics,
reconstructed laws and an autonomous replay. It raises `CompilationRejected`
with a specific code and diagnostic details when a target is inadmissible.
The acceptance policy is explicit in `Policy`; no clipping or hidden
regularization is applied.

`qualification/TARGETS.npz` contains exactly the three compiler inputs.
`TEACHER_FOR_VERIFICATION_ONLY.npz` is not read by the compiler.
`COMPILED_PARAMETERS.npz` has the seven trainable arrays accepted by the
original parameter interface. The reconstructed law and holdout arrays are
stored separately so the verification can be inspected without regenerating
the teacher. To repeat qualification, preserve the existing `qualification/`
directory and execute `qualify.py` in a fresh copy.

The remaining learning problem is substantive: find useful realizable
hidden paths and logit targets from raw task supervision without paying an
equivalent or greater optimization cost. Noise in a boundary path is also
amplified by differencing, inverse sigmoid and ill-conditioned row systems;
the positive replay here does not qualify a noisy compiler. Task quality,
long-horizon stability, continuum sensitivities and multimodal scaling remain
separate evidence requirements.
