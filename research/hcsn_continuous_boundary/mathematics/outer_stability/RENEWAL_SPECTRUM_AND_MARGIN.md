# Exact renewal poles and an explicit exponential margin for the boundary transfer

## 1. Result and precise scope

For the canonical half-line model, the mass-normalized renewal flow response has no pole in \(\Re s>-2\). Its nonzero renewal poles have an explicit formula. The previously certified scalar boundary loop can therefore be certified on a slightly larger half-plane: for each of the two stationary boundary brackets in [WHOLE_RHP_SMALL_GAIN.md](WHOLE_RHP_SMALL_GAIN.md),

\[
 \sup_{\Re s\geq-.05}|B(s)|<.8. \tag{1}
\]

This excludes boundary-characteristic zeros on \(\Re s\geq-.05\) and gives the causal boundary input/output estimate

\[
 \|e^{.05t}z\|_{L^2(0,\infty)}
 \leq\frac{100}{29}\|e^{.05t}f\|_{L^2(0,\infty)}, \tag{2}
\]

for additive boundary forcing \(f\), zero initial perturbation history, and the linearized stationary system. It is a quantitative boundary transfer statement. It does not by itself show that arbitrary initial full-law perturbations produce forcing in this weighted space, prove a norm bound for the full-law state semigroup, or establish nonlinear stability.

The source is [shifted_margin.py](shifted_margin.py); [SHIFTED_MARGIN_RESULTS.json](SHIFTED_MARGIN_RESULTS.json) retains every accepted interval and all tail constants. This proof supplements the original right-half-plane certificate without changing its source or result files.

## 2. Every nonzero renewal pole can be written explicitly

Write \(v=-\mu>0\), \(D=\sigma^2/2>0\), reset gap \(g=a-b>0\), and delay \(\tau>0\). On the slit plane

\[
 \Omega=\mathbb C\setminus(-\infty,-v^2/(4D)],\qquad
 \kappa_s=\frac{\sqrt{v^2+4Ds}-v}{2D},
\]

take the square root with positive real part. Thus \(\Re\kappa_s>-v/(2D)\) and \(s=D\kappa_s^2+v\kappa_s\). The full-renewal flow response per boundary displacement is

\[
 J(s)=\frac{j\kappa_s}{1-e^{-\tau s-g\kappa_s}},\qquad
 j=\frac1{\tau+g/v}. \tag{3}
\]

The renewal denominator vanishes precisely when

\[
 \tau s+g\kappa_s=2\pi i k,\quad k\in\mathbb Z,
\]

or equivalently

\[
 \tau D\kappa_s^2+(\tau v+g)\kappa_s-2\pi i k=0. \tag{4}
\]

Let \(A=g+\tau v\), \(B_k=8\pi k\tau D\). The two algebraic roots of (4) are

\[
 \kappa_{k,\pm}=\frac{-A\pm\sqrt{A^2+iB_k}}{2\tau D}.
\]

For \(k\ne0\), the principal square root has real part strictly greater than \(A\). The minus root has real part below \(-A/(\tau D)<-v/D\), hence cannot equal the principal \(\kappa_s\). The plus root has positive real part and is admissible. Indeed \(v+2D\kappa_{k,+}\) has positive real part and its square equals \(v^2+4Ds_k\), where

\[
 s_k=\frac{2\pi i k-g\kappa_{k,+}}\tau. \tag{5}
\]

This verifies the branch choice rather than merely solving a squared equation. The sign of \(\Im s_k\) is that of \(k\): the imaginary part of (4) gives \((2\tau D\Re\kappa+A)\Im\kappa=2\pi k\), so \(2\pi k-g\Im\kappa=(2\tau D\Re\kappa+\tau v)\Im\kappa\). Thus these points lie off the negative-real branch cut.

For \(k=0\), the admissible root is \(\kappa=0,s=0\). This is the conservation zero mode; the numerator of (3) cancels it and

\[
 J(0)=j^2/v.
\]

All \(s_k\), \(k\ne0\), are simple genuine poles of \(J\): the numerator is nonzero and the derivative of the exponent is

