# An on-device acceptance rule after the first reply

The buyer retains its first forecast P=(q,n,c), a remaining-key list of
length r and the metadata flag that restricts decline. Ask no further
question after a departure or when r=0. Otherwise let k be the current
number of possible answers, 2 if decline is excluded and 3 otherwise.
An accepted additional status costs p nonnegative unhalved multiclass
Brier units in total. This includes the expected operational scope only
when the accepted query is always answered at the agreed price and the
underlying statuses remain fixed. Previous expenses are sunk.

## Conditional protection

If r=1 every possible answer can be learned by asking. Buy precisely if

    p < min_y L(P,y),

over the still possible labels. This is pathwise safe. If r>1 a
deterministic query at any known index can return N with every label
still feasible. Against P as a distribution over those labels, any
new forecast has a nonnegative mean loss change because squared loss
is proper. Some label has no improvement. A positive pathwise net
guarantee for **one** additional query is therefore impossible. The
same applies to every realization of a randomized query if that
realization must have a positive guarantee.

Now assume a concealed uniform draw among remaining keys, independent
of their already fixed statuses. A D reply yields the exact answer.
On N shift d from referral to the other k-1 allowed answers equally,
0<=d<=q. On C also project to the still possible face. Put a=k/(k-1)
and H=L(P,refer). Against a non-referral answer the N reply gives
a gross improvement g(d)=a d(2q-d). Against referral it gives
g(d)-2ad. Face projection can only improve these values because on a
face the removed components are zero and the remaining mass is shifted
uniformly. The all-N world realizes g(d) and one-D with otherwise N
realizes h(d)=[H+(r-1)(g(d)-2ad)]/r. Further D's only help. Thus
min(g,h) is attained. The guard uses strict inequality, including
at price zero.

Define T=(H-p)/(2a(r-1)). A strict margin is possible in this entire
shift family exactly when

    H>p  and  g(min(q,T))>p.

Indeed H<=p excludes it since h(d)<=H. For positive T set d=min(q,T).
The identity r(h-p)=(r-1)(g-p)+2a(r-1)(T-d) shows sufficiency with
this d. For necessity g increases on [0,q] and h decreases. If
T>=q and the test fails, g never beats p. Otherwise g<=p for d<=T
and h<=h(T)<=p for d>T. No optimizer or square root is needed.
This choice certifies acceptance but need not maximize the guarantee.
The older discrete grid and the unrestricted one-read dual provide
comparisons. For arbitrary forecasts the new test is sufficient only.

## Integers and quantization

Round an incoming simplex vector to counts summing to D=65536 with
largest remainders and stable label order. Zero entries stay zero.
Write u for the referral count, L=D²H for its integer loss, B=10000
and f=Bp for the integer fee. For r>1 write

    V=2(r-1)kBD²,   W=min((k-1)(BL-fD²), (V/D)u).

Require BL>fD² before subtraction. The test is

    k W (2(V/D)u-W) > (k-1) f (V/B) V.

W/V is the constructive shift on acceptance. For 2<=r<=4096 and
0<=f<=2B we have V<2^60, 0<=W<=V. Both products are bounded by 6V²,
and the implementation promotes factors before multiplication.
The one-key case compares integer losses against the fee directly.
Invalid input, out-of-contract price or unresolved schema produces
an error, never an approval. The local kernel returns a decision,
not a transmitted status or forecast. It receives five unsigned
32-bit fields with the third count inferred.

Each coordinate changes by at most 1/D. Since each partial derivative
of squared loss on the simplex is at most 2 in absolute value, the
loss changes by at most 6/D<1/B. We report changes from quantization
at the original fee as diagnostics. For an actual comparison against
the unrounded P use the integer gate at f+1 and the shifted **quantized**
forecast. Its strictly positive expected margin covers the discrepancy.
Declining leaves the unrounded P intact. Native timing excludes conversion
from raw input, forecast construction, transport and tool execution.

## Costs outside the ideal response model

No extra message or second-key status is needed to run this decision
if the buyer already knows the remaining keys, price schedule, validity
and first reply. Discovering a quote, establishing a connection, losing
responses, retries or changing the task are extra costs. If successful
delivery is independent of the concealed choice with probability rho
and a failure retains P, an attempt costing p even on failure has
expected improvement at least rho G-p for gross guarantee G. It is
strictly worthwhile under this bound exactly if rho G>p. Selective
failures can invalidate this formula. For example on a world with one
D and remaining N, dropping the D replies deletes the only positive
contribution and leaves nonpositive gross gain. Without an applicable
delivery bound, a model of failures or a suitable fallback the local
test alone is insufficient. No decentralized deployment is assumed.
