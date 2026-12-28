# Fixed query-conditioned Memory feedback owner, profile V1

Status: prospective. This is a new owner and a new coupled function. The eight
completed feedback-kernel controls remain bound to their original 102 sources,
original protocol and first actual run. They did not execute this owner.

## 1. Exact scope and source lineage

The numerical Cell is the existing two-state HCSN renewal operator. Four Cells
form a fixed eight-coordinate circuit. Each batch updates two Cells by the
existing host exact_integer_step; computation is sequential within the atomic
batch. This profile makes real Rust Memory readouts during every batch. It
adds no HIA implementation, parallel Cell claim, learned feature update,
utility qualification, reward, or foundation-model result.

The original mathematical draft is retained at
hcsn-runs/FEEDBACK_OWNER_INTERFACE_DRAFT_V1.md, 9,047 bytes,
SHA256 dbbbe42c720b1a5a713a57e4e35fc6001209c4944cd554ce01fda8a1fb7a595b.
Runtime's independent draft review is
evidence/memory-feedback-owner-runtime-review-v1/INDEPENDENT_REVIEW_V1.md,
8,858 bytes, SHA256
a5d480f941e88b338908353500b37b812eb290c8702c4ed3e946f24b4a716053.
That review is static; it did not execute this owner.

The actual Memory source is the original pinned HMCELL3 implementation and
compiled builder already used by the eight kernel controls. Its hidden
activation is hard-tanh, with integer half-up rounding implemented by signed
Euclidean division. It is not ReLU. The original raw four-head Q24 readout,
API journal, input bytes, manifest, selected configuration, Rust origin and
exact owned PID remain independently checked before an origin is issued.

DERIVATION_V1.md, SHA256
a9b750e9d8aa63710820bd542d7a40aca14b9d9781737b3c6173123da7eac8aa,
proves the source-bound Memory gain and noise bound.
gain.py at 03b56334f5914337c3e036c53799a7a5de79b3e9, SHA256
fc39565e7f852deb1954185aa65817afc9a1fe87038a9015cda39059dd0a09c7,
provides the pure checker and exact Q24-to-Q12 encoder. Its function identity
names the Memory feedback component. The new owner identity additionally
binds the anchor, convex mixing, full input scope, ages and owner profile.

## 2. The full function of one context

Let \(Q=2^{24}\), \(S=4096\), and \(C=[0,1]^8\).
The fixed Memory artifact defines the continuous reference map
\(u_\theta:C\to[-1,1]^4\), with the Q12 artifact words interpreted exactly.
For a stored Q24 vector \(X\), the actual query is

\[
 q_r=\left\lfloor\frac{2X_r-Q+S/2}{S}\right\rfloor,\qquad
 \mathrm{query}=\mathrm{i16le}(q_0,\ldots,q_7).
\]

The external query is a separately declared eight-word Q12 query.
One real Rust readout supplies four clipped words \(a^{\mathrm{word}}\).
Define the anchor \(a=a^{\mathrm{word}}/Q\). The anchor is an observed constant
of this context, rather than an unobserved ideal-model value. No anchor
approximation term is omitted in the definition below.

Fix \(\lambda=1/4\). The drive is

\[
 d(m)=\tfrac34 a+\tfrac14 u_\theta(m).
\]

Execution combines the actual anchor and actual feedback readout words with
exact rational arithmetic. Biases are \(+d_i/8,-d_i/8\). There is no additional
drive quantizer or floating conversion in this mixing.

The supports are \((1,2),(2,3),(3,0),(0,1)\). Each row has temperature one and
the two original feature vectors \(+\tfrac14 e_{2i+1}\) and
\(-\tfrac14 e_{2i+1}\). The four original five-word local profiles are fixed.
They map C into itself and have local infinity-norm gain at most \(3/4\).

Write \(\mathcal F(v,f,m)\) for the circuit with values from v, routing features
from f, and Memory inputs from m. Its frozen full map is \(F(x)=\mathcal F(x,x,x)\).
A Memory execution has a new execution identity, but is only a materialization
of this same full map. It is not a new parameter generation.

The full map identity binds the complete artifact, manifest, selected
configuration, compiled build, inner and outer encoders, selected four heads,
lambda, actual anchor origin and values, context and fixed local profiles.
The owner offers no artifact, head, lambda or anchor edit method inside a
context. Parameter generation and parameter age both remain zero.

## 3. Joint gain and actual quantization error

The prior source-bound router derivation establishes, on independent inputs,

