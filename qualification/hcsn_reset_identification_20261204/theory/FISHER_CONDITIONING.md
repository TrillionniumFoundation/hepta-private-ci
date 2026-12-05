# Reset support collision: information cost beyond optimization time

This note derives a conditioning result for the fixed-support latent reset experiment. Its computation is population quadrature, not a simulation, model-training result, or interval-arithmetic proof.

## Observation model and Fisher information

The post-reset active process is X_t=r−v t+sigma B_t, with known v>0 and sigma>0. Its event density is

\[
f_r(t)=\frac r{\sigma\sqrt{2\pi t^3}}
\exp\left[-\frac{(r-vt)^2}{2\sigma^2t}\right].
\]

The observation consists of the exact event time when it precedes a known administrative clock C, or a censor mark at C. Let a_r(o) denote the density on this mixed continuous/discrete observation space: f_r(t) on (0,C) and S_r(C) at the censor atom. For reset supports r_j and simplex weights w_j, p_w(o)=sum_j w_j a_{r_j}(o).

Let Q have orthonormal columns spanning the simplex tangent space. The information per observation is

\[
I_{\rm time}(w)
=\int_0^C\frac{Q^Tf(t)f(t)^TQ}{w^Tf(t)}\,dt
+\frac{Q^TS(C)S(C)^TQ}{w^TS(C)}.
\]

If the event time is discarded and only the 0/1 hit indicator remains, the information is

\[
I_{\rm binary}(w)
=\frac{Q^TF(C)F(C)^TQ}
{(w^TF(C))(1-w^TF(C))}.
\]

For three reset supports this has rank at most one. The full-time score projects conditionally onto the binary observation score; the conditional variance identity gives I_time−I_binary positive semidefinite. No optimization method can restore the discarded score direction from this single-clock binary data alone.

## Support collision theorem

Take supports r0−delta, r0, r0+delta, with r0>0, 0<delta<r0, and interior weights (1/4,1/2,1/4). Fix C>0, v>0 and sigma>0 independently of delta; all are known to the fitter. The administrative clock is noninformative and the refractory shift, if present, is known. Write a=a_r0 and a',a'' for derivatives with respect to r, including derivatives of the censor atom. Define

\[
A=\int\frac{(a')^2}{a}\,do,\quad
B=\int\frac{(a'')^2}{a}\,do,\quad
D=\int\frac{a'a''}{a}\,do.
\]

For the orthonormal mean and curvature contrasts

\[
q_m=(-1,0,1)/\sqrt2,\qquad
q_c=(1,-2,1)/\sqrt6,
\]

Taylor expansion yields

\[
q_m^Ta=\sqrt2\,\delta a'+O(\delta^3),\qquad
q_c^Ta=\delta^2a''/\sqrt6+O(\delta^4),
\]

while p_w=a+delta² a''/4+O(delta⁴). Consequently, in this contrast basis,

\[
I(\delta)=
\begin{pmatrix}
2A\delta^2+O(\delta^4)&D\delta^3/\sqrt3+O(\delta^5)\\
D\delta^3/\sqrt3+O(\delta^5)&B\delta^4/6+O(\delta^6)
\end{pmatrix}.
\]

It follows that

\[
\lambda_{\max}(I)=2A\delta^2+O(\delta^4),\qquad
\lambda_{\min}(I)=\frac16\left(B-\frac{D^2}{A}\right)\delta^4+O(\delta^6).
\]

The density ratios a'/a and a''/a on the event interval are, respectively, a nonconstant affine and a genuinely quadratic polynomial in 1/t:

\[
\frac{f_r'}{f_r}=\frac1r-\frac{r-vt}{\sigma^2t},\quad
\frac{f_r''}{f_r}=
\left(\frac1r-\frac{r-vt}{\sigma^2t}\right)^2
-\frac1{r^2}-\frac1{\sigma^2t}.
\]

They cannot be proportional on (0,C), so strict Cauchy–Schwarz gives A>0 and B−D²/A>0. All required local derivative integrals are finite: near zero the first-passage density supplies exponential decay in 1/t, and the censor atom has positive probability at finite C. Thus the least informative direction decays at order delta⁴ and the Fisher condition number grows at order delta⁻².

Under the usual regular interior, local asymptotic estimation conditions, the variance lower bound in that direction scales as 1/(n delta⁴). Maintaining fixed local precision as reset supports merge requires sample size of order delta⁻⁴. This is an information requirement, not a guarantee of an estimator's achieved error or a finite-sample minimax theorem. It applies to BP and analytic inference alike.

## Independently computed values

The implementation uses the displayed event density and SciPy's inverse-Gaussian survival, separately from the experiment kernel implementation. It never calls the fit code. C below is active time; the known refractory duration .05 would be added to obtain a wall-clock deadline. These fixed-clock population examples are a separate mathematical diagnostic from the primary CUDA fitting panels, whose censor clocks are uniform and whose refractory duration is .12.

For supports [.25,.65,1.3], weights [.25,.5,.25], sigma=.6:

| v | C | Event probability | Full-time information eigenvalues | Binary information eigenvalues |
|---:|---:|---:|---|---|
| .8 | 1.2 | .7441343 | .4443975, 1.9167049 | approximately 0, .8921695 |
| 1.4 | .7 | .7448762 | .6307382, 2.2129506 | 0, 1.2159352 |

For r0=.65, v=.8, C=1.2:

| delta | Smallest full-time information eigenvalue | Condition number |
|---:|---:|---:|
| .4 | .23231236 | 7.5456 |
| .2 | .03200024 | 17.5632 |
| .1 | .00327346 | 47.5085 |
| .05 | .0002566610 | 156.5551 |
| .025 | .00001731981 | 585.3376 |
| .0125 | .000001105902 | 2297.2218 |
| .00625 | .00000006950170 | 9143.7439 |

The predicted limiting coefficients are lambda_max/delta² → 16.2722006731 and lambda_min/delta⁴ → 45.6333245372. The observed local exponents of the smallest eigenvalue approach four: the last two are 3.96913 and 3.99203. These numerical integrations verify the implementation's consistency with the proof; they do not supply rigorous rounding enclosures.

Reproduction: `OPENBLAS_NUM_THREADS=1 python fisher_diagnostics.py`. The complete matrices, quadrature error estimates, deterministic source SHA256 and assumptions are in `fisher_diagnostics.json`.
