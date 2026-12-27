# When a paid status reply may fail

The buyer holds the current feasible probability P, with referral mass
q, and has r unused keys. At most one key may be asked, at total fee
p per attempt, including failures. On failure keep P. Status assignment
and any delivery mechanism are fixed for the evaluation, with no other
side channels. Let rho in (0,1] be a specified service bound. Consider
three contracts on success probabilities b_i conditional on the fixed
world and attempted key.

* Common. All b_i coincide and are at least rho.
* Per key. Each b_i is at least rho but they may differ.
* Average. Only their arithmetic mean is at least rho.

The shift strategy draws a uniform key independently of these choices.
All guarantees are expectations over this draw and reply delivery.
For r=1 successful delivery reveals the label, so the sharp threshold
is p < rho min_y L(P,y) in every contract. Use the current feasible
labels. For r=0 do not ask.

## Impossibility for selective missing replies

When rho <= 1-1/r in the average contract an operator can withhold one
particular key and always answer all others. Let all the others be N.
That key can be D, N or C. The observed history has the same law in all
these worlds under **any** one-key policy, even one that knows which
key is missing. All initially feasible labels are represented. Under
their distribution P the mean squared-loss change from replacing P
by any possibly random forecast Q independent of the label is exactly
E||P-Q||². Thus no such strategy guarantees a strictly positive net
gain. This proof even permits revising P on failure. Under a bound
on the attempt-weighted success rate the same construction uses a
least likely key, asked with probability at most 1/r. Both conclusions
require no observable feature distinguishing these constructed worlds.

## Sharp shift-family test

As in direct_cancel_gate set a=k/(k-1), H=L(P,refer), and shift d in
[0,q] from referral to other possible answers equally on an N reply.
After C additionally project onto its feasible face. A D reply is
exact. For non-referral the N gross improvement is g=a d(2q-d).
For referral it is g-2ad<=0. Face projection cannot reduce improvement.
For common success divide the price by rho first. A positive guarantee
implies positive gross improvement and the least favorable common
success is then rho. The three tests share the following parameters.

| Contract | A | U | F |
|---|---:|---:|---:|
| Common | p/rho | p/rho | 1 |
| Per key | p | p/rho | rho |
| Average | p | p/rho | max(0,r rho-(r-1)) |

For r>1, require both

    g > U
    F H + (r-1)(g-2ad) > r A.

For non-referral the all-N world attains the first threshold. For
referral, one D and otherwise N is worst. In the per-key contract
answer the D with rate rho and the N's always. Under an average bound
the D rate can fall to F while all the N's are answered. Extra D's
can only help since even the first D has rate at least F, all further
D terms are nonnegative and each removes a nonpositive loss term.
For the common contract both worlds use rate rho when evaluating a
positive guarantee. Consequently the conditions are sharp for this
family.

Let K=FH+(r-1)U-rA. Reject K<=0. Otherwise set d to the lesser of q
and T=K/[2a(r-1)]. Require g(d)>U. This is sufficient by substitution.
For necessity g is nondecreasing until q. When T<q, at T the second
inequality's slack is (r-1)(g(T)-U) and is nonincreasing with d.
No d>T can therefore salvage a failure at T. When K<=0 the second
slack at zero is nonpositive and cannot increase.

## Integer realization

Largest-remainder rounding uses D=4096. Let u,n,c sum to D and
L=(D-u)²+n²+c². Use one integer fee f=ceil((p+6/D)D²) and service
s=16 rho. One rounded coordinate differs by at most 1/D and every
partial derivative of the original loss has magnitude at most 2.
Thus the additional allowance of 6/D covers any loss difference
between the exact and rounded baseline. A failure leaves the exact
baseline unchanged. The allowance is an acceptance margin only.

Scale U by D² with rounding upward to z=ceil(16 f/s). Scale A to z
in common mode and to f otherwise. Replace FH in these units by
floor(F L). For r=1 require the minimum rounded integer loss to
exceed z. For r>1 reject z>2D² or nonpositive integer K computed
from these replacements. With Y=2(r-1)k set

    M=Y D u,    W=min(M,(k-1)K),    d=W/(Y D²).

Authorize precisely if k W(2M-W) > (k-1) z Y² D². Rounding U upward
also enters K, but substitution still gives the two sufficient
inequalities for this conservative rounded contract. Final strict
acceptance therefore implies positive expected margin against the
exact prior under the stated service assumption.

For r<=8 we have Y<=42, W<=M<=42 D². The products are bounded by
4(42 D²)² < 2^61. The intermediate mixed sums use fewer bits. Inputs
are little-endian <BBBBHHI for r,k,s,mode,u,n,f on the Linux x86-64
profile. Mode is 0 for common, 1 for per key and 2 for average.
Require 1<=r<=8, k=2 or 3, 1<=s<=16, u+n<=D, n=0 when k=2 and
f<=2D². No out-of-contract input is an approval. Status 0 returns
the eight-byte W, zero for the singleton case. Status 1 refuses and
leaves the output unchanged. Status 100 rejects invalid fields, 102
rejects a wrong input length or short output. No dynamic data or
code is installed on remote hosts. The 12-byte local ABI is not
an end-to-end network price.
