# Invertible margin/Risk communication for a moving boundary

This result concerns the fixed-physical-wall neural extension. The Risk
field is the defined smoothed observation, not a vanilla financial Put.
Instantaneous geometry has coordinates (x,b). Recovery v is a third
state, addressed separately below.

## 1. Risk field and shape derivative

Fix D,r,tau>0, finite drift mu, H>R, and a compact boundary interval
[b_lo,b_hi] with b_hi<R. The implementation obtains this interval from
a positive compatible cost box. Put delta=exp(-r tau) in (0,1) and
eta=1-delta>0. The discounted hitting field solves

$$
(r-\mu\partial_x-D\partial_{xx})h=0,\quad h(b;b)=1,\quad h_x(H;b)=0.
$$

Inside b<x<H it has 0<h<1 and h_x<0. Define ell(b)=-h_x(b+;b)>0,
psi(h)=h(2-h), and

$$
M(b)=\frac{\eta}{\eta+\delta[1-h(R;b)]^2},\qquad P(x;b)=M(b)\psi(h(x;b)).
$$

For x<=b extend P by M(b); for x>=H extend it by P(H;b). These
endpoint-constant extensions are jointly C1 in x,b, generally not C2.

Differentiating the hitting boundary problem on the continuation domain
gives partial_b h=ell(b)h: the derivative satisfies the same homogeneous
equation, boundary value -h_x(b+;b), and reflection at H. Thus h(R;b) and
h(H;b) strictly increase with b, and

$$
M_b=\frac{2\delta\eta[1-h_R]h_R\ell}{[\eta+\delta(1-h_R)^2]^2}>0. \tag{1}
$$

The hitting extension itself is not C1 at b. The factor psi'(1)=0
cancels its derivative jump in P.

## 2. Hold the margin fixed

Set m=x-b and Ptilde(m,b)=P(b+m;b). Let rho_+>0>rho_- be the roots of
D rho^2+mu rho-r=0, L=H-b and q=exp[(rho_--rho_+)L]. For 0<m<L,

$$
h(m;L)=\frac{\rho_+e^{\rho_-m}-\rho_-q e^{\rho_+m}}{\rho_+-\rho_-q},
\quad
\partial_qh=\frac{\rho_+\rho_-(e^{\rho_-m}-e^{\rho_+m})}
 {(\rho_+-\rho_-q)^2}>0.
$$

Since partial_L q<0, partial_L h<0. Hence

$$
J:=\partial_b\widetilde P=P_b+P_x
 =M_b\psi(h)+2M(1-h)(-\partial_L h)>0. \tag{2}
$$

The implementation evaluates the nonnegative geometry term without
subtracting nearly equal partial derivatives:

$$
-\partial_Lh=
\frac{(\rho_+-\rho_-)(-\rho_+\rho_-)
 e^{\rho_-L-\rho_+(L-m)}
 [-\operatorname{expm1}((\rho_--\rho_+)m)]}
 {(\rho_+-\rho_-q)^2}.
$$

For m<=0, J=M_b. For m>=L,

$$
J=M_b\psi(h_H)+2M(1-h_H)\ell h_H>0.
$$

At m=0 spatial derivatives vanish; at m=L reflection gives h_x(H;b)=0.
The first derivatives therefore match on both join curves.

## 3. Explicit uniform inverse bound

The closed form
ell=-rho_+rho_-(1-q)/(rho_+-rho_-q) shows that ell decreases as b
increases. Also h_R and h_H increase, and the Risk denominator is
at most eta+delta=1. Every branch above therefore satisfies

$$
J(m,b)\ge J_* :=
2\delta\eta[1-h(R;b_{\rm hi})]h(R;b_{\rm lo})\ell(b_{\rm hi})
 \psi(h(H;b_{\rm lo}))>0. \tag{3}
$$

This bound is uniform over every real margin, including both constant
spatial extensions. Compactness and b_hi<R make all factors positive.

An independently reviewed, tighter optional endpoint bound is available.
Let a=h(R;b_lo), d=h(R;b_hi), and D_lo=eta+delta(1-a)^2. Concavity of
t(1-t), monotonicity of ell, and the maximal Risk denominator at b_lo give

$$
J\ge
\frac{2\delta\eta\min\{a(1-a),d(1-d)\}\ell(b_{\rm hi})
 \psi(h(H;b_{\rm lo}))}{D_{\rm lo}^2}. \tag{4}
$$

The executed implementation retains the original bound (3). Equation
(4) is an additional real-arithmetic improvement, not a silent change
to its recorded numerical qualifications.

## 4. Global injectivity, feasible image, and derivatives

For each fixed m, Ptilde(m,b) is strictly increasing. Thus the map
(x,b) -> (m,P) is globally one-to-one on the declared boundary strip.
Its image is exactly

$$
\mathcal I=\{(m,p):
 \widetilde P(m,b_{\rm lo})\le p\le\widetilde P(m,b_{\rm hi})\}.
