# Which threshold mechanism did the selected models actually learn?

The constructed scalar example has two linearly stable outer equilibria and
an unstable middle equilibrium, at risk gain 14.5. This does **not** imply
that the task-trained models use that stationary switching mechanism. The
following calculation inspects the six already selected QVI models, without
changing weights, selecting another checkpoint or reading any official test
input.

## 1. The precise continuation being examined

Take the stored float32 `raw_gains` and self-link weights as exact real
parameters, apply the real softplus map to the former, and keep the exact
canonical decimal contract constants. The dynamics in this note are the
natural **half-line** model with its complete regenerative stationary law.
The forty-cell finite upper-escape chain has a different infinite-time limit;
neither an invariant law for that chain nor FP32 transient stability is
claimed here.

At a fixed boundary \(b\), write the complete active-plus-age stationary
observations as \(m_C(b),m_R(b)\), as derived in
[the stationary analysis](STATIONARY_AND_DYNAMIC_RESPONSE.md). With positive
gains \(g_C,g_R\), self-link \(\ell\), span \(s=.4\), lower endpoint
\(l=-.45\), and \(u=(b-l)/s\), the external constant drive required to
hold that boundary is

\[
 d(b)=\log\frac{u}{1-u}+g_Cm_C(b)-g_Rm_R(b)-\ell(2u-1).
\]

Its derivative is

\[
 d'(b)=\frac1{s u(1-u)}+g_Cm_C'(b)-g_Rm_R'(b)-\frac{2\ell}s. \tag{1}
\]

Bias, constant input projection and fixed presynaptic boundaries enter only
as an additive constant on the other side of this equilibrium equation.
Thus a positive lower bound on (1) proves uniqueness for **every** constant
drive, not only a particular chosen bias. Because the observation fields
remain finite on the closed boundary corridor while the logit diverges at
its endpoints, the drive curve maps the open corridor onto all of
\(\mathbb R\).

## 2. Independent differentiated stationary formulas

Put \(g=a-b\), \(v=-\mu>0\), \(D=\sigma^2/2\),
\(\delta=e^{-r\tau}\), and let \(\kappa>0\) solve
\(D\kappa^2+v\kappa=r\). Let

\[
 H=e^{-\kappa g},\quad \psi=2H-H^2,\quad
 A=\frac{1-\delta}{1-\delta\psi},\quad
 B_\lambda=\frac{1-e^{-\lambda g}}{D\lambda^2+v\lambda},\quad
 c=\tau+g/v.
\]

The cycle Call numerator, before dividing by the fixed normalization
\(S=C(2)\), is

\[
 N_C=\frac q{r\kappa}\left[
 \kappa\left(\frac{g^2}{2v}+\frac{Dg}{v^2}\right)+B_\kappa-\frac gv
 \right]+U_a\frac{1-\delta}r-I\tau,
\]

where \(I=q(b+D\kappa/r)/r\),
\(U_a=I+q(\kappa g+H-1)/(r\kappa)\). Direct differentiation gives

\[
 N_C'=-\frac q{r\kappa}\left[
 \kappa\left(\frac gv+\frac D{v^2}\right)
 +\frac H{D\kappa+v}-\frac1v\right]
 +\frac qr\left[\frac{H(1-\delta)}r-\tau\right].
\]

For Risk, put \(J=2B_\kappa-B_{2\kappa}+\psi(1-\delta)/r\). Then

\[
 \psi'=2\kappa H(1-H),\quad
 A'=\frac{(1-\delta)\delta\psi'}{(1-\delta\psi)^2},
\]

\[
 J'=-\frac{2H}{D\kappa+v}+\frac{H^2}{2D\kappa+v}
      +\frac{\psi'(1-\delta)}r,\qquad
 N_R=AJ,\quad N_R'=A'J+AJ'.
\]

Consequently

\[
 m_C'=\frac{N_C'c+N_C/v}{Sc^2},\qquad
 m_R'=\frac{N_R'c+N_R/v}{c^2}. \tag{2}
\]

