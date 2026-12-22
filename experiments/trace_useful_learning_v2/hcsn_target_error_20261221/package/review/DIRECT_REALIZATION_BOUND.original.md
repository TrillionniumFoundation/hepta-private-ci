# Fixed-head descent under imperfect free realization

This is an exact finite-dimensional statement about a fixed affine readout and
cross-entropy. It supplements [DIRECT_METHOD.md](DIRECT_METHOD.md); it changes
no frozen controller, solver, protocol or native implementation. No model or
experiment is run here. Its quantities can later be computed from the saved
baseline, target and candidate features/logits without a new forward.

## 1. Objects and the positive target budget

Let the feature dimension be eight and the class count be ten. The proof also
holds in other finite dimensions. Fix \(W\in\mathbb R^{8\times10}\), head bias
\(c\), true label \(y\), and

\[
l(f)=W^Tf+c,\quad L(f)=\log\sum_j e^{l_j(f)}-l_y(f),\quad
p_0=\operatorname{softmax}(l(f_0)),\quad A=WW^T.
\]

The Direct target direction and its whole-vector cap are

\[
d=(A+I)^{-1}W(e_y-p_0),\qquad
a=\min\{1,.02/\|d\|_\infty\},\quad t=a\beta\in[0,1],
\tag{1}
\]

with \(a=1\) when \(d=0\). The same reachable \(\beta\) multiplies all eight
coordinates of one example. Put

\[
f_t=f_0+td,\quad p_t=\operatorname{softmax}(l(f_t)),\quad
B_t=t\left[(1-t/4)\|W^Td\|_2^2+\|d\|_2^2\right].
\tag{2}
\]

**Proposition 1.** \(L(f_t)-L(f_0)\le-B_t\). If \(t>0\) and \(d\ne0\),
then \(B_t>0\).

**Proof.** The logit Hessian is \(S(p)=\operatorname{diag}(p)-pp^T\).
It is positive semidefinite. Each absolute row sum is
\(2p_i(1-p_i)\le1/2\), so its largest eigenvalue is at most \(1/2\).
Consequently \(0\preceq\nabla^2L\preceq A/2\) everywhere. Also
\(\nabla L(f_0)=-W(e_y-p_0)=-(A+I)d\).
Taylor's integral remainder gives

\[
L(f_0+td)-L(f_0)
\le-t(\|W^Td\|^2+\|d\|^2)+t^2\|W^Td\|^2/4=-B_t.
\]

No strong convexity of the loss is assumed. \(A\) may be singular. The identity
matrix in the direction solve is not a regularizer added to the actual loss;
the \(\|d\|^2\) term follows from that solve's alignment with the loss gradient.

In the registered comparison, a coefficient probe uses a separate signed
\(\tau\) and a shared coefficient-direction cap. Neither of these is \(t\).
There is no identity saying that coefficient interpolation interpolates
features. All candidate probes may be compared with the same original target
\(f_t\), by measuring their actual realization errors.

## 2. Exact error decomposition and two useful upper bounds

For any actual free-network feature vector, define

\[
e=f_{\rm free}-f_t,\qquad z=W^Te,
\quad q_t=p_t-e_y,\quad g_t=Wq_t,\quad
\omega(z)=\max_j z_j-\min_j z_j.
\tag{3}
\]

**Proposition 2.** With \(p_{\rm free}=\operatorname{softmax}(l(f_{\rm free}))\),

\[
L(f_{\rm free})-L(f_0)
=[L(f_t)-L(f_0)]+q_t^Tz+
 D_{\rm KL}(p_t\,\|\,p_{\rm free}).
\tag{4}
\]

Moreover,

\[
0\le D_{\rm KL}(p_t\,\|\,p_{\rm free})
\le\frac{\omega(z)^2}{8}
\le\frac{\|Pz\|_2^2}{4},
\quad P=I-\mathbf1\mathbf1^T/10.
\tag{5}
\]

**Proof.** Since the head is fixed,

\[
L(f_t+e)-L(f_t)=\log\sum_j p_{t,j}e^{z_j}-z_y.
\tag{6}
\]

