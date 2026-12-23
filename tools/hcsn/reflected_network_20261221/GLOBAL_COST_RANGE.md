# Global compatible-cost range for a fixed reflecting wall

This extends the stationary family and its strictly negative cost derivative in
[BOUNDARY_COST_SENSITIVITY.md](BOUNDARY_COST_SENSITIVITY.md). The physical upper
wall and reset point remain fixed. No numerical experiment, trained model or
fixed-L implementation is changed.

## 1. Statement

Fix real `H` and `R<H`, `D>0`, `r>0`, `Q>0`, `tau>0`, and real drift `mu`.
Write `delta=exp(-r*tau)`. For every `b<R`, set `L=H-b` and use the exact Call
field `C(y;L)` of the reflected stationary model. Define

\[
I_H(b)=\frac{Qb+D C_{yy}(0;H-b)}{r},\qquad
K_H(b)=\delta\{I_H(b)+C(R-b;H-b)\}-I_H(b).
\tag{1}
\]

Let `I_H(R)` denote the continuous endpoint value in (1), with positive interval
length `H-R`. Put

\[
K_{\min}=(\delta-1)I_H(R).
\tag{2}
\]

Then `K_H` is a smooth strictly decreasing bijection

\[
\boxed{\quad K_H:(-\infty,R)\longrightarrow(K_{\min},\infty).\quad}
\tag{3}
\]

Consequently the positive costs represented by this stationary threshold family
are exactly `(0,infinity) intersect (K_min,infinity)`. Each such cost has a unique
compatible threshold below reset and carries the positive-cost optimal-control
interpretation proved in [STATIONARY_VERIFICATION.md](STATIONARY_VERIFICATION.md).
The endpoint `b=R` is not included in this statement.

In particular, if `I_H(R)>=0`, every positive cost has one compatible threshold.
A simple sufficient condition is `R>=0`: strict positivity of
`C_yy(0;H-R)` gives `I_H(R)>0` even when `R=0`.

## 2. Monotonicity and the endpoint at reset

The previous shape-derivative result gives, at each finite `b<R`,

\[
K_H'(b)=-a_H(b)\{1-\delta h_b(R)\}<0,
\qquad
a_H(b)=-\frac{V_b''(b+)}{h_b'(b)}>0.
\tag{4}
\]

Here `h_b` is the discounted hitting transform for the diffusion reflected at
`H` and stopped at `b`, and `V_b=I_H(b)+C(x-b;H-b)` above the threshold. Both
`a_H` and the exact fields are smooth for positive interval length.

As `b` increases to `R`, the interval length tends to `H-R>0`, while the reset
distance `R-b` tends to zero. Since `C(0;L)=0`, continuity yields

\[
\lim_{b\uparrow R}K_H(b)=(\delta-1)I_H(R)=K_{\min}.
\tag{5}
\]

Also `h_b(R)->1`, and `a_H(b)` has a finite strictly positive limit `a_H(R)`.
Thus

\[
\lim_{b\uparrow R}K_H'(b)=-a_H(R)(1-\delta)<0.
\tag{6}
\]

This one-sided limit does not assert that the endpoint policy has been included
in the admissible threshold theorem. It supplies the range limit and shows that
the interior inverse does not become singular on approach to this endpoint.

## 3. The limit as the threshold tends to minus infinity

Put

\[
k_\pm=\frac{-\mu\pm\sqrt{\mu^2+4Dr}}{2D},\qquad k_+>0>k_-.
\]

For `L>0` define

\[
A_+(L)=\frac{1-e^{k_-L}}{e^{k_+L}-e^{k_-L}},\qquad A_-=1-A_+.
\]

The field and its boundary curvature are

\[
C(y;L)=\frac Qr\left[
y-A_+\frac{e^{k_+y}-1}{k_+}
-A_-\frac{e^{k_-y}-1}{k_-}\right],
\]

\[
C_{yy}(0;L)=-\frac Qr(A_+k_++A_-k_-).
\tag{7}
\]

When `b` tends to minus infinity, `L=H-b` tends to infinity. For each fixed
physical `x<=H`, with `y=x-b`,

\[
A_+\to0,\quad A_-\to1,\quad
A_+e^{k_+y}\to e^{k_+(x-H)},\quad
A_-e^{k_-y}\to0.
\tag{8}
\]

For example,
`A_+ exp(k_+ y) = exp(k_+(x-H)) (1-exp(k_-L)) /
(1-exp((k_--k_+)L))`, which proves the third limit without subtracting two
divergent exponentials.

Equations (7)-(8) imply

\[
I_H(b)=\frac{Qb}{r}-\frac{DQk_-}{r^2}+o(1),
\tag{9}
\]

\[
V_b(x)\longrightarrow
U(x):=\frac{Qx}{r}+\frac{Q\mu}{r^2}
-\frac{Q}{r k_+}e^{k_+(x-H)}.
\tag{10}
\]

The constant term uses
`1/k_- - D*k_-/r = mu/r`, a rearrangement of
`D*k_-^2+mu*k_-=r`. As a separate check, direct differentiation of (10) gives
`(r-L_generator)U=Qx` and `U'(H)=0`. These are the uncontrolled reflected
resolvent equation and upper boundary condition.

At the fixed reset point, (1), (9) and (10) give

\[
K_H(b)=-\frac Qr b+\frac{DQk_-}{r^2}+\delta U(R)+o(1)
\longrightarrow+\infty.
\tag{11}
\]

Together with continuity, strict monotonicity and (5), this proves (3).

## 4. The inverse and its large-cost behavior

The inverse function theorem applies everywhere in the open range because of
(4). It gives

\[
\frac{db}{dK}=-\frac1{a_H(b)\{1-\delta h_b(R)\}}.
\tag{12}
\]

Equation (11) also gives the explicit asymptotic inverse

\[
b(K)=-\frac rQ K+\frac{Dk_-}{r}
+\frac{r\delta}{Q}U(R)+o(1),\qquad K\to\infty.
\tag{13}
\]

For completeness, the exact hitting solution satisfies
`h_b(R)->0` and `h_b'(b)->k_-` as `b->-infinity`. Equation (7) gives
`V_b''(b+)->-Q*k_-/r`; hence `a_H(b)->Q/r`, and (12) yields

\[
\lim_{K\to\infty}\frac{db}{dK}=-\frac rQ.
\tag{14}
\]

This derivative limit follows from the explicit derivative formula, not by
differentiating an unspecified `o(1)` remainder in (13).

## 5. Neural parameterization consequence

For a fixed-wall model with `R>=0`, a positive learned intervention cost has a
unique stationary compatible boundary. The boundary can be obtained by a
one-dimensional monotone solve of the closed-form function (1), and its exact
implicit derivative is (12). Existence of this inverse does not make `b(K)` an
elementary closed-form expression or remove the cost of solving for it.

A compact cost interval inside the range keeps the threshold inside a compact
interval below reset. The quantitative derivative bounds in the preceding
document then apply. This is a possible fixed-wall parameterization for a
future neural implementation. The current native network has fixed interval
length `L`, not fixed physical wall `H`; its field normalization and grid
derivatives must be changed consistently before this parameterization is used.
No training-speed or coupled-network optimality conclusion follows from (3).
