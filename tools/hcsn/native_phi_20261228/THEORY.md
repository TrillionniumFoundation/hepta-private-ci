# Stable native phi and divided difference

Let S=2^24, Q=2^30. Inputs are unsigned words in [0,16S]. Each output
packs an inclusive Q30 interval [L,U], lower in high32 and upper in low32.
All following bounds concern the exact real functions at represented inputs.
Invalid words trap. There is no floating arithmetic, host exp, table lookup,
or division by a rate difference inside the generated machine functions.

Define phi(z)=(1-exp(-z))/z for z>0 and phi(0)=1. For a,b>=0,

    D(a,b) = integral_0^1 exp(-(1-t)a-tb) dt
           = exp(-min(a,b))*phi(abs(a-b)).

Thus D(a,a)=exp(-a), and D is symmetric and continuous on the diagonal.
The quotient form (exp(-a)-exp(-b))/(b-a) is only a mathematical identity
away from the diagonal; the implementation never evaluates that quotient.

## Truncation and directed arithmetic

For an input n, put y=n/Q=x/64 in [0,1/4]. The existing exponential
construction encloses exp(-y) with degree-7/8 alternating Taylor polynomials.
For phi use H_N(y)=sum_{k=0}^N (-y)^k/(k+1)! and its nested form

    H_N(y)=1-y/2*(1-y/3*(...*(1-y/(N+1))...)).

Alternating-series bounds give H_7 <= phi(y) <= H_8. Start l=u=Q and,
for k=N,...,1, use simultaneous updates with d=(k+1)Q:

    l_new=Q-ceil(n*u/d), u_new=Q-floor(n*l/d).

Every inner exact value and integer endpoint is in [0,1], in Q units.
Subtraction reverses the endpoints. Induction proves enclosure. Each
one-sided accumulated rounding error is <exp(1/4)/Q. The polynomial gap
is y^8/9!, so the initial integer width is strictly less than

    2 exp(1/4) + Q/(4^8*9!) < 3.

One may use exp(1/4)<113/88 from the existing exp proof; the second term
is 128/2835. Thus the initial phi and exp widths are both at most 2.
These are all-input bounds, not estimates from sampled inputs.

Now apply six simultaneous doublings. If [el,eu] encloses exp(-y) and
[pl,pu] encloses phi(y), the identity phi(2y)=phi(y)*(1+exp(-y))/2 gives

    pl_new=floor(pl*(Q+el)/(2Q)),
    pu_new=ceil(pu*(Q+eu)/(2Q)),
    el_new=floor(el^2/Q), eu_new=ceil(eu^2/Q).

All factors are nonnegative, so interval multiplication is monotone.
The phi update uses the OLD exponential endpoints. After six updates the
bounds enclose phi(x). At zero, all endpoints stay exactly Q.

## Uniform width and range bounds

Write e_k and p_k for the integer widths after k doublings. The existing
exp proof gives e_k <= 3*2^k-1. For phi, expanding the product difference
and using endpoints <=Q gives p_(k+1) <= p_k+ceil(e_k/2)+1. With p_0<=2,

    p_6 <= 2+(1+3+6+12+24+48)+6 = 102.

The final D bounds multiply the reused exp(-min) bounds by the phi bounds
with directed Q30 rounding. Their width is at most 191+102+1=294 words.
Rounded integer midpoints have absolute errors at most 51/Q for phi and
147/Q for D. These bounds remain finite at equal or adjacent rates.
On the diagonal the phi interval is [Q,Q], so D returns EXACTLY the same
packed bounds as the existing exp function, not an approximate special case.

Horner products are <=2^58; ceiling numerators are <2^59. In doubling,
phi numerators are <=2Q^2 and ceiling additions are <2Q, hence <2^62.
Other products are <=Q^2. All denominators are positive. The largest packed
lower field is Q*2^32=2^62. No admitted computation overflows u64. The
ordering branch selects min/max BEFORE checked subtraction, so a>b never
creates a spurious unsigned underflow.

Finally |phi'(z)|<=1/2 and |D_a|+|D_b|<=1 follow directly by differentiating
the integral definitions. Nearest-Q24 input rounding therefore adds at most
1/(4S) to phi error and 1/(2S) to D error. The bridge uses the exact actual
rational input displacement, rather than assuming it is zero.

## Trust and scope

This is a proof of the specified real/integer algorithm. Core admission,
source-pinned HIA direct x86 emission and retained finite machine calls are
separate evidence. No independent all-input x86 refinement proof is asserted.
The reused exp generator is unchanged. Python generates Core, runs the
compiler driver, controls processes and checks oracles. Numerical exp/phi/D
inside each loaded export is HIA-generated integer machine code.

## Connection to the retained HCSN renewal kernel

This bridge is a new research numerical profile. Its channels call, put, hit
lie in [0,1], and duration d lies in [1/20,1]. They remain external inputs.
Set beta=3/4, lambda=1/2+hit, e=1/(2 lambda), and
s=(3 call+9 put+4 e hit)/16. The original triangular renewal map has

    db=exp(-beta*d), da=exp(-lambda*d),
    g=(beta/4)*hit*d*D(beta*d,lambda*d),
    rb=(1-db)*s-g*e, ra=(1-da)*e.

`bridge.py` actually calls the new native exports for db, da and D. It rounds
each rational input to nearest Q24, evaluates once, and enlarges each output
interval by the exact rational maximum input displacement. The derivative
bounds above justify this enlargement, including when distinct rates round to
the same Q24 word. The resulting interval widths are at most 255/Q for db/da
and 358/Q for D. Python Fraction arithmetic assembles all remaining products
and offsets with correctly reversed endpoints for subtraction. Intersecting
coefficient intervals with [0,1] is valid by the physical map's invariance.

The chosen Q24 coefficient is the floor of its interval LOWER endpoint. Thus
it is nonnegative and no greater than the true coefficient. For the ODE,
a'=1/2-(1/2+hit)*a and b'=beta*((3call+9put+4a*hit)/16-b).
The vector field points into the unit square on every boundary. Consequently
the exact affine row sums including offsets are <=1. The conservative words
preserve these inequalities and are admissible to the retained renewal ELF.
Moreover,

    db+g <= 1/4+(3/4)exp(-beta*d) <= 323/332 < 122/125,
    da <= exp(-1/40) <= 40/41 < 122/125.

Here exp(-t)<=1/(1+t); the coupling bound uses exp(-lambda*s)<=1 inside
its positive convolution integral. This proves the existing native contraction
guard over the entire stated channel/duration domain.

After Q24 flooring, coefficient deficits are bounded, in Q30 units, by
319 for db/da/ra, 1049/8 for g, and 3089/8 for rb. These follow from the
255 and 358 interval widths, g's prefactor <=3/16, e<=1 and s<=1, plus
Q/S=64 words per final floor. The existing native state update rounds to nearest,
with error <=1/(2S)=32/Q. If E_t bounds both state errors and the two initial
states are the same exact Q24 words, then

    E_0=0, E_(t+1) <= (122/125)*E_t + 3473/(4Q),
    sup_t E_t <= 434125/(12Q) < 3.37e-5.

The executed bridge also computes a tighter exact rational epsilon from each
actual coefficient interval and propagates that bound before comparing states.
The native state returned at each step feeds the next native step. Three
64-step trajectories cover equal rates, adjacent rates on both sides, and
unchanged original Float64 channel preparation. The two scalar affine exports
remain the original pinned ELF. Both its calls and the new primitive calls are
retained. Channel preparation, rational coefficient assembly and reference
calculations are Python; model projections, differentiation and training are
outside this bridge. The old floating training profile is unchanged.
