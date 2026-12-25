# Implicit phase dynamics and known-next-margin edits

Use the fixed-field two-state model from
[the phase theory](../fixed_upper_phase_20261222/THEORY.md):

\[
 \dot x=u-\kappa x-Ac(x)-Bp(x)-v,\qquad
 \dot v=\epsilon(x-\gamma v).
 \tag{1}
\]

Here \(\kappa,\epsilon,\gamma>0\), \(A,B\ge0\), and the globally C1
channels satisfy \(0\le c\le1,\ 0\le p\le M,\ c'\ge0,\ -S_p\le p'\le0\),
where \(S_p=M(-\lambda_-)/2\). The negative root \(\lambda_-\) belongs
to the scalar channel, not to the neuron's linearization.

This is a new implicit-Euler map and local editing operation. It does not
alter the RK4 network, financial model, or probability renewal law. State
is (x,v), and the target is a next margin z-b with fixed b.

## 1. Unique scalar root

For \(h>0\), put \(a=\epsilon\gamma,\ D_h=1+ha\) and

\[
 d=1+h\kappa+h^2\epsilon/D_h,\qquad R=x+hu-hv/D_h.
\]

Eliminating recovery from implicit Euler gives

\[
 v^+=(v+h\epsilon z)/D_h,\qquad
 G(z)=dz+hAc(z)+hBp(z)-R=0,\quad z=x^+.
 \tag{2}
\]

The explicit sufficient condition

\[
 m=d-hBS_p>0 \tag{3}
\]

