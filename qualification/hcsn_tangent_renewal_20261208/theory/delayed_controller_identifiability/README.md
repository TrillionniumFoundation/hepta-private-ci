# Post-hoc identifiability audit of the delayed synthetic controller

## Finding

The three unknown controller coefficients in the frozen delayed synthetic
task are identifiable from its **complete boundary and emitted-rate
trajectories**, when the other declared dynamics, initial state and histories
are known. A three-row minor is strictly positive by exact analysis. The full
160-by-3 design has rank 3 and 2-norm condition number 31.17047. One least-
squares solve recovers the teacher coefficients with maximum absolute error
1.93e-14.

Consequently the incorrect B10 sign after the original 30 Adam updates does
not demonstrate structural nonidentifiability of this fully observed,
three-parameter task. That optimizer run did not recover the unique exact
zero-trajectory-error parameter. This diagnostic does not determine whether
more iterations, different optimization geometry, or another issue would
explain its finite-iteration behavior.

This is explicitly a **post-hoc diagnostic prompted by the observed Adam
failure**. Its own protocol was frozen before calculating the SVD or solving
the linear system. No target, original training record, iterate selection,
protocol or code in `../delayed_population_operator` is changed. No new
population forward pass, optimizer, data access or real-task fit is performed.

## 1. Observation model and known quantities

The saved teacher gives all post-step physical boundaries b^1,...,b^80 and
emitted rates E_0/dt,...,E_79/dt. The initial b^0 and the continuum initial
active/age/history law are known. D, tau, baseline beta, fixed geometry,
dt=0.01, refractory d=0.3, transmission delta=0.07 and K=7 are fixed.
External forcing is zero. The only unknown coefficients are

\[
\theta=(W_{00},W_{11},B_{10})^{\mathsf T}.
\]

All other entries of W and B are known zero, exactly as in the original
training mask. This is a strong observation model. It is substantially more
informative than class labels or raw input observations and cannot be silently
substituted for a multimodal representation-learning objective.

The diagnostic reads the already saved `TRAINING.json`, `VALIDATION.json`,
`PROTOCOL.json` and sealed `MANIFEST.json` of the previous directory, checking
their hashes before calculation. Its script does not import the population
operator. The teacher coefficient values are consulted for comparison only
after the observation design and single least-squares solve have been formed.

## 2. Reconstruct endpoint flux directly from saved boundary and emission

The inherited numerical core uses the midpoint boundary

\[
b^{n-1/2}=(b^{n-1}+b^n)/2
\]

for the absorbing coefficient in the previous active-state update. If M_0^n
is the current first-cell active mass, its recorded emitted rate satisfies

\[
{E_{n-1}\over\Delta t}
 ={2D\over h^2(L-b^{n-1/2})^2}M_0^n.
\]

The controller's endpoint flux is instead

\[
J_n={2D\over h^2(L-b^n)^2}M_0^n.
\]

Eliminating the same M_0^n gives the exact discrete identity

\[
J_n={E_{n-1}\over\Delta t}
\left({L-(b^{n-1}+b^n)/2\over L-b^n}\right)^2,
\qquad n\ge1.
\tag{I1}
\]

D and h cancel in this identity. No controller weights or teacher parameter
values are used. It is valid for this recorded midpoint-exit scheme; replacing
J_n by E_{n-1}/dt without the moving-domain factor would be an incorrect
reconstruction.

At n=0, the known continuum initial density is integrated over its first
cell. The initial first-cell masses are
(0.0008752893519,0.0007994083050); applying the endpoint coefficient recovers
the recorded initial flux to within 2.23e-16. Past history slots are known
constant at the continuum initial rate.

The controller observes J_(n-K) for n>=K and the corresponding prescribed
past-history slot for n<K. This produces its entire delayed signal from
observations and known initial data, without replaying the population model.

## 3. Linear design

The strictly interior boundary determines the coordinate uniquely:

\[
q_i^n=\log{b_i^n-\ell\over u-b_i^n}.
\]

Rearrange the exact discrete controller update into

\[
z_i^n={\tau_i\over\Delta t}(q_i^{n+1}-q_i^n)
                  +b_i^n-\beta_i.
\]

For the known mask,

\[
z_0^n=W_{00}J_{0,n-K},\qquad
z_1^n=W_{11}J_{1,n-K}+B_{10}b_0^n.
\tag{I2}
\]

The two rows at time n of A theta=z are therefore

\[
A_{2n,:}=(J_{0,n-K},0,0),\qquad
A_{2n+1,:}=(0,J_{1,n-K},b_0^n).
\tag{I3}
\]

The initial negative-time rates use the prescribed history. There is no
implicit parameter dependence hidden in A: its fluxes follow (I1), and its
boundary and right-hand side come from saved observations. The baseline used
is the actual fixed baseline in the saved validation receipt, independently
checked against its exact physical construction below.

## 4. A strict analytical rank witness

Exact decimal-to-rational conversion of the frozen parameters gives

\[
\Phi_0={10\over27},\qquad \Phi_1={40\over63},\qquad
\beta_0=-{37\over270},\qquad \beta_1=-{169\over4200}.
\tag{I4}
\]

