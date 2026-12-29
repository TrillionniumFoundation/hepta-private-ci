# A bounded native channel-input cell step

The frozen ABI in CONTRACT.json supplies five unsigned words: Q24 call C,
put P, hit H, duration d, and packed state (boundary in high32, ready in low32).
Set S=2^24 and Q=2^30. C,P,H,B,A are in [0,S]; d is in [ceil(S/20),S].
Thus represented duration is in [1/20,1]. No coefficients enter the ABI.
All formulas below describe the exact real map at these represented inputs.

Let h=H/S, c=C/S, p=P/S, t=d/S, beta=3/4, lambda=1/2+h,
e=1/(1+2h), and s=(3c+9p+4eh)/16. The target map is

    db=exp(-beta*t), da=exp(-lambda*t),
    g=(3/16)*h*t*D(beta*t,lambda*t),
    rb=(1-db)*s-g*e, ra=(1-da)*e,
    B_next=db*B+g*A+rb, A_next=da*A+ra.

Here states in these real equations are normalized by S. D is the stable
symmetric divided difference already proved in native_phi_20261228/THEORY.md.
The new kernel includes the unchanged exp/phi/D Core functions, directly
computes every coefficient, and advances both states in one five-word invocation.

## Argument rounding and equilibrium

The two nonnegative exponential arguments are rounded to nearest Q24:

    na=floor((3d+2)/4),
    nb=floor(((S/2+H)d+S/2)/S).

Each real argument error is at most 1/(2S)=32/Q. Both arguments are <=1.5,
inside the existing [0,16] contract. Since |exp'|<=1 and |D_a|+|D_b|<=1,
widening each returned interval by 32 Q30 words on each side and intersecting
with [0,Q] gives inclusive real enclosures. db/da widths are at most 255;
D width is at most 358. Unlike the preceding Python bridge, the allowance is
uniform; no Python conversion, special function or coefficient is required.

e's exact rational endpoints are floor(Q*S/(S+2H)) and ceil(Q*S/(S+2H)).
They lie in [0,Q] and have width at most 1. The denominator is in [S,3S].
No approximate reciprocal iteration or hidden floating divide is involved.

## Directed Q30 interval arithmetic

For nonnegative Q30 intervals [l1,u1],[l2,u2] inside [0,Q], use
[floor(l1*l2/Q),ceil(u1*u2/Q)]. This encloses the product and has width
at most w1+w2+1. All following arithmetic uses these integer endpoints:

1. h*t is enclosed directly by floor(H*d/(S/64)),ceil(H*d/(S/64)); width <=1.
2. Multiply that interval by D; width <=360. Multiply by 3 and divide by 16
   with directed rounding. g width <=ceil(3*360/16)+1=69.
3. Multiply e by exact Q30 h=64H; width <=2. Add exact 3c+9p, multiply the
   e*h term by 4 and divide the sum by 16. The numerator width is <=8,
   so s width <=ceil(8/16)+1=2.
4. (1-db)*s has width <=255+2+1=258; g*e has width <=69+1+1=71.
   Subtract with reversed endpoints. Clamp its lower endpoint to zero.
   rb width <=329; ra=(1-da)*e has width <=255+1+1=257.

The unsigned positive-difference helper branches before subtraction. It is
used for interval clipping and rb, so no unselected negative unsigned
expression is evaluated. rb's exact nonnegativity justifies the clamp;
its upper subtraction cannot be negative for admitted inputs. Other upper
endpoints remain <=Q by the product and sum bounds.

## Invariance and long-horizon error

The underlying ODE has

    dB/dt=(3/4)*((3c+9p+4A*h)/16-B),
    dA/dt=1/2-(1/2+h)*A.

It points into the unit square at all four boundaries. Hence each exact affine
coefficient is nonnegative and each full row sum is <=1. The previous proof
also gives db+g<=323/332<122/125 and da<=40/41<122/125 for duration >=1/20.
Each coefficient word is floor(its Q30 LOWER endpoint/64). It is no greater
than the exact coefficient and preserves the same box/contraction inequalities.
The native code checks those integer guards before updating state.

Final coefficient deficits, in Q30 units, are bounded respectively by

    db:319, g:133, rb:393, da:319, ra:321.

These are interval widths plus at most 64 words for the final Q24 floor.
The final Q24 state rounding is nearest with ties upward, adding at most 32/Q.
Thus the uniform one-step error is <=877/Q for the boundary and <=672/Q
for ready. With equal initial represented states and E_0=0,

    E_(k+1) <= (122/125)*E_k + 877/Q,
    sup_k E_k <= 109625/(3Q).

The qualification also propagates the tighter per-input exact integer deficit,
without adjusting it from the observed error. This new profile has extra directed
rounding compared with the earlier Fraction bridge; bit equality to that bridge
is not claimed. Their errors and mutual difference are checked separately.

## Integer safety and proof boundary

The largest direct argument product is (S/2+H)*d <=3S^2/2 <2^49.
The equilibrium numerator is Q*S=2^54. Generic interval products are <=Q^2;
ceiling numerators are <Q^2+Q<2^61. The steady numerator is <=16Q=2^34.
State products are <=S^2 and even the coarse three-term sum is <2^50.
Packed state is <=S*2^32+S<2^57. Denominators are positive, all admitted
checked subtractions have nonnegative operands, and every intermediate fits u64.
The ABI has five arguments and one u64 result, below the six-register SysV
limit used by this emitter. Illegal external words trigger explicit native guards.

These are real-function and integer-program proofs. Source-pinned direct HIA
emission and finite actual machine calls are separately retained. General
all-input x86 refinement, channel generation, matrix projections, gradients,
training and ordinary-request integration remain outside this result.
