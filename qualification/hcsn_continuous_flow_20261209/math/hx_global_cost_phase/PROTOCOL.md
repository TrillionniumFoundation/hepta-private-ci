# Global positive-cost phase reference: pre-execution protocol v1

## Frozen model and finite numerical scope

This create-only reference extends the fixed-financial HX cash-flow control
model. It does not reprice financial debt when the neural intervention boundary
moves, and it does not change any previously frozen source or result.
It implements the theorem's two policy phases for strictly positive stationary
cost: a finite threshold for 0<K<Kmax, and never intervene for K>=Kmax.
No free abandonment action is added.

The fixed source proofs are `hx_global_external_cost_phase.md` and
`hcsn_phase_regular_communication.md`, in addition to the already reviewed
fixed-generator global/local reset proofs. All will be pinned before first
execution. This is CPU scalar float64 code with a few high-precision financial
setup constants inherited from the existing boundary reference. There is no
Torch, optimizer, remote job or dataset.

The API input is the independent coordinate ell=log(K/Kmax). Its authoritative
float64 value is retained, including ell=-1e-200. The displayed float64 cost
Kmax*exp(ell) can round to Kmax near the phase; it is not used to reconstruct
the distance or determine the phase. This is a different numerical input
contract from accepting an already rounded raw K. The reference does not claim
it can recover distance lost by such an external rounding.

Admitted finite input range is -40<=ell<=4, with either ell>=0 or
abs(ell)>=1e-200. The model theorem concerns all positive costs, while the
implementation and qualification make only this explicitly bounded numerical
claim. Reject NaN/Inf, ell outside the range, a negative ell closer than the
declared floor, observation x<=a, nonpositive/nonfinite time, or more than 256
finite-renewal generations. The fixed roster is not adjusted after outcomes.

The generation cap counts only positive elapsed-time terms. In particular
T=256*tau has 256 terms and is accepted by the count guard, while the zero-time
term is omitted. A nonfinite quotient T/tau from a finite huge T is explicitly
refused before applying floor. The pre-execution domain checks include this
endpoint count and 13 declared invalid-input refusals, including the quotient
overflow case; they do not add to the 60 numerical state cases.

## Shapes and roster

`cases.json` fixes three full-HX financial shapes with sigma=.25:

| id | r | delta | gamma | eta | maturity | liquidity |
|---|---:|---:|---:|---:|---:|---:|
| gamma_half | .03125 | .046875 | .5 | 2 | .2 | .01 |
| gamma_one | .046875 | .03125 | 1 | 1.5 | 1 | .01 |
| gamma_two | .09375 | .046875 | 2 | 1.5 | 10 | 0 |

All r/delta/sigma entries and the listed root exponents are exact binary
values. Coupon 6.39, aggregate principal 61.68, tax .27 and recovery .1 are
fixed. Every constructor must verify the conservative recovery/cash domain;
a failure is recorded, not repaired by changing the shape.

Reset/delay are (.12,.05),(.2,.1),(.35,.2), respectively. For each cell fix
x=a+.1 as an independently supplied float64 log observation. Thus x>a>c_zero,
so every finite-threshold initial state is active and no initial event atom
appears. This reference refuses the initial stopping branch; it does not
silently reuse active formulas there.

Each shape uses exactly 20 log-cost cases:
four fixed small-cost values [-36,-20,-8,-2];
three offsets [-1e-6,0,1e-6] around the candidate's recorded log(K0/Kmax);
nine fixed active-side values [-.5,-.05,-1e-3,-1e-6,-1e-12,-1e-18,
-1e-40,-1e-120,-1e-200];
and [0,1e-18,.1,2] for the phase and inactive side.
No duplicate-valued input is dropped. Every resulting exact float64 ell is
sent unchanged to the independent oracle.

Each case reports the finite-time firing density at the three fixed times
[.5*tau,2*tau,7.5*tau]. The exact elapsed-zero generation at 2*tau is omitted.
These times and observations remain fixed while cost is differentiated.

## Stable finite branch

For ell<0 compute Delta=-Kmax*expm1(ell), never Kmax-K.
For c<=0 write y=exp(c) and use the exact polynomial in real powers

Delta = b0*(gamma+1)*y/gamma
      + Bminus*(eta+gamma)*y^eta/gamma
      - T*b0*y^(gamma+1)/gamma
      - T*eta*Bminus*y^(gamma+eta)/gamma,

where T=exp(-r*tau-gamma*a) and Bminus is the positive-exponent coefficient
of the negative-side particular solution. Solve its logarithm in c, avoiding
underflow and the exploding negative homogeneous mode. The root bracket is
constructed monotonically within c<=0.

For c>0 use the frozen full-finite-maturity HX E/E' primitive and K(c), with
the bracket [0,a]. In this range K(a)<0 while the requested cost is positive.
It is not replaced by a simplified debt or Brownian proxy.
The positive-root pricing primitive is the qualified smooth numerical price
map; its model ODE/implicit derivatives are not a claim of literal AD through
every internal floating branch.

Within a declared float64 root-residual tolerance of the matched point,
c=0 may be accepted as the numerical root with that status recorded. This
is a standard finite root accuracy allowance, not clipping negative economic
values. Retain its actual residual and every near-zero relative error.
No price, risk, boundary or phase distance is clipped to zero.

Use Q/y and analytic implicit derivatives to compute the physical boundary
gradient without multiplying an underflowed boundary by an exploding dc/dell.
For c<=0 compute the excess U-F from
exp(-gamma*x)/gamma *
[b0*y^(gamma+1)+eta*Bminus*y^(gamma+eta)].
Do not subtract two large values U and F or their homogeneous coefficients.

## Outputs and derivative semantics

