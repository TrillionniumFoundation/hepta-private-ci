# A whole-right-half-plane certificate for the two outer branches

## Conclusion and its precise scope

For the canonical half-line reset diffusion with negative drift, fixed
physical reset, exact refractory delay, and the full-law C/R feedback,
the two outer equilibria at bias -4.185 have a strictly subunit boundary
loop transfer throughout the **closed right half-plane**:

\[
 \boxed{\sup_{\Re s\ge0}|B(s)|<0.7.}             \tag{1}
\]

The certified equilibrium brackets are

\[
 I_1=[-0.348600275,-0.348600274],\qquad
 I_2=[-0.076219943,-0.076219942].                  \tag{2}
\]

For each bracket, outward intervals prove opposite stationary-residual
signs at its endpoints and a strictly positive derivative throughout.
There is consequently exactly one equilibrium in each bracket. All
frequency and tail enclosures below hold for every b in the respective
bracket, so uncertainty about its numerical location is included.

It follows that the scalar boundary characteristic has no zeros in the
closed right half-plane. The resulting linear boundary input/output map
has a finite H-infinity norm, and therefore a finite causal L2 gain. This
is **not** a proof of nonlinear Lyapunov stability, an L-infinity-in-time
BIBO theorem, or exponential decay of the complete law in an unweighted
half-line norm. In particular, H-infinity boundedness is not silently
identified with an integrable time-domain impulse response.

The permanent-escape finite corridor used in the training prototype has a
different infinite-time limit. This certificate concerns the regenerative
half-line stationary problem. Finite-corridor simulations are qualified
separately with their actual escape ledgers.

## 1. Exact transfer, constants, and absence of open-loop right-half-plane poles

Use v=0.5, D=0.03125, r=0.5, q=1, a=0.2, tau=0.1, boundary box
[-0.45,-0.05], Call reference length 2, alpha=1.5, restoring gain g_C=0.7,
regenerative gain g_R=14.5, and zero explicit self-link. All interval
calculations use these **exact decimal** constants.

Let g=a-b, j=1/(tau+g/v), and

\[
 k=\frac{2r}{\sqrt{v^2+4Dr}+v},\quad
 \kappa_s=\frac{2s}{\sqrt{v^2+4Ds}+v},\quad
 H_s=e^{-\kappa_sg},\quad
 J_s=\frac{j\kappa_s}{1-e^{-s\tau}H_s}.           \tag{3}
\]

The full-law susceptibilities M_C(s), M_R(s) include the active law,
every delayed reset birth, direct field dependence on b, and all
refractory ages. They are the exact formulas independently derived and
qualified in the [upstream susceptibility source](upstream/susceptibility.py),
with its [stationary contract](upstream/stationary.py). These are unchanged
same-session snapshots; hashes are in [provenance](PROVENANCE.json).

Put u=(b+0.45)/0.4 and c=alpha*0.4*u*(1-u). The loop transfer is

\[
 B(s)=\frac{c[-g_CM_C(s)+g_RM_R(s)]}{s+\alpha},
 \qquad F(s)=(s+\alpha)[1-B(s)].                 \tag{4}
\]

On Re s>=0 the principal square root obeys Re sqrt(v^2+4Ds)>=v;
therefore Re kappa_s>=0, strictly so away from s=0 on the imaginary
axis. For Re s>=0 and s!=0,
`|exp(-s*tau-kappa_s*g)|<1`. The renewal denominator in (3) has no zero
there. At zero its factor s cancels, with J_0=j^2/v.

The apparent backward-resolvent poles at s=D*lambda^2+v*lambda,
lambda=k,2k, are divided differences and are removable. For example,

\[
 \frac{e^{-\lambda g}-e^{-\kappa_sg}}
 {s-D\lambda^2-v\lambda}
 =\frac{e^{-\lambda g}g E_1((\kappa_s-\lambda)g)}
             {D(\kappa_s+\lambda)+v},
 \quad E_1(z)=\frac{1-e^{-z}}z.                  \tag{5}
\]

The remaining denominator has positive real part. The entire functions
E_1 and E_2=(exp(-z)-1+z)/z^2 remove the zero-frequency cancellations
as well. Consequently B is holomorphic on the open right half-plane and
has a continuous holomorphic continuation across its imaginary boundary,
including zero. No fictitious open-loop pole is used in the certificate.

The probability-law tangent is normalized to mass zero. A separate
unconstrained mass-conservation mode must not be confused with a zero of
the normalized boundary characteristic.

## 2. Verified coverage of every frequency in [0,100]

The script [verified_small_gain.py](verified_small_gain.py) evaluates the
full complex response over rectangles containing an entire frequency
interval and an entire boundary bracket. It uses mpmath's outward
interval operations at 50 decimal digits. In particular, for s=i omega,
the principal square root is enclosed using positive real square roots:

\[
 A=v^2,\quad Q=4D\omega,\quad
 p=\sqrt{\frac{\sqrt{A^2+Q^2}+A}{2}},\qquad
 \sqrt{v^2+4Di\omega}=p+i\frac{Q}{2p}.           \tag{6}
\]