\[
 \tau+\frac{g}{v+2D\kappa_s},
\]

whose real part exceeds \(\tau\) at these poles. Equations (4)–(5) exhaust the zeros of the denominator on \(\Omega\).

Set

\[
 R_k=\sqrt{A^4+B_k^2},\qquad
 u_k=\sqrt{(R_k+A^2)/2}.
\]

Then a stable expression for the pole coordinates is

\[
 \Re\kappa_{k,+}
 =\frac{B_k^2}{4\tau D(u_k+A)(R_k+A^2)},\quad
 \Re s_k=-\frac g\tau\Re\kappa_{k,+},\quad
 \Im s_k=\frac{2\pi k}\tau\left(1-\frac g{u_k}\right). \tag{6}
\]

Since \(u_k\) increases strictly with \(|k|\), the rightmost nonzero poles for fixed gap are the pair \(s_{\pm1}\).

## 3. Uniform analytic strip over the entire canonical boundary corridor

For \(v=.5,D=.03125,\tau=.1\) and \(b\in[-.45,-.05]\), the gap satisfies \(g\in[.25,.65]\). It remains to determine which gap gives the least negative \(\Re s_1\).

For \(k=1\), put \(c=\tau v\), \(A=g+c\), \(R=\sqrt{A^4+B_1^2}\), \(u=\sqrt{(R+A^2)/2}\), and \(d=u-A>0\). Direct differentiation gives

\[
 u'=Au/R,\qquad
 d'=-d(2u+A)/R,\qquad
 (gd)'=d\left[1-\frac{g(2u+A)}R\right]. \tag{7}
\]

Using \(u\geq A\), \(A\geq A_{\min}=.30\), and \(g/A=1-c/A\),

\[
 \frac{g(2u+A)}R
 \geq\frac{3(1-c/A_{\min})}
 {\sqrt{1+(B_1/A_{\min}^2)^2}}>1.88362>1. \tag{8}
\]

The final strict comparison is performed with outward interval arithmetic, including \(\pi\), in `corridor_renewal_strip`. Hence \(g(u-A)\), and therefore \(-\Re s_1\), decreases throughout this gap interval. Its minimum occurs at \(g=.65\), where the outward enclosure gives

\[
 s_1\approx-2.31939548557+4.67328171372i.
\]

Every nonzero renewal pole consequently lies strictly to the left of −2.31939, whereas the Brownian branch cut starts at \(-v^2/(4D)=-2\). The normalized flow response is holomorphic on \(\Re s>-2\).

At the two specific outer stationary branches, the closest renewal poles are approximately

\[
 -3.10919028696\pm5.58697477041i,
 \qquad -8.50241570071\pm12.59304760044i.
\]

These are poles of the uncontrolled renewal factor, not the roots of the closed boundary feedback characteristic. The observation responses remain holomorphic on the same strip. In their divided forms, the only further denominators are \(D\kappa_s+v\) and \(D(\kappa_s+\lambda)+v\), with \(\lambda=k,2k>0\); their real parts exceed \(v/2\) and \(v/2+D\lambda\). Apparent zero-frequency and positive-resonance divisions are removable entire divided differences, including \(\tau E_1(s\tau)\) and \(e^{-r\tau}\tau E_1((s-r)\tau)\) for the age terms.

## 4. Shifted half-plane tail bound

Set \(\epsilon=.05\), \(W=100\), and consider \(\Re s\geq-\epsilon\), \(|s|=R_s\geq W\). For fixed \(R_s\),

\[
 \Re\sqrt{v^2+4Ds}=
 \sqrt{\frac{\sqrt{v^4+8v^2D\Re s+16D^2R_s^2}
                       +v^2+4D\Re s}{2}}
\]

is increasing in \(\Re s\), and its minimum at \(\Re s=-\epsilon\) is increasing in \(R_s\). Therefore

\[
 a_* =\frac1{2D}\left[
 \sqrt{\frac{\sqrt{v^4-8v^2D\epsilon+16D^2W^2}
                       +v^2-4D\epsilon}{2}}-v\right]
 \leq\Re\kappa_s.
\]