Return the physical boundary B, B^2, continuation excess U-F, original
discounted total event count N, and the explicitly changed readout N^3,
along with their ell derivatives. N^3 is a smooth message for the fixed
gamma>=.5 roster; it is not the original count.

Return the finite-time firing density j(T) and its ell derivative. Use

j(T)=sum h(x+n*a-(n+1)*c,T-n*tau),
j_ell=-c_ell*sum (n+1)*h_z(...),

including both initial-gap and every reset-gap movement. Signed log summation
must handle derivative terms and underflow. Preserve log magnitudes and flags
when a mathematically nonzero quantity rounds to zero. No artificial floor is
introduced.

At ell=0, B has unequal one-sided ell derivatives, and N is not differentiable
for gamma<=1. Return explicit undefined/trace status; do not label a zero
derivative as an ordinary derivative of these raw quantities. For gamma=.5
the N left derivative is unbounded, for gamma=1 it is finite and nonzero.
B^2, U-F, N^3 and finite-time j have derivative zero at the phase. For ell>0,
all these zero outputs have derivative zero. c is absent in the nonintervention
phase, not a large finite negative surrogate.

## Independent oracle

Use 80-digit mpmath reconstruction from exact binary64 financial inputs,
independent original full HX closed-resolvent equations, and high-precision
root solving. Retain independent Kmax and exact ell semantics rather than
substituting the candidate's rounded Kmax.

For the negative branch the oracle may use the independently arranged
identity Delta=F(c)-f_minus/r+F'(c)/gamma
-exp(-r*tau-gamma*(a-c))*F'(c)/gamma, with its cancellation-free negative
F(c)-f_minus/r expression. The stable identity is mathematically shared;
independence comes from original financial reconstruction, separate code,
80-digit arithmetic and numerical differences, not from pretending the
same equation is a different model.

For every finite ell<0 compare first derivatives against high-precision
central differences with step 1e-20*min(1,abs(ell)), remaining strictly on
the active side. The same two independently solved perturbed costs give all
state and firing derivatives. These are reference computations, not the
candidate derivative implementation. At ell=0 use the proven one-sided trace
formulas and explicit regularity classification. Do not use an unconditional
two-sided difference of the nondifferentiable raw outputs.

## Gates fixed before execution

Normalized error means abs(actual-reference)/(1+abs(reference)).
Every nonzero reference retains its relative error, even below the extra
relative gate floor.

| Quantity | Primary gate | Additional relative gate |
|---|---:|---:|
| c for finite branch | absolute <=2e-9 | none |
| Kmax and shape constants | normalized <=2e-10 | <=2e-9 when abs(ref)>=1e-8 |
| B, B^2, U-F, N, N^3 | normalized <=2e-8 | <=2e-6 when abs(ref)>=1e-10 |
| finite ell derivatives of those outputs | normalized <=3e-8 | <=3e-6 when abs(ref)>=1e-10 |
| j and j_ell | normalized <=5e-8 | <=5e-6 when abs(ref)>=1e-10 |
| Logs of nonzero state values/derivatives | absolute <=2e-8 | applies even after value underflow |
| Logs of nonzero j/j_ell | absolute <=2e-6 | applies even after value underflow |
| root equation residual | normalized <=2e-11 | retain all raw relative errors |
| phase/inactive statuses and exact zero composites | exact registered semantics | none |

In all active rows require c<a<x, rho>0, Q/y>0 and positive Delta.
Record underflow counts, maximum ungated relative errors, every root diagnostic
and any failed case. There is no uniform floating precision theorem.

The tiny-value gate is not allowed to hide premature underflow. If an
independent nonzero reference magnitude is at least 16 times the smallest
binary64 subnormal, require a nonzero candidate with the correct sign.
If it is less than half the smallest subnormal, require zero in binary64
and a retained finite log magnitude/underflow flag. Values in the narrow
rounding band retain ordinary errors and logs without a hard zero/nonzero
claim. Every nonzero reference still has the log-magnitude gate above.
This specifically covers gamma=2: N may underflow while N_ell remains
representable; N^3 and its derivative must also be computed independently.

Negative controls:
1. At every fixed ell=-1e-18, compute naive Kmax-K from rounded cost.
   Require it to lose the phase distance while the stable Delta remains positive.
2. At the three phase points require nonzero left B derivative and undefined
   ordinary B derivative. The deliberately wrong all-zero raw-derivative
   classification must disagree.
3. At gamma=.5 and gamma=1 phase points the deliberately wrong claim that raw
   N is C1 with derivative zero must disagree with the independent trace.
4. At the declared matched ell0 and fixed ell=-2, final time 7.5*tau, compare the full
   firing derivative with a control omitting reset-gap multiplicities (n+1).
   Retain all six discrepancies and require at least one relative separation
   >1e-3 where the correct derivative magnitude is >=1e-8.

The matched point in this negative control is chosen before execution to
exercise later births at c approximately zero; it is not selected from
observed derivative magnitudes.

## Source freeze, failure preservation and publication

Pin this protocol, cases, candidate, oracle, qualifier, mathematical source
proofs and recursive reused dependencies in a relative-path manifest after
independent pre-execution review and before first numerical execution.
Results are create-only and include exact source identities and dependency
versions. Keep live setup/case progress and exceptions in a fatal artifact
if execution fails. Nonfinite values are serialized explicitly without
turning a failing check into a pass.

A successful finite roster qualifies this scalar phase interface and its
first-order cost derivatives. It does not qualify arbitrary extreme inputs,
physical-parameter derivatives, GPU code, a nonstationary population,
data quality or training speed. It does not retroactively expand the earlier
strict-local Torch BP network to the new phase.