These expressions keep all refractory ages and every renewal through the
stationary normalization. They do not differentiate a two-moment surrogate.
They agree with the independent complex-step stationary implementation to
\(3.56\times10^{-15}\) on 101 check points. That point check is an algebra
qualification, not the global proof.

## 3. Whole-corridor outward interval result

[qualify_trained_regime.py](qualify_trained_regime.py) evaluates (1)–(2) with
60-decimal-digit outward interval arithmetic. The stored binary float
parameters are inserted through exact integer ratios. It covers 256
contiguous interior intervals and two endpoint strips of width .001. On
either endpoint strip the positive inverse-logit term is bounded below by
1000; no singular endpoint is inserted into a floating-point division.
All acceptance comparisons use interval endpoints, not rounded display
numbers. Full values, model/archive identities and witnesses are in
[TRAINED_REGIME_RESULTS.json](TRAINED_REGIME_RESULTS.json).

| Selected model | Certified increasing cells / 8 | Negative derivative witnesses / 8 |
|---|---:|---:|
| QVI, seed271 | 3 | 5 |
| QVI, seed577 | 3 | 5 |
| QVI, seed911 | 2 | 6 |
| Anchored QVI, seed271 | 8 | 0 |
| Anchored QVI, seed577 | 8 | 0 |
| Anchored QVI, seed911 | 8 | 0 |

All **24 anchored cells** are strictly increasing on the entire open
corridor; the smallest proved derivative lower bound is greater than
**.63798**. Therefore every anchored cell has a unique stationary boundary
for each constant external drive.

The implemented connection graph has independent lower cells with
self-links, followed by upper cells receiving only lower boundaries and
their own self-links. Applying the preceding uniqueness argument first to
the lower layer and then to the upper layer proves a unique stationary
boundary vector, and hence a unique normalized complete stationary law,
for each constant input to each of the three anchored networks. This is a
stationary uniqueness statement, not a contraction or stability theorem.

The 16 raw-model negative witnesses are strict outward interval checks at
explicit interior points. Since the derivative is positive near both
endpoints, each such scalar drive curve is nonmonotone. Continuity gives
constant drive values with at least three stationary solutions. This does
not assert simple nondegenerate folds, actual training-input occupancy of
the multivalued interval, or stability of those solutions.

There is a further controlled mathematical comparison: hold the learned
Call/Risk gains fixed and set only the self-link \(\ell\) to zero. All
**48** selected-model cells then have strictly increasing drive curves,
with a common proved derivative lower bound greater than **8.3525**.
Thus the learned local pricing gains alone are insufficient to generate
the raw models' static multiplicity. The self-link supplies the extra
positive feedback in this test. This counterfactual is an algebraic
mechanism analysis; no modified model was evaluated on task labels.

## 4. What this changes in the empirical interpretation

The exact half-line continuations of the strongest development models in
the current campaign do not retain the canonical example's **static
multistability**. Together with the
matched anchored pricing control (91.6388% versus91.6165%), this prevents
attributing the main task gain to that particular financial-feedback
phase transition. It does not disprove useful transient effects, future
tasks where switching helps, or the general free-boundary construction.

The complete probability law still absorbs boundary flux, waits, and
resets. Stationary uniqueness does not mean that spiking events vanished,
nor does it exclude delay-induced oscillations or other dynamic behavior.
This result likewise does not prove that an arbitrary eight-cell network
is stable: the uniqueness extension above uses this exact triangular
connection graph and fixed constant drives.

An independent in-session review checked the complete age terms, quotient
derivatives, exact dyadic parameter insertion, endpoint strips and triangular
connection argument. This is an internal mathematical review, not external
peer review. The raw-model negative witnesses do not certify the particular
observed task trajectory to enter a multistable regime.

Run from this directory with Python, NumPy and mpmath:

```bash
python qualify_trained_regime.py
```

The default path reads the published sibling `experiments` archives and
checks the selected model hashes before doing any calculation. An alternate
artifact location can be supplied by `--experiment-root`. The full executed
calculation took about .56 seconds in this environment; no cloud training
or official test data were used.