$$

It has a C1 inverse on the interior of this image; boundary endpoints
admit the corresponding one-sided restrictions or a local extension
to a slightly larger admissible boundary interval. An arbitrary Risk
value outside this image is rejected, not projected onto it.

The decoder solves one scalar monotone equation for b and sets x=b+m.
With columns ordered (m,p), its Jacobian is

$$
D\Phi^{-1}=
\begin{pmatrix}
P_b/J & 1/J\\
-P_x/J & 1/J
\end{pmatrix}. \tag{5}
$$

The first row returns x and the second returns b. At either spatial
contact P_x=0, while J>0. The inverse remains nondegenerate there.

From |h_x|<=(-rho_-)h and h(1-h)<=1/4,

$$
|P_x|\le S:=M(b_{\rm hi})(-\rho_-)/2.
$$

For any two feasible encoded pairs, monotonicity in b and the spatial
Lipschitz bound give

$$
|\Delta b|\le (|\Delta p|+S|\Delta m|)/J_*,
\qquad
|\Delta x|\le (1+S/J_*)|\Delta m|+|\Delta p|/J_* . \tag{6}
$$

This proof does not require the straight segment between the encoded
pairs to stay inside the feasible image: compare both boundaries at
one fixed margin, then change the margin at one fixed boundary.

## 5. Recovery observability requires known controls

For the moving-boundary phase cell,

$$
\dot x=u-\kappa x-Ac(x;b)-BP(x;b)-v,\quad
\dot b=\lambda[\beta(K)-b],
$$

two instantaneous transmitted scalars reconstruct only (x,b).
If the held drive u, target cost K, relaxation lambda, and the
instantaneous margin derivative are known, then

$$
v=u-\kappa x-Ac(x;b)-BP(x;b)
 -\dot m-\lambda[\beta(K)-b]. \tag{7}
$$

With state columns (x,b,v), the Jacobian of (m,P,mdot) has determinant
-J; with the implementation order (x,v,b) the sign is +J. This is a
known-input differential observability statement. Knowing u alone
does not suffice when bdot is unknown. Estimating mdot from sampled
noisy data adds error and cannot be treated as exact recovery.

## 6. Why margin changes the threshold geometry

At the lower contact, normalized Call obeys c=c_x=c_b=0, whereas
Risk obeys P_x=0 and P_b=M_b>0. The map (x,b)->(Call,Risk) therefore
has rank one at the contact. Its differentiability does not supply
a nondegenerate two-state communication map.

Just above b, with s=x-b and k_b=V_xx(b+;b)>0,

$$
c(x;b)=\frac{k_b}{2C_b(H)}s^2+O(s^3),\qquad
\det D(c,P)=\frac{k_bM_b}{C_b(H)}s+O(s^2).
$$

Thus this determinant is positive sufficiently near the active side
but vanishes at the contact. The margin coordinate has spatial
derivative one and removes this particular first-order degeneracy.
Call and Risk can still define the two internal forces; communication
can use margin and Risk without replacing those force definitions.

This result concerns information in continuous geometric coordinates.
It does not compress all three internal states into two instantaneous
numbers, imply lossless finite-bit transmission, or guarantee useful
representations for a downstream task.

## 7. Executed qualification and numerical scope

The default cost box is [0.05,0.8]. The analytical bound (3), evaluated
in binary64, is 0.001186348558012916. The smallest J on the recorded
561-point grid is 0.0231398176914206. The grid corroborates the formula;
the global statement follows from the proof, not from sampling.

Forty cases include both cost-box endpoints, stopped states, lower
contacts, near-contact points, interior states, upper contacts and
upper extensions. An independent 90-digit implementation uses the
original exponential hitting formula and mpmath differentiation.

| Check | Maximum observed discrepancy |
| --- | ---: |
| Risk versus independent formula | 1.11e-16 |
| Risk partials versus independent derivatives | 3.33e-16 |
| Encode/decode state round trip | 3.33e-16 |
| Forward/inverse Jacobian identity | 3.58e-16 |
| Decoder full-coordinate finite differences, scaled | 1.43e-9 |
| Recovery reconstruction with known controls and mdot | 1.59e-15 |

The record also retains 24 pairwise perturbation checks, 36 inverse
finite-difference coordinate pairs, five invalid-input rejections and
all grid values. No data fitting or parameter update is performed.

The exact-real residual inequality is |bhat-b*|<=|Ptilde(m,bhat)-p|/J_*.
The implementation's boundary_error_bound uses a floating-point
residual and is a diagnostic indicator. Rounding of the forward target,
field evaluation and lower bound is not enclosed. In the saved record
a zero numerical residual can coexist with nonzero round-trip error.
Neither the indicator nor the sampled checks are a full rounding-error
guarantee. An outward arithmetic implementation would need additional
target/evaluation error terms and a rigorously rounded positive bound.