\[
 \|\mathcal F(v,f,m)-\mathcal F(v',f',m')\|_\infty
 \le \tfrac34\|v-v'\|_\infty+\tfrac3{32}\|f-f'\|_\infty
      +\tfrac3{64}\lambda L\|m-m'\|_\infty .
\]

The new admission checks require the artifact's checker result to obey
\(\lambda L\le1/2\) and \(\lambda\eta_u\le1/(4S)\), in addition to the original
integer gain/noise guards. These imply

\[
 \alpha=\tfrac34+\tfrac3{32}+\tfrac3{128}=\tfrac{111}{128}<1.
\]

For the registered U artifact, the first hidden unit selects coordinate one,
with weight S, and the four output words are \(S,-S,S/2,-S/2\), with zero
biases. Thus \(L=2\) and \(\eta_u\le1/S\). All four heads are real outputs.

The actual local pair, host mixture and host softmax satisfy the existing
fixed-drive error bound \(5/(4Q)\). The two Memory encoding/hidden rounding
terms enter through the proved \(\eta_u\); the raw Q24 readout is clipped and
divided by Q exactly. A completed block therefore has total error

\[
 \epsilon\le\frac5{4Q}+\frac3{64}\frac1{4S}=\frac{197}{4Q}.
\]

The implementation separately retains the independently enclosed fixed-drive
router error and the uniform Memory contribution. Their sum bounds error
against the full continuous reference function. It is not an observed exact
distance to an uncomputed ideal Memory value.

Each request still carries its complete raw logits and clipped words.
A fixture-specific integer identity check may compare returned logits with
U's closed form. It runs only after the real Rust return; its values cannot
replace or feed the owner's actual readout.

The continuous full map has a unique fixed point in C by contraction.
This does not assert that the discontinuous quantized program is itself
Lipschitz, has a unique fixed point, or cannot have a small quantization cycle.

## 4. Three actual clocks and conservative finite horizon

The context clock \(\tau\) counts completed atomic state transitions.
The global owner event sequence and exposures continue across contexts.
At \(\tau\), the batch updates Cells \(2(\tau\bmod2)\) and
\(2(\tau\bmod2)+1\), so \(B=2\) and actual coverage window \(H=2\).

Every coordinate has separately supplied value, feature and Memory ages in
\([0,\min(\tau,2)]\). They need not agree:
\(v_r=x^{\tau-d^v_r}_r\), \(f_r=x^{\tau-d^f_r}_r\),
\(m_r=x^{\tau-d^m_r}_r\). The complete old snapshot is immutable for the batch.
Both Cell results use the same actual Memory readout of m. The first updated
Cell's result is not fed into the second Cell in that batch.

Every context starts from an actual publication of
\(x^0=(1/2,\ldots,1/2)\), with only the honest initial history
\(\{(0,x^0)\}\) and four absent latest-update records.
No synthetic negative-time updates or actual-update records are invented.
Both registered contexts satisfy this independently. No warm transfer from
the first context is covered by this profile.

Let \(x^*\) be this context's continuous fixed point, and
\(r=\epsilon/(1-\alpha)=197/(17\cdot2^{19})\).
Since \(x^*\in C\), the initial infinity-norm error is at most \(1/2\).
Define

\[
 M_k=r+(1/2-r)(111/128)^k.
\]

The three independent old reads have maximum age \(D=2\). Their gains sum to
alpha, so the bounded-age block argument applies to their joint virtual input.
Once every input read comes from states bounded by \(M_k\), each updated block
is bounded by \(\alpha M_k+\epsilon=M_{k+1}\). Waiting D transitions covers
the old inputs; the next H transitions cover every Cell. Unchanged coordinates
preserve the preceding bound. Induction gives the conservative prestate bound

\[
 \|x^\tau-x^*\|_\infty\le M_{\lfloor\tau/(H+D)\rfloor}
                       =M_{\lfloor\tau/4\rfloor}.
\]

This is a context-local coverage claim. Other contexts, lock waits, process
startup and filesystem work cannot be omitted when measuring wall time.
It provides no parallel speedup statement.

The strict \(k=15\) sufficient bound needs no floating numerical solve:

\[
 111^5=16,850,581,551 <63\cdot2^{28}=16,911,433,728.
\]

Thus \((111/128)^{15}<(63/128)^3\) and \(r<2^{-15}\), giving

\[
 M_{15}<2^{-15}+\tfrac12(63/128)^3
        =250175/4194304 <1/16.
\]

The peer chat's handwritten product typo and immediate correction remain in
its original review record; the corrected product above is used here.
The registered horizon is exactly 60 completed transitions per context.
An incomplete transition cannot advance this clock or count toward H.
No extra iteration or threshold relaxation follows a failed endpoint.

## 5. A posteriori diagnostic from actual latest updates

Retain each Cell's latest actual, fully verified and committed update.
Its complete materialized \(v_i,f_i,m_i\), actual Rust origin, query bytes,
actual pair request/response and publication clocks remain retained even
after the ordinary D=2 rolling history prunes older states.

If the current state is x and all four latest records exist for this same
full map, the returned Cell value is still \(x_i\). Hence

\[
 \|F_i(x)-x_i\|_\infty\le
 \tfrac34\|x-v_i\|_\infty+\tfrac3{32}\|x-f_i\|_\infty+
 \tfrac3{128}\|x-m_i\|_\infty+\frac{197}{4Q}.
\]

Dividing the largest residual bound by \(1-\alpha=17/128\) bounds distance to
the continuous fixed point. For Q24 differences \(D_v,D_f,D_m\), the integer
sufficient target check is

\[
 96D_v+12D_f+3D_m+6304\le17\cdot2^{20}
\]

for every Cell. This profile uses full-vector maxima even though the registered
feature has narrower own-ready dependence. It does not silently apply a
lower-dimensional bound to a different feature map.

The numerator is at most \(111Q+6304<2^{31}\); Python uses exact integers.
A future Rust diagnostic requires its own implementation and bounds.

The diagnostic checks private ownership, full map/context/origin identities,
exact query encoding, execution read ages, true response ownership, commit
order, schedule and unchanged latest Cell result. Before all four actual
updates exist, the residual branch is unavailable. Initialization cannot
substitute for an actual update.

The decision is residual-bound pass OR finite-envelope pass.
A conservative residual test cannot veto a valid finite-envelope guarantee.
The main run reaches its fixed horizon before closing, reports both branches
separately, and independently requires the theoretical 60-transition envelope
to meet 1/16. It performs no fixed-point iteration.

## 6. Function drift and query changes

Within a fixed context the complete function is unchanged: \(\nu=0\).
The state-derived query changes as an input of that function, already covered
by the Memory gain and age term. It cannot be charged as a small parameter
edit or reset to obtain additional edit budget.

Changing the external query changes the actual anchor and defines a new full
map. With unchanged theta and lambda its sufficient map-change bound is

\[
 \sup_x\|F_{a'}(x)-F_a(x)\|_\infty
 \le\frac3{64}\frac34\|a'-a\|_\infty .
\]

For the opposite registered anchors this upper bound can be \(9/128\).
The protocol makes no small-drift continuation claim across them. It publishes
an honest cold state under the same continuing owner after the prior context
closes and all governed work is confirmed quiescent. Global exposures, claims,
risk prefix and audit sequence remain.

No learned artifact/head edit is implemented here. Later changes to theta,
lambda, the outer encoder, local coefficients or anchor within a context need
a bound on the complete jointly changed function, both versions and actual
age semantics. Weight distance or a matching current readout is insufficient.
The original active-relative head-edit study is separate and does not
constitute this owner's artifact-adoption result.

## 7. Actual governance and atomic publication

The readout port is privately claimed by one owner. It uses the verified
Rust binary and exact owned-PID runner. It does not call the old builder while
holding that builder's own nonreentrant registry lock.

Lock order is owner, port, input registry, model registry, then host worker.
Inside a held lease, ownership checks do not reacquire the port lock.
Model keys cover the actual anchor and all retained state lineage.
The input grant expressly covers the declared query and this exact
state-to-query derivation. A fixed-query grant is not silently widened.

The same input and model guards are acquired before actual input use and held
through the Memory child, confirmed completion, both actual host Cell uses,
validation and the single Live-object publication. Only then are they released.
Revocation writers acquire the relevant registry lock, so their successful
return follows already governed use.

A readout consumes its label before invocation. Every API request/return,
raw result, attachment, owned PID, wait4 usage, stdout/stderr and unknown prefix
remains recorded. A privately issued origin that the caller later fails to
claim remains in the port. Context changes cannot reset an origin, allocation,
consumed label, unresolved dispatch or global exposure.

Before publication, a failure retains the original state, clock, history and
latest committed records, and poisons the owner. Already performed readouts
and Cell work remain charged. After publication, any journal, guard-exit or
return failure retains the new state and clock and poisons the owner.
It cannot roll back an already published transition.

An in-memory publication stamp is observed after the Live assignment and
before guard release. It records ordering, rather than a durable recovery
transaction or an exact CPU-instruction timestamp. Failure to retain a stamp
does not justify undoing the assignment.

The owned operation has a 45-second logical deadline; each Rust readout has
the original 30-second deadline. A final clock guard runs under held locks
immediately before the Live assignment. This is not a hard real-time
completion guarantee. Exact termination is required before declaring
quiescence; a generic error alone is insufficient.

Controlled local registries and immutable receipts do not grant production
source rights. Risk access remains read-only prefix continuity observation,
with no reserve, refund, reveal, trial creation, statistical approval or reward.

## 8. Counts and evidence boundary

Context initialization, completed state transition and closure/diagnostic
publication are reported separately. The two main contexts require two actual
anchor predictions plus 120 actual feedback predictions. Their Cell backend
performs 240 host pair calls, 120 state transitions, two cold initializations
and two closures. None are HIA calls.

The separate prospective protocol declares bounded failure controls and
their real extra costs. Failures, unattempted remainders and unknown tails
remain preserved. Complete trajectories and request chains are retained;
no old kernel or query trajectory is rerun or reclassified.

A successful finite run would establish an executing, source-bound feedback
path for this profile. It would not establish semantic improvement, online
learning, useful-work rewards, autonomous Cell birth, unbounded organization,
or a combined foundation model.