implies \(G'\ge m\). Bounded channels imply opposite limits at infinity,
so every finite old state/input has one global root. A bracket is

\[
 [\,\{R-h(A+BM)\}/d,\ R/d\,]. \tag{4}
\]

The reference uses this bracket and Brent's method, adjusting endpoints
outward by adjacent floats when needed. Unresolved/nonfinite brackets are
errors. The numerical temporal solve is not a closed form.

Condition (3) is sufficient, not necessary. Its failure is not proof of
multiple roots; the implementation rejects that unqualified domain.

## 2. Exact finite-step pullback

The implicit function theorem applies because G is C1 and \(G'\ge m>0\).
At fixed physics and h,

\[
 dz=(dx+h\,du-h\,dv/D_h)/G',\qquad
 dv^+=(dv+h\epsilon\,dz)/D_h. \tag{5}
\]

For output cotangents \((\bar z,\bar v^+)\), put
\(r=\bar z+h\epsilon\bar v^+/D_h\). Then

\[
 \boxed{\bar x=r/G',\quad
 \bar v=\bar v^+/D_h-h r/(D_hG'),\quad
 \bar u=h r/G'.} \tag{6}
\]

This differentiates the implicit map, not root-finder branching. The
reference evaluates it at the numerical root and records root residuals.
It does not claim an exact-real solve in finite precision.

Endpoint joins are C1, so the first derivative exists there. They are
generally not C2: central differences across a join can have first-order
truncation error. Endpoint and interior results are reported separately.

## 3. Dissipative discrete energy

Let \(E(x,v)=(\epsilon x^2+v^2)/2\),
\(U=|u|+A+BM\),
\(C=\epsilon U^2/(2\kappa)\), and
\(\lambda=\min(\kappa,2\epsilon\gamma)>0\).
The continuous vector field satisfies \(\nabla E\cdot F\le-\lambda E+C\).

For an exact implicit step, the quadratic energy identity gives

\[
 E^+-E
 =h\nabla E(x^+,v^+)\cdot F(x^+,v^+)
  -[\epsilon(x^+-x)^2+(v^+-v)^2]/2.
\]

Consequently

\[
 \boxed{E^+\le(E+hC)/(1+h\lambda).} \tag{7}
\]

With uniformly bounded input, iteration yields a bounded absorbing
energy region. This holds under the unique-root condition, independent
of a small explicit-step stability restriction. It does not force
convergence to an equilibrium or imply contraction between trajectories.

For a numerical state define residuals
\(r_x=x^+-x-hF_x(x^+,v^+)\),
\(r_v=v^+-v-hF_v(x^+,v^+)\). The same identity gives

\[
 E^+\le
 \frac{E+hC+\epsilon|x^+r_x|+|v^+r_v|}{1+h\lambda}. \tag{8}
\]

The implementation records both residuals and this corrected energy upper
value. In exact arithmetic the eliminated scalar residual equals r_x.

## 4. Invert a supplied next margin

Suppose an old state (x,v) and a desired next margin \(\mu_*\) are given.
Set \(z_*=b+\mu_*\). There is exactly one drive producing this z:

\[
 \boxed{u_*=(z_*-x)/h+\kappa z_*+Ac(z_*)+Bp(z_*)
                     +(v+h\epsilon z_*)/D_h.} \tag{9}
\]

The recovery target is forced to be
\(v_*^+=(v+h\epsilon z_*)/D_h\). It cannot be chosen independently.
Because the input drive is unrestricted here, any finite z is admissible;
the affine input map may still fail to realize all supplied anchors.

This inverse evaluates channels once and uses arithmetic. No neuron
trajectory VJP is required. It presupposes the internal target z and
the old state; neither is discovered from a task label by this formula.

## 5. Affine ridge editing and the capacity obstruction

For anchors indexed by i, let \(w_i\) be external inputs and
\(X_i=(w_i^\top,1)\). Collect the inverse drives (9) into D. Write
\(\Theta=[U^\top;\,\mathrm{bias}^\top]\), with prior \(\Theta_0\).
The implemented optimization is

\[
 \min_\Theta \|X\Theta-D\|_F^2+
                    \eta\|\Theta-\Theta_0\|_F^2,\qquad\eta>0.
 \tag{10}
\]

There is one unique minimizer:

\[
 \Theta=\Theta_0+(X^\top X+\eta I)^{-1}X^\top(D-X\Theta_0).
 \tag{11}
\]

The code uses an augmented least-squares solve, avoiding explicit normal
matrix inversion. Only U and bias change. Fixed physics, boundaries,
Risk weights and hence the global unique-root margin remain unchanged.
The dissipative energy radius can change because it depends on input size.

For a single feature row \(w^\top\), the increment is the rank-one formula

\[
 \Delta\Theta=
 \frac{w(D-w^\top\Theta_0)}{\eta+\|w\|^2}. \tag{12}
\]

Let \(r_0=D-X\Theta_0\), and \(X=Q_r\Sigma_r V_r^\top\) be its nonzero
singular-value decomposition. With residual \(e=X\Theta-D\),

\[
 e=-Q_r\,\mathrm{diag}\!\left(\frac{\eta}{\sigma_j^2+\eta}\right)
                 Q_r^\top r_0-(I-Q_rQ_r^\top)r_0. \tag{13}
\]

The orthogonal component cannot be removed by any affine edit. Moreover
positive ridge usually leaves a residual even for representable targets.
Exact representability and regularized fitting are distinct statements.

For identical input rows and identical old states, conflicting next
margins imply different inverse drives because \(du_*/dz=G'/h\ge m/h\).
One affine drive cannot satisfy both. For two rows with drives D1,D2, the
unavoidable residual norm is \(\|D1-D2\|/\sqrt2\). The qualification retains
such a negative case.

For a full-column-rank known teacher \(D=X\Theta_*+\delta D\),

\[
 \|\Theta-\Theta_*\|_F
 \le\frac{\eta\|\Theta_*-\Theta_0\|_F+
                  \sigma_{\max}(X)\|\delta D\|_F}
               {\sigma_{\min}(X)^2+\eta}. \tag{14}
\]

This is a synthetic realizability bound when the teacher family is known.
It does not show that a useful teacher or useful internal targets can be
found without learning.

## 6. State error, residual budgets, and conditionality

For the same old state and an exact target inverse (9), an edited drive
\(\hat u\) and computed root \(\hat z\) with scalar residual \(\rho_a\)
satisfy

\[
 |\hat z-z_*|\le
 \{h|\hat u-u_*|+|\rho_a|\}/m,\qquad
 |\hat v^+-v_*^+|\le(h\epsilon/D_h)|\hat z-z_*|.
 \tag{15}
\]

Margin error equals z error because b is fixed.

If the target drive itself was evaluated in floating point, write
\(\tilde u_*\) for its stored value and
\(\rho_t=G(z_*;\tilde u_*)\). The complete algebraic residual budget is

\[
 |\hat z-z_*|\le
 \frac{h|\hat u-\tilde u_*|+|\rho_a|+|\rho_t|}{m}. \tag{16}
\]

For finite recovery residuals
\(s_a=D_h\hat v^+-v-h\epsilon\hat z\) and
\(s_t=D_hv_*^+-v-h\epsilon z_*\),

\[
 |\hat v^+-v_*^+|
 \le\{h\epsilon|\hat z-z_*|+|s_a|+|s_t|\}/D_h. \tag{17}
\]

The initial verify_realization routine evaluates (15), and its qualification
uses an explicitly declared 2e-12 floating-point comparison tolerance.
It is not a complete outward floating-point certificate. An additive
residual audit evaluates (16)--(17) from saved numerical states, including
both actual and target residuals, without another optimization or root solve.
Even that audit's binary64 arithmetic is not interval-enclosed.

If old states differ, the additional terms are unavoidable:

\[
 |\delta z|\le
 \{|\delta x|+(h/D_h)|\delta v|+h|\delta u|
                                  +|\delta\rho|\}/m, \tag{18}
\]
\[
 |\delta v^+|\le(|\delta v|+h\epsilon|\delta z|)/D_h.
\]

Iterating these inequalities gives a finite-horizon propagation bound,
which can amplify errors. A one-step edit at supplied old states is not
a guarantee for a different initial state or a subsequent free-running
trajectory. Neither global root monotonicity nor the energy bound implies
a contraction between two such trajectories.

## 7. Continuous and discrete thresholds differ

For constant held drive, a fixed point of the ODE is also a fixed point
of implicit Euler. Its discrete state Jacobian is

\[
 J_h=(I-hJ)^{-1},\qquad
 J=\begin{pmatrix}f'&-1\\ \epsilon&-a\end{pmatrix},
 \quad f'=-\kappa-Ac'-Bp'. \tag{19}
\]

For a complex conjugate continuous pair,

\[
 |\lambda(J_h)|^2=
 1/[1-h\,\mathrm{tr}J+h^2\det J]. \tag{20}
\]

At the continuous Hopf point \(\mathrm{tr}J=0,\det J=\omega^2>0\),
the discrete multiplier is strictly inside the unit circle. The linear
discrete crossing instead requires

\[
 \mathrm{tr}J=h\det J,\qquad
 f'_h=(a+h\epsilon)/(1+ha). \tag{21}
\]

In the family holding an interior location fixed by adjusting drive,

\[
 B_{c,h}=
 \frac{\kappa+Ac'(\xi)+(a+h\epsilon)/(1+ha)}{-p'(\xi)}
 =B_c+\frac{h\omega^2}{(1+ha)[-p'(\xi)]}. \tag{22}
\]

The pair is complex at this crossing if
\(h^2\omega^2<4(1+ha)\).
This is a linear unit-circle criterion, not a completed
Neimark--Sacker bifurcation theorem. Nonresonance and a nonzero discrete
nonlinear coefficient would also be needed; the continuous cubic
coefficient cannot be copied unchanged.

For the default cell at \(\xi=-0.2,h=0.1\),
\(B_c=6.2594850859985565\) and \(B_{c,h}=6.400719461357148\).
The actual implicit-map Jacobian has spectral radius:

| Operating weight | Observed radius |
|---|---:|
| Continuous critical weight | 0.9995503035223667 |
| Discrete critical weight minus 0.02 | 0.9999362822273518 |
| Discrete critical weight | 0.9999999999999998 |
| Discrete critical weight plus 0.02 | 1.0000637299548405 |

The VJP-assembled Jacobian matches (19) to scaled error below 7.4e-17.
All cases have the stated fixed point and complex linear pair.

## 8. Retained qualification evidence

[QUALIFICATION.json](QUALIFICATION.json) and
[QUALIFICATION.npz](QUALIFICATION.npz) preserve the executed experiment.
Three distinct cells have global root lower bounds
0.9600635887, 0.9548878814, and 0.9592049626.

Complete 6-by-9 one-step state/drive Jacobians were compared with
independent central differences at step 2e-6:

| Case | Maximum scaled discrepancy |
|---|---:|
| Interior | 3.45e-11 |
| Below constant extension | 2.05e-11 |
| Above constant extension | 1.14e-10 |
| Lower C1 joins | 2.54e-8 |
| Upper C1 joins | 1.59e-7 |

The larger join discrepancy is consistent with the C1, generally non-C2
extension. No surrogate derivative is used. Thirty-two deterministic
energy cases obey the residual-corrected bound; the largest state-equation
residual is 6.66e-16.

For 24 known-teacher anchors with three inputs and three cells, inverse
drive error is 1.67e-15, normal-equation residual 1.62e-15, and parameter
error 3.09e-6 against a teacher bound 5.11e-6. Maximum next-state error is
1.844e-7, compared with maximum reported same-old-state bound 1.911e-7;
every individual comparison passes, not merely the maxima.
The one-anchor formula agrees to scaled error 3.74e-17.

The conflicting-anchor residual lower bound is 0.7283248510, and the
actual state error is 0.03001417. This negative case is not described as
successful exact realization. Keeping inputs and edited parameters fixed
but changing old x by 0.02 produces error 0.02034449 against the original
target; the original same-old-state bound was only 1.16e-7.

A sentinel forbids the neural pullback during inverse construction, ridge
editing and actual realization checks. Thirty-eight successful VJP calls
belong only to separate derivative verification. The entire qualification
uses 544 scalar roots, 6,331 root-function evaluations and three
least-squares edits. This records computational work; it is not a
training-speed comparison.

## 9. What remains outside the guarantee

Equations (9)--(17) provide a meaningful no-BP **local target editing**
operation. They do not produce internal state targets from task labels,
resolve long-horizon temporal credit assignment, or prove downstream
benefit. With N anchors and p augmented input coordinates, ridge fitting
still has linear algebra costs of order Np^2+p^3 plus multiple outputs;
forward validation also solves scalar roots. Targets may dominate the
cost of a practical learning system.

Only U and bias change, so root well-posedness is preserved under the
same fixed physics. The old state and desired next margin must be supplied.
The recovery target is constrained, and arbitrary incompatible anchors
remain incompatible. Moving boundaries, coupled network objectives,
end-to-end training, data efficiency, energy, and multimodal/Transformer
comparisons are separate scientific questions.