Subtract \(q_t^Tz\); the remainder is
\(\log\sum_jp_{t,j}e^{z_j}-p_t^Tz\), exactly the KL in (4).
For \(F(s)=\log\sum_jp_{t,j}e^{s z_j}-s p_t^Tz\),
\(F(0)=F'(0)=0\) and \(F''(s)\) is the variance of \(z\) under the tilted
probabilities. Every coordinate lies in an interval of length \(\omega\),
so this variance is at most \(\omega^2/4\): subtract the interval midpoint,
bound the resulting squared deviation, and use that variance minimizes over
the centering constant. Integrating \((1-s)F''(s)\) proves the first upper
bound. Finally \((z_i-z_j)^2\le2\|Pz\|^2\), giving the second. This proves
the statements for finite errors, with no local approximation.

Equations (2), (4) and (5) imply the signed sufficient condition

\[
\boxed{\quad g_t^Te+\omega(W^Te)^2/8 < B_t
\quad\Longrightarrow\quad L(f_{\rm free})<L(f_0).\quad}
\tag{7}
\]

Replacing \(<\) by \(\le\) gives nonincrease. To guarantee a decrease greater
than \(m\ge0\), require the left side to be less than \(B_t-m\).
The sign of \(g_t^Te\) matters: a large but beneficial error need not harm CE.
The bound ignores common shifts of all logits, as the loss itself does.
In particular, if \(W^Te\) is constant across classes, the entire error term
is zero, even if \(\|e\|\) is large.

A second, sometimes stronger bound follows immediately from (6):

\[
L(f_t+e)-L(f_t)\le\max_j z_j-z_y.
\tag{8}
\]

Thus one may use the smaller of the two upper bounds

\[
U_t(e)=\min\{g_t^Te+\omega(W^Te)^2/8,\ max_j z_j-z_y\}.
\tag{9}
\]

The second term costs no probability calculation beyond the already available
target, and is useful when the realization error favors the true class.
For example, if \(z_y=\max_jz_j\), the error cannot increase CE above its
target value, regardless of its magnitude.

## 3. A closed-form sufficient radius

Choose any feature norm \(\|\cdot\|\) and its dual norm \(\|\cdot\|_*\).
Let \(w_j\) be column \(j\) of \(W\), and define known head-only constants

\[
G_t=\|g_t\|_*,\qquad
S=\max_{i,j}\|w_i-w_j\|_*,\qquad
S_y=\max_j\|w_j-w_y\|_*.
\tag{10}
\]

If \(\|e\|\le\rho\), then \(g_t^Te\le G_t\rho\),
\(\omega(W^Te)\le S\rho\), and \(\max_j z_j-z_y\le S_y\rho\).
For a positive available budget \(D\), solve
\(G_t\rho+S^2\rho^2/8=D\). The cancellation-safe positive root is

\[
\rho_H(D)=\frac{2D}{G_t+\sqrt{G_t^2+S^2D/2}},\qquad
\rho_L(D)=D/S_y.
\tag{11}
\]

These formulas apply with nonzero denominators. If \(G_t=0<S\),
\(\rho_H=\sqrt{8D}/S\). If \(S=0\), every head column is identical and
the loss is independent of features; the exact direction in (1) is zero
and it supplies no positive target budget. If \(S_y=0\), the same degenerate
case holds. Such cases should be reported directly rather than divided by zero.

Taking \(D=B_t-m>0\), either sufficient ball is valid. Therefore

\[
\boxed{\quad \|e\|<\max\{\rho_H(B_t-m),\rho_L(B_t-m)\}
\quad\Longrightarrow\quad L(f_{\rm free})<L(f_0)-m.\quad}
\tag{12}
\]

The maximum is appropriate because these are concentric balls, and each is
independently sufficient. This is not the exact largest permissible error
ball; the signed test (9) can accept errors outside both balls.

For an L2 feature error, use L2 dual norms in (10). For an infinity-norm feature
error, use L1 dual norms. The pairwise head-column norms require at most 45
nontrivial pairs for ten classes. No unknown Lipschitz constant of the body,
spectral estimate of the recurrent dynamics or assumed strong convexity is
hidden in these constants.

## 4. Better budgets and finite-precision targets

The exact target improvement

\[
D_t=L(f_0)-L(f_t)\ge B_t
\tag{13}
\]

is available from the fixed head alone. Replacing \(B_t\) by \(D_t\) in
(7)-(12) is valid and can give a larger radius. This is a loss calculation on
a saved/artificial feature vector, not another free-network evaluation.

If the stored direction solves the head system only approximately, define
its exact mathematical residual

\[
\eta=(A+I)d-W(e_y-p_0).
\]

The proof of Proposition 1 instead gives budget

\[
B_{t,\eta}=t[(1-t/4)\|W^Td\|^2+\|d\|^2-\eta^Td].
\tag{14}
\]

It may be used when positive. A conservative alternative replaces
\(\eta^Td\) by \(\|\eta\|_*\|d\|\). A negative or zero computed lower budget
does not prove loss increase; it means that this lower-bound argument does
not supply a positive decrease margin.

The binary64 pipeline stores an adjusted vector \(\widehat\Delta\), whose
association of cap and beta multiplications need not equal the bit pattern
of \(td\). There are two consistent ways to handle this:

1. Use the ray budget (14) and the actual error
   \(e=f_{\rm free}-f_0-td\), including the target-association difference.
2. Use the stored target \(\widehat f=f_0+\widehat\Delta\), compute
   \(\widehat D=L(f_0)-L(\widehat f)\), and apply (4)-(12) with target
   \(\widehat f\) and error \(\widehat e=f_{\rm free}-\widehat f\).
   The decomposition and finite-error bounds hold for every target point;
   their proof does not require that point to lie exactly on the ray.

In the second approach the target budget comes from its actual fixed-head
loss, so no target-association correction is omitted. If \(\widehat D\le0\),
there is no positive target budget to preserve, though the eventual free
candidate may still improve for a different reason.

The inequalities above are exact real-arithmetic sufficient conditions.
Ordinary binary64 evaluations of their gaps are numerical diagnostics, not
roundoff enclosures. A formal numerical implication requires enclosing the
input/head/softmax/arithmetic errors or a corresponding conservative margin.
The saved-data audit should preserve computed gaps and its stated tolerance;
it should not turn a barely positive floating-point value into an exact claim.

## 5. Batch form and why shrinking beta alone is insufficient

For a batch with per-example targets and errors, summing (4)-(9) gives

\[
\frac1N\sum_i[L(f_{{\rm free},i})-L(f_{0,i})]
\le-\frac1N\sum_i D_i+\frac1N\sum_i U_i(e_i),
\tag{15}
\]

where \(D_i\) can be the exact target drop or any valid lower budget above.
Thus \(\operatorname{mean}(D_i-U_i)>10^{-10}\) is a sufficient condition for
the comparison's strict batch CE gate in exact arithmetic. This allows some
examples to use more than their individual budget. It does not imply that
the number of correct predictions is preserved; that separate registered
acceptance requirement must still be checked from the actual predictions.

When \(t\downarrow0\), \(B_t=t(\|W^Td\|^2+\|d\|^2)+O(t^2)\).
For the L2 version, if \(d\ne0\), then
\(G_t\to G_0=\|(A+I)d\|_2>0\), so

\[
\frac{\rho_H(B_t)}{t}\longrightarrow
\frac{\|W^Td\|^2+\|d\|^2}{\|(A+I)d\|_2}
\le\|d\|_2.
\tag{16}
\]

The last inequality is Cauchy-Schwarz applied to
\(d^T(A+I)d\). The sufficient tolerance shrinks with the target; an absolute
error tending to zero is not itself enough. Even an \(O(t)\) realization error
can have the wrong coefficient or direction.

A ten-class head-only counterexample is explicit. Take one effective feature,
\(W=(1,0,\ldots,0)\), zero biases, \(f_0=0\) and \(y=0\), embedded in the
eight-feature head if desired. Then
\(L(f)=\log(1+9e^{-f})\) and \(d=.45\). With the registered feature cap,
\(f_t=.02\beta\). A realization \(f_{\rm free}=-.02\beta\) has error
\(-.04\beta\to0\), yet for every \(\beta>0\)

\[
L(f_t)<\log10<L(f_{\rm free}).
\]

This is a counterexample to the logical implication from a small reachable
target and vanishing absolute realization error. It does not assert that the
frozen native controller realizes this particular map.

## 6. What the saved-data check can and cannot establish

For each actually evaluated candidate whose target records are complete, the
required quantities are present:
baseline features/logits, fixed head parameters, uncapped direction, cap/beta,
stored target displacement, candidate features/logits and labels. One can
compute the target drop, \(g_t^Te\), logit-error range, KL remainder, sufficient
gap and radius/error ratio, then aggregate (15). No new forward is necessary.
Illegal, unusable or not-attempted candidates have no free features to insert
into these formulas; their condition values remain unavailable rather than zero.
Use the target fixed when the proposal was constructed; do not silently choose
a new ray time based on candidate or development outcomes.

Drive-regression residual is not the feature error in these formulas. It is
measured on forced pre-step design rows, while the free candidate generates
its own states and future design rows. This note neither substitutes one for
the other nor assumes a body contraction. A bound propagating drive residual
to feature error would need separately verified finite-horizon transition,
observation and feedback derivative bounds for the actual profile. That extra
premise is unnecessary when the actual saved free features are used directly.

Passing the sufficient condition explains a particular fixed-head CE
improvement. Failing it is inconclusive, since the upper bound can be loose.
Neither outcome eliminates the need for global task feedback, proves full166
learning without BP, predicts test improvement or establishes a training-time
advantage.