Write \(H_*=e^{-ga_*}\), \(E=e^{\epsilon\tau}\), \(d_*=1-EH_*\), and \(A_J=j/(\sqrt D\,d_*)\). The outward result has \(d_*>0\). The principal-root identity yields, throughout its slit plane,

\[
 |D\kappa_s+v|^2-D^2|\kappa_s|^2
   =v^2+2Dv\Re\kappa_s>0.
\]

Consequently \(|\kappa_s|\leq\sqrt{R_s/D}\), \(|\kappa_s/s|\leq(DR_s)^{-1/2}\), and \(|J(s)|\leq A_J\sqrt{R_s}\) as before, now with the shifted denominator. The delayed birth factor satisfies \(|e^{-s\tau}|\leq E\).

To obtain the shifted counterparts of equations (14)–(20) in [the original tail proof](WHOLE_RHP_SMALL_GAIN.md), make the following explicit substitutions:

1. Use this new \(H_*\) and \(A_J\).
2. In each **active reset** contribution to \(C_1,C_y,C_\lambda\), replace \(A_J\) by \(EA_J\). This comes from the delayed release factor in \(T_f\).
3. In the **age-flow** terms, replace \(1+\delta\) by \(E+\delta\), and the coefficient 2 multiplying the age-mass intervention term by \(1+E\). Keep the factor \(A_J\) itself there: those age integrals already contain their delay bounds.
4. Keep \(\rho_\lambda=W/(W-c_\lambda)\) and \(\rho_r=W/(W-r)\). They follow from the reverse triangle inequality and still apply throughout this shifted tail.

Direct observation terms remain unchanged, with absolute values used in their bounds. Finally, since \(\epsilon<\alpha/2\),

\[
 |s+\alpha|^2=|s|^2+2\alpha\Re s+\alpha^2
             \geq |s|^2+\alpha^2-2\alpha\epsilon>|s|^2.
\]

Thus the same final division by \(W\) is valid. The outward upper bounds over the **entire shifted tail** are .0312029258771 and .0321120485357 for the two respective branch brackets. The source keeps each contribution separately in the result JSON.

## 5. Complete shifted-line cover and maximum modulus

For \(s=-\epsilon+i\omega\), the interval square root is computed using the same real-square-root construction as before, with \(A=v^2-4D\epsilon>0\), \(Q=4D\omega\). All coefficients and entire divided differences use the original outward arithmetic and explicit Taylor remainders. The two complete interval covers of \(0\leq\omega\leq101\) have:

| Stationary bracket | Accepted intervals | Largest displayed upper enclosure |
|---|---:|---:|
| I1 | 250 | .7989245147297004 |
| I2 | 183 | .7977008084483238 |

Every acceptance test is strict against the exact interval threshold .8. All 433 accepted intervals, including endpoints and depths, are retained. Conjugacy covers negative frequencies.

The loop \(B\) is holomorphic throughout a neighborhood of \(\Re s\geq-.05\): the renewal strip is wider, and the controller pole −1.5 is outside. Apply maximum modulus to the right half-disc centered at −.05 with radius 101. Its vertical boundary is covered above. Every point on its semicircle satisfies \(|s|\geq100.95>100\), so the analytical tail covers the curved boundary and the exterior of this half-disc. This proves (1) on the whole shifted half-plane; it does not infer it from a finite frequency scan.

The characteristic is \((s+\alpha)(1-B(s))\). Since neither factor vanishes there, it has no zero with real part at least −.05. Its transfer satisfies

\[
 |H(s)|=\left|\frac1{(s+\alpha)(1-B(s))}\right|
 \leq\frac1{(\alpha-\epsilon)(1-.8)}=\frac{100}{29}.
\]

Applying the causal Hardy-space/Plancherel input-output identity after the exponential change \(\widetilde z=e^{\epsilon t}z\), \(\widetilde f=e^{\epsilon t}f\), gives (2). This says exponentially weighted **boundary energy** is bounded for admissible forcing and zero perturbation history. It does not turn that result into an unproved pointwise decay statement for arbitrary initial active tails or refractory measures.