There is no unverified pointwise complex-square-root evaluation. Near
zero, E_l(z), l=1,2, is evaluated by its degree-24 polynomial

\[
 E_l(z)=\sum_{n=0}^{24}\frac{(-z)^n}{(n+l)!}
                     +\mathcal E_l(z),
 \qquad
 |\mathcal E_l(z)|\le
     \frac{e^R R^{25}}{(25+l)!},\quad |z|\le R\le1. \tag{7}
\]

The complex error disc is enclosed by a rectangle, with outward arithmetic
also applied to its radius. Away from zero the quotient formula is used
only when its entire denominator rectangle excludes zero. The event-rate
formula is evaluated without a zero-over-zero cancellation as

\[
 d_s=\frac{2}{\sqrt{v^2+4Ds}+v},\qquad
 J_s=\frac{j d_s}
 {(\tau+g d_s)E_1(s(\tau+g d_s))}.               \tag{8}
\]

An interval is accepted only if its outward upper bound on |B| is
strictly below the exact threshold 0.7. Otherwise it is bisected. Accepted
intervals form a checked contiguous cover from 0 through 100; frequencies
between plotted or sampled points cannot be skipped. The final counts and
largest displayed upper endpoints are:

| Boundary bracket | Accepted intervals | Maximum certified interval upper endpoint |
|---|---:|---:|
| I1 | 297 | 0.6997793478170752 |
| I2 | 227 | 0.6990868637543539 |

The endpoint decimals above are human-readable approximations; the strict
acceptance test uses the outward interval endpoints, not the rounded
display floats. **All 524 frequency intervals, their depths, their full
50-digit enclosures, root brackets, and source hash are retained** in
[SMALL_GAIN_RESULTS.json](SMALL_GAIN_RESULTS.json).

Real coefficients imply B(-i omega)=conjugate(B(i omega)), so the same
certificate covers the negative-frequency segment. A numerical scan had
suggested maxima near zero of approximately 0.56668 and 0.56912. Those
pointwise observations are not substituted for the interval bound.

## 3. An explicit analytical tail covering the whole right half-plane

This section covers every Re s>=0 with R_s=|s|>=W=100, rather than only
large imaginary frequencies. Write

\[
 a_W=\Re\kappa_{iW},\quad H_*=e^{-g a_W},\quad
 d_*=1-H_*,\quad A_J=\frac{j}{\sqrt D\,d_*}.
 \tag{9}
\]

For fixed |s|, Re sqrt(v^2+4Ds) is minimized on Re s>=0 at s=+/-i|s|,
and that minimum increases with |s|. This follows directly by writing
`s=R_s exp(i theta)`, cos(theta)>=0, in the real-square-root formula.
Therefore |H_s|<=H_* and the renewal denominator has magnitude at least
d_*. The identity `s=kappa_s(D*kappa_s+v)` also gives

\[
 |\kappa_s|\le\sqrt{R_s/D},\qquad
 |\kappa_s/s|\le(DR_s)^{-1/2},\qquad
 |J_s|\le A_J\sqrt{R_s}.                        \tag{10}
\]

Indeed |D*kappa_s+v|>=D|kappa_s| because Re kappa_s>=0; use that
inequality in both forms of the identity. Also |exp(-s*tau)|<=1.

Let G_g be the one-cycle occupation density and

\[
 A_\lambda=\int_0^\infty e^{-\lambda y}G_g(y)dy
            =\frac{1-e^{-\lambda g}}{D\lambda^2+v\lambda}.
 \tag{11}
\]

For an active observation f, with backward value u_s^f=(s-L)^(-1)f,
its law response is

\[
 T_f(s)=-s j\int (u_s^f)'G_g
                 +e^{-s\tau}J_su_s^f(g)-j(u_s^f)'(g). \tag{12}
\]

Only f=1,y,exp(-ky),exp(-2ky) are required. The elementary resolvents
and derivatives are

\[
 u_s^1=\frac{1-e^{-\kappa_sy}}s,\quad
 (u_s^1)'=\frac{\kappa_se^{-\kappa_sy}}s,
\]

\[
 u_s^y=\frac ys-\frac{v(1-e^{-\kappa_sy})}{s^2},\quad
 (u_s^y)'=\frac1s-\frac{v\kappa_se^{-\kappa_sy}}{s^2},
\]

\[
 u_s^{e^{-\lambda y}}=
       \frac{e^{-\lambda y}-e^{-\kappa_sy}}{s-c_\lambda},\quad
 (u_s^{e^{-\lambda y}})'=
       \frac{-\lambda e^{-\lambda y}+\kappa_se^{-\kappa_sy}}
            {s-c_\lambda},\quad c_\lambda=D\lambda^2+v\lambda.
 \tag{13}
\]

For R_s>=W>max(c_2k,r), define rho_lambda=W/(W-c_lambda) and
rho_r=W/(W-r). Then
`R_s/|s-c_lambda|<=rho_lambda` and `R_s/|s-r|<=rho_r` throughout
the stated half-plane tail. Using a lower bound |s-c_lambda|>=R_s alone
would be incorrect away from the imaginary axis; these factors are kept.

