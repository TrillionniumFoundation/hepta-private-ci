# Spend only realized loss savings

At an active receiver let p be its probability forecast under
the dense training prior and local feedback. Let q additionally
use the available external increments. For d=q−p, write
c=||d||² and g_y=d_y−p·d. At mixture weight x, the change in
three-class Brier loss for label y is

    L(p+xd,y) − L(p,y) = c x² − 2 g_y x.

This holds exactly before rounding. The worst of the three
possible labels uses the minimum g. Its sign is nonpositive
because the average of g under p is zero. Thus for x>=0 the
maximum possible deficit is increasing, strictly if p differs
from q. We conservatively use all labels even when impossible
given current information. Taking the label equal in law to p
also shows that with zero allowance and no label restrictions
no random prediction distinct from p can be non-worse on every
label in expectation. Its excess averaged on that law would
be the strictly positive expected squared distance from p.

## Exact local admission

Set K=256. Multiply all coefficients by a common positive integer
L clearing the rational denominators of c and g. Put A=Lc,
B=max_y(−2KLg_y), D=LK² and T=floor(D times the current balance).
The worst-case charge at weight k/K fits exactly when

    k(Ak+B) <= T.

If the full weight fits take it. Otherwise A>0 and the largest
admissible integer k is

    floor((isqrt(B² + 4AT) − B) / (2A)).

This follows by completing the square, since 2Ak+B is an
integer. Verify both sides of the discrete threshold. Use
unbounded integers. The integer ledger rounds only the realized
credit toward negative infinity in units of 10^−9. This can
debit up to an additional unit per task. Since the worst charge
fits an integer balance, this rounding cannot overdraw it. The
two ledgers may make different later predictions. Comparing
their balances is valid only on an identical path.

## Timing is part of the guarantee

The credit is the actual loss saved against p on the previous
purchased outcome. Induction gives a nonnegative balance after
every local task and hence cumulative excess loss bounded by the
initial allowance. At zero, a nontrivial move is impossible.
With no prior gains the receiver remains at p forever. A positive
allowance permits losses and guarantees neither a final gain nor
a positive cash flow. The score is a model comparison and cannot
be deposited in a spending account.

Each account blocks further use until its previous purchase
settles. For p=(1/2,1/2,0), q=(1,0,0) and allowance 3/2, a full
move spends the entire allowance if the second class occurs.
Two such pending decisions issued against the same free balance
violate the bound when both settle adversely. Reserving worst
charges or withholding the second decision avoids this failure.
No timeout cancellation entitlement is assumed.

## Distinct service exposure

Each occupied service epoch costs at most 644 application bytes.
A node of degree d pays half of its incident bytes, at most 46d
per epoch, including incoming and outgoing traffic. At a byte
price of 1/100000, reserving 13 healthy epochs separately requires
0.00598d per endpoint and 0.08372 for the entire panel. One failed
uplink reduces the two incident nodes' allocated costs by 21
bytes each. Initialization, the same local purchases and any
setup costs are separate. We do not move funds among participants
or allow an unrealized gain to reduce this advance service budget.
The service horizon is specific to this benchmark and enforced.
A longer run would need new authorization.