These are the rates and baselines for initial b=(-1/10,1/20),
D=(1/4,7/20), tau=(1/2,7/10), d=3/10, L=1 and reset=9/10. In particular
the rate denominators are 27/10 and 63/40. The baseline construction uses
the original learner W=(1/10,3/20) on its diagonal and B10=1/20, which gives
exactly (I4), independently of the teacher observations.

For the teacher W00=7/20 and no incoming boundary edge to unit 0,

\[
q_0^0=\log(19/9),\qquad
q_0^1-q_0^0={1/100\over1/2}
 \left[-{37\over270}+{7\over20}{10\over27}+{1\over10}\right]
 ={1\over540}>0.
\tag{I5}
\]

The guard map is strictly increasing. Thus b_0^1-b_0^0 is strictly positive.
Since K=7, both the first and second update use the same initial delayed
rates. The rows numbered 0,1,3 form the minor

\[
\begin{pmatrix}
\Phi_0&0&0\\
0&\Phi_1&b_0^0\\
0&\Phi_1&b_0^1
\end{pmatrix},\qquad
\det=\Phi_0\Phi_1(b_0^1-b_0^0)>0.
\tag{I6}
\]

This proves rank 3 without relying on a floating SVD threshold. The saved
first boundary is b_0^1=-0.09886942181059255 and the determinant is
0.000265862008091113. The observed q increment differs from 1/540 by
1.42e-16; the saved baseline differs from (I4) by 1.39e-17. These checks tie
the argument to the actual frozen experiment rather than a nearby model.

The argument also proves injectivity for the stated observation model.
If another admissible three-coefficient vector produced exactly the same
complete b and E trajectories, (I1) would produce the same J, hence the same
A and z. The positive minor then forces the coefficients to agree. In
particular the original exact full-trajectory objective has a unique
zero-error parameter under the declared mask and fixed initial conditions.
This statement does not make its nonlinear optimization landscape globally
convex or prove optimizer convergence.

## 5. One numerical solve and the original failed coefficients

The diagnostic makes exactly one call to `np.linalg.lstsq` with fixed
relative rank threshold 1e-12. No alternate subset, truncation, regularizer,
noise level, learning rate or restart is tried.

| Quantity | Result |
|---|---:|
| Design shape | 160 by 3 |
| Rank | 3 |
| Singular values | 6.520722389, 3.691985733, 0.209195509 |
| 2-norm condition number | 31.17047027 |
| Recovered W00 | 0.34999999999999837 |
| Recovered W11 | 0.45000000000000100 |
| Recovered B10 | 0.20000000000001925 |
| Maximum coefficient error | 1.93e-14 |
| Maximum controller equation residual | 6.99e-14 |
| RMS controller equation residual | 2.77e-14 |

The condition number is for this unscaled physical design and chosen units.
The two unit-1 columns have cosine -0.93438; they are correlated but not
linearly dependent. These numbers quantify this experiment and do not prove
any specific explanation of Adam's behavior.

For comparison only, the original final Adam coefficients
(0.3186127011,0.3658230920,-0.2631312888) have controller-equation RMS
residual 0.0259931 against the same teacher observations. Their original
trajectory objective remains 7.07384e-5, unchanged. That objective and the
controller-equation residual have different definitions and units; the
diagnostic does not compare them as if they were the same score.

With exact A and noisy z, the elementary bound
||delta theta||_2 <= ||A^+||_2 ||delta z||_2 describes linear-solve sensitivity.
Here z contains a time difference of observed q and (I1) uses observed E,
so measurement errors can be amplified before reaching the solve. No noisy,
partially observed or real-data recovery claim is tested.

## 6. Meaning for direct parameter programming and BP

The algebra makes direct recovery possible for this small linear controller
when complete hidden trajectories and fixed population dynamics are supplied.
It does not construct the encoder, infer unknown diffusion or initial laws,
choose hidden populations, or replace the credit assignment required for a
class-label or multimodal objective. The full trajectory information is an
explicit assumption, not an automatically available training signal.

This result clarifies one concrete blocker: the wrong coupling sign in the
fixed synthetic run reflects failure to recover an identifiable solution
within its 30 updates, not an impossibility of identifying these three
coefficients from the supplied complete trajectories. It neither proves an
Adam convergence obstruction nor upgrades a retrospective algebraic
diagnostic into a cold training or general WeightCode success.

The script took approximately 0.0163 seconds after imports, including reading
and hashing the saved receipts. That is a diagnostic execution cost, not a
training-speed comparison. The original fit and all of its costs remain part
of the record that motivated this analysis.

## 7. Reproduction and evidence

From this directory, using a new output path:

```bash
python audit_identifiability.py --output RECHECK.json
```

The script rejects changed input identities or an existing output. Only
NumPy and the standard library are used. `RESULTS.json` retains the entire
reconstructed flux, delayed signal, design, response, SVD, single solve,
exact rational identities and comparison against the original Adam result.
It records zero new training runs and no population-model import/execution.

`PROTOCOL.json` labels the diagnostic as post-hoc and was frozen before this
calculation with SHA256
`be8f91a7b49913f452a924279ab03e60ae874c40a57ebb3bd2b69d4c5016a40c`.
The source and all input/output identities are listed in `MANIFEST.json`.