Substitution of (10)--(13) and the triangle inequality gives the following
decreasing envelopes, evaluated at W to obtain uniform tail constants:

\[
 C_1=\frac{j(1+2H_*)/\sqrt D+A_J(1+H_*)}{\sqrt W},
 \tag{14}
\]

\[
 C_y=\frac{jg}{v}+\frac{A_Jg}{\sqrt W}+\frac jW
 +\frac{jv(1+2H_*)/\sqrt D+A_Jv(1+H_*)}{W^{3/2}},
 \tag{15}
\]

\[
 C_\lambda=\rho_\lambda\left[
 j\lambda A_\lambda+
 \frac{j(1+2H_*)/\sqrt D+A_J(e^{-\lambda g}+H_*)}{\sqrt W}
 +\frac{j\lambda e^{-\lambda g}}W\right].        \tag{16}
\]

For example, the integral of (u_s^y)' is
`g/(v*s)-v*kappa_s(1-H_s)/s^3`, which yields the constant jg/v in
(15). The exponential case uses
`integral (u_s^exp)'G=(-lambda*A_lambda+kappa_s*(1-H_s)/s)/(s-c_lambda)`.
Thus |T_1|<=C1, |T_y|<=Cy, and |T_exp|<=C_lambda.

Let S=C(2) be the Call normalization, I=q/r*(b+D*k/r),
U_a=I+C(g), U_a'=q exp(-kg)/r, P=2exp(-kg)-exp(-2kg),
A=(1-delta)/(1-delta P), R_a=A P, and delta=exp(-r*tau).
The direct age Call response is the real constant
`j[U_a'(1-delta)/r-q*tau/r]/S`. Its absolute value is retained exactly.
The other age factors obey

\[
 \left|\frac{\delta-e^{-s\tau}}{s-r}\right|
       \le\frac{(1+\delta)\rho_r}{R_s},\qquad
 \left|\frac{1-e^{-s\tau}}s\right|\le\frac2{R_s}.
 \tag{17}
\]

The complete observation envelopes are consequently

\[
 C_C=\frac q{rkS}(kC_y+C_k+C_1)
 +\left|\frac jS\left[U_a'\frac{1-\delta}r-\frac{q\tau}r\right]\right|
 +\frac{A_J}{S\sqrt W}
                  [|U_a|(1+\delta)\rho_r+2|I|], \tag{18}
\]

\[
 C_R=A(2C_k+C_{2k})
 +j A'(2A_k-A_{2k})+jR_a'\frac{1-\delta}r
 +\frac{A_JR_a(1+\delta)\rho_r}{\sqrt W}.        \tag{19}
\]

All direct Risk terms displayed here are nonnegative for the admitted
parameters. The same outward interval arithmetic evaluates these positive
envelopes over each complete b bracket. Since |s+alpha|>=R_s on Re s>=0,

\[
 \boxed{|B(s)|\le\frac{c(g_CC_C+g_RC_R)}W,
             \quad\Re s\ge0,\ |s|\ge W.}        \tag{20}
\]

The resulting outward upper endpoints are less than 0.031175985364 on
I1 and less than 0.032074387232 on I2. The raw component bounds, including
the very small H_* values and all direct/active/age contributions, are
included in the result JSON. These are analytical bounds on a continuum
of complex s, not a finite high-frequency scan.

## 4. From the imaginary cover and half-plane tail to the conclusion

For a fixed b in either bracket, apply the maximum-modulus principle to
the right half-disc |s|<=100. Its imaginary segment has |B|<0.7 by the
interval cover and conjugate symmetry. Its right semicircle has |B|<0.033
by (20). Holomorphy and continuity established in Section 1 therefore give
|B|<0.7 throughout that half-disc. Equation (20) covers its entire exterior
in the right half-plane. This proves (1) uniformly for the bracket and,
in particular, for its unique equilibrium.

Because s+alpha has no right-half-plane zero and |B|<1, (4) has no
right-half-plane zero. At a hypothetical law mode with zero boundary
perturbation, its flux equation would instead require
`(1-exp(-s*tau-kappa_s*g))*J=0`; it has no nonzero right-half-plane flux
mode. The mass-zero normalization removes the conservation mode at s=0.
This observation does not assert a spectral gap for the full law in every
possible state-space norm.

For an additive perturbation e in the linear boundary differential
equation, the transfer to boundary displacement is

\[
 H_{be}(s)=\frac1{(s+\alpha)(1-B(s))},\qquad
 \|H_{be}\|_{H^\infty}\le\frac1{\alpha(1-0.7)}
                       =\frac{20}{9}.           \tag{21}
\]

This supplies a causal L2 input/output gain bound for that scalar boundary
channel. Turning it into a nonlinear stability theorem for the full
active/age law requires a specified law norm and a corresponding
semiflow theorem. Those claims remain separate. The middle branch's
independently proved positive real characteristic root is unaffected.
