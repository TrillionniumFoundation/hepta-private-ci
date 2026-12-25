# Recurrent transverse crossings of the zero default contact

This explicitly named variant changes **both the restoring target and the
observed section** from d=.05 to d=0. It inherits the frozen parent cache and
implementation through a hash-checked subclass; the earlier oscillator is
unchanged. The coordinate is the logarithmic margin

\[
x=\log(V/V_b),\qquad x=0\iff V=V_b.
\]

It is not the arithmetic difference V-Vb. The boundary remains constant; x is
the continuous time-varying message candidate.

## Model and exact argument

With g=1.8, epsilon=.03, guard strength 8 and margin width .05, the equations are

\[
\dot x=q[-\kappa(x)x-gR(x)+h+u_g(x)],\qquad
\dot h=q\epsilon[gR(x)-h],\quad
\kappa=1+\frac{A}{4(1+A)}.
\]

The parent call/risk cache, clock q, and C1 inward force u_g are unchanged.
`proof.py` binds the parent source, protocol, saved cache and exact Bernstein
bounds by hash. The inherited real cached field has A>=0 and 0<R<1. The proof
does not claim an approximation-error bound for the full financial model.

On `[L+m,U-m] x [0,g]`, the unguarded first component is bounded in magnitude
by `1.25*max(abs(L),abs(U))+2g=4.85<8`. Thus the x faces point strictly inward;
the h faces do also because 0<R<1. This is a compact positively invariant
rectangle, with q at least approximately 0.20833333333333334.

An equilibrium requires h=gR(x), then `-kappa(x)*x+ug(x)=0`. The latter
expression is strictly positive for x<0 and strictly negative for x>0.
The unique equilibrium is therefore `(0,g*(1-rho))`. At contact, the branches
have matching first derivatives: A=0, A'=0, R=1-rho and R'=-rho. C1 is
sufficient for the following linearization and planar existence argument;
the field need not be C2 at contact.

\[
J_0=\begin{pmatrix}-1+g\rho&1\\-\epsilon g\rho&-\epsilon\end{pmatrix},
\quad \operatorname{tr}J_0=-1+g\rho-\epsilon,\quad \det J_0=\epsilon.
\]

All strict signs below use exact fractions of the saved binary64 constants:

| Quantity | Approximate display |
|---|---:|
| rho | 0.88576199663835 |
| Equilibrium h | 0.20562840605097005 |
| Linear trace threshold `(1+epsilon)/rho` | 1.1628405868721656 |
| Trace | 0.56437159394903 |
| Determinant | 0.03 |
| Discriminant | 0.1985152960565688 |

The equilibrium is a **hyperbolic repelling node**, not the repelling focus of
the previous d=.05 variant. Removing a sufficiently small repelling
neighborhood leaves a trapping annulus without equilibria. The standard
Poincare–Bendixson argument gives at least one nonconstant periodic orbit.
The required classical facts are the backward-stability exclusion in
Proposition 5.9 and the theorem in section 5.3 of Brendle's
[Stanford ODE notes](https://web.stanford.edu/class/math63cm/ode.pdf).

The contact itself must be crossed. Indeed,

\[
\frac{d}{dt}(x+h/\epsilon)=q[-\kappa(x)x+u_g(x)].
\]

The right side has the opposite sign to nonzero x. Its integral over a full
period vanishes, so a nonconstant periodic orbit has both positive and
negative x. At x=0, `xdot=h-g*(1-rho)` because q(0)=1. A zero crossing
velocity would place the state at the unique equilibrium, impossible on a
nonconstant orbit. The periodic orbit therefore has recurrent transverse
downward and upward crossings of **the zero default contact itself**.

The proof is for this isolated autonomous real saved-cache field and admitted
initial rectangle. It does not establish a unique cycle, stability rate,
nondegenerate Hopf bifurcation, coupled-network behavior, or a floating-point
trajectory enclosure.

## One frozen numerical observation

The protocol was frozen before proof execution or integration. Initial state
is `[.018,0]`; the single run uses T=400, DOP853, rtol 1e-10, atol 1e-12,
max_step .05, and an RHS budget of 150,000. All detected zero crossings are
recorded in both directions. No minimum count was required, and the horizon
was not extended.

Protocol SHA-256:
`5dccb70b6293ed487df047ad1ea960f4656b534b1246825cea04d0bb15ba6c10`.
Wrapper SHA-256:
`db80f5c1d2b515589883f6fe004b47b8f324df7f354b12989de97c845fc71ec0`.

| Crossing | Downward: entering default-side branch | Upward: entering recovery-side branch |
|---|---:|---:|
| 1 | 0.0917450789 | 32.7426785929 |
| 2 | 121.4953590143 | 137.7267085692 |
| 3 | 224.5651553490 | 240.7965049038 |
| 4 | 327.6349516843 | 343.8663012394 |

The final two upward return intervals were approximately
`103.0697963345` and `103.0697963356`. Their agreement is a finite numerical
observation, not an exact period or stability certificate. The minimum
absolute detected crossing velocity was approximately 0.03349572192.

The sampled x range was `[-0.9043666203,0.2044864300]`; the minimum sampled q
was 0.38348266298. Guard activation occurred at about 58.19% of retained samples,
so it remains a material part of the changed dynamics. Sample extrema do not
replace continuous-time bounds. The equilibrium field was numerically zero;
its trace and determinant agreed with the exact formulas to about 1.11e-16
and 1.04e-17, respectively.

The solver used 109,790 RHS evaluations; event/final diagnostics brought the
total to 109,799. Solver wall time was about 2.78 seconds, and total validation
about 2.87 seconds on the local CPU. No speed or energy advantage was measured.

## Interpretation and files

The downward/upward labels describe a **neural continuation** across the
financial contact. The state is not reset, and this construction does not
model absorbing liquidation followed by a firm's financial resurrection.
The event detector observes the continuous flow without changing it.

Only margin/channel values vary here; a boundary-only output is constant.
There is no claim of biological realism, network superiority, task learning,
or replacement of BP. The parent analytic derivative implementation is
inherited; no finite-BP experiment was rerun for this variant. Event-time
gradients and long-horizon conditioning are not certified by this run.

`model.py` defines the wrapper; `protocol.json` binds all relevant sources;
`proof.py`/`proof.json` contain exact sign checks; `validate.py`/`RESULTS.json`
retain the single run and every detected crossing. All 4001 state/channel/clock
samples are retained in `raw_trajectory.json.gz`, with compressed and
uncompressed SHA-256 values recorded in RESULTS. Gzip uses mtime 0. For example,
`json.load(gzip.open('raw_trajectory.json.gz','rt'))` reads the raw record.

No new figure is needed, and no old frozen source or observation was modified.
The runners refuse to overwrite their outputs. A fresh reproduction must use
a copied workspace with the bound parent dependencies and preserve the
original protocol and results.
