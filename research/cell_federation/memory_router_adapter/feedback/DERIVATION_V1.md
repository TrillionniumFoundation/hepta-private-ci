# HMCELL3 state feedback: continuous gain and integer perturbation

## Status, scope and source boundary

This is a prospective mathematical and interface design. No new Memory model,
Cell, HIA call, control case or training update was executed to write it.
The nine cold-query controls retain their original source and evidence.
They held each Memory drive fixed inside a context. They did not exercise
the state feedback function defined here.

SOURCE_MAP_V1.json binds both the actual compiled Memory API at 02690b6 and
the current integration API at bb45a81, plus the existing router and projection.
The current API factors the same integer hidden/readout arithmetic into
hidden_q12 and readout_from_hidden_q12 and adds test-only counters and other
head interfaces. The retained builder binary uses the older, fully bound API.
A future execution must name which binary actually ran.

The continuous map below is defined by the actual signed Q12 weight words.
It is not the pre-quantization floating training model. Any comparison with
floating training parameters needs an additional, separately justified bound.

## 1. Actual operator and proposed state encoder

Let S=4096, Q=S^2=16777216 and C=[0,1]^8. There are four real selected output
heads, numbered 0 through 3. A padded port coordinate is not a real head.
HMCELL3 accepts 1..512 inputs, 1..1024 hidden units, and 1..32 output bits;
the finite feedback profile below fixes input dimension 8 and at least 4 heads.

For a general fixed affine encoder E(m)=T m+c, require E(C) subset [-1,1]^d.
For every row a this can be checked exactly by

    |c_a + (1/2) sum_r T_ar| + (1/2) sum_r |T_ar| <= 1.

This is a domain condition, not just a sampled encoder output check.
Clipping an otherwise out-of-domain encoder would define a different map.
Any external query/context that changes c or T is part of the version.
A manifest encoder digest alone supplies no Lipschitz or domain guarantee.

The proposed initial feedback profile is E(m)=2m-1 coordinatewise.
For an actual Q24 coordinate X in [0,Q], construct the raw signed i16 word

    q = (2*X - Q + S//2) // S,

using floor/Euclidean division, including negative numerators. This is
nearest-half-up for S E(X/Q), is in [-S,S], and has normalized error <=1/(2S).
The eight words are serialized as signed little-endian i16, in state order.
This is a new outer state-to-query profile. The retained Rust builder still
requires its original identity-i16le Q12 encoder/preprocessor digest; it
receives the already materialized q bytes. The complete feedback version
must additionally bind this outer encoder and its materialized source state.
Neither the compiled inner digest nor the cold-query owner performs that
new state-to-query computation or grants its authority.

Write the first-layer artifact words as w1_aj and bias words b1_j.
Write selected head words as w2_jk and bias words b2_k. The actual Rust path is

    acc_j = S*b1_j + sum_a q_a*w1_aj
    H_j   = clamp((acc_j + S//2).div_euclid(S), -S, S)
    ell_k = sum_j H_j*w2_jk + S*b2_k
    uhat_k = clamp(ell_k, -Q, Q) / Q.

The last quotient is an exact rational, not another rounding.
MemoryCellModelPortV1::execute first clips at +/-8Q; clipping its output again
at +/-Q gives the same selected drive. Its threshold bits and all-zero
prediction vector are excluded. The finite protocol uses the raw predict_q12
path, so it must not add execute's Q24-to-Q12 conversion a second time.

Define A_ja=w1_aj/S, a_j=b1_j/S, B_kj=w2_jk/S and b_k=b2_k/S.
The ideal continuous function of the same artifact is

    h_j(m) = clip(A_j E(m)+a_j, -1, 1)
    u_k(m) = clip(sum_j B_kj h_j(m)+b_k, -1, 1).

All affine and dot-product units now agree with the actual artifact.
Bias words are genuine coefficients; no extra trainable bias is invented.

## 2. Checkable gain and quantization bounds

For the general affine encoder put

    l_j = ||A_j T||_1
    L_k = sum_j |B_kj| l_j
    L   = max_{k=0..3} L_k.

The infinity-norm gain of u on the whole domain C is at most L:
affine composition has row-sum gain l_j, hard-tanh is nonexpansive,
and the head and final clipping give the displayed weighted sum.
This uses the full encoder matrix, including its state coordinate selection.
It does not replace ||A_j T||_1 with a current-point Jacobian.
An independently proved, identically saturated hidden unit can use l_j=0,
but the finite profile deliberately uses the unpruned bound.

For legal quantized states put t_j=||A_j||_1. Input rounding followed by
the actual hidden rounding gives

    eta_j = min(2, (t_j+1)/(2S))
    eta_u = max_{k=0..3} min(2, sum_j |B_kj| eta_j)
    ||uhat(m)-u(m)||_infinity <= eta_u.

Indeed the input error contributes t_j/(2S), the hidden round contributes
1/(2S), and clipping is nonexpansive. Two values in [-1,1] differ by at most 2.
The head dot and head bias are exact Q24 arithmetic. The bound assumes no
unrecorded floating conversion, extra bias rounding or thresholded-bit feedback.
Input and hidden errors are counted once each. Training float-to-word error
is not silently included in this execution perturbation.

These bounds are sufficient and may be conservative. For example, when every
first-layer weight in a column is divisible by S, its integer hidden divide
has no remainder, so its hidden rounding contribution is actually zero.
The registered profile retains the general eta_j rather than changing a
budget after examining a trajectory.

A physical rounded map need not have gain L. In the one-unit fixture w1=S,
w2_0=S, E(m)=2m_1-1, take adjacent Q24 states

    X_low = Q/2 + S/4 - 1,   X_high = Q/2 + S/4.

Their encoded q values are 0 and 1, so the first drive jumps by 1/S across
a state difference 1/Q. Its finite-grid gain is at least S=4096, whereas
the continuous ideal drive has gain 2. A valid claim is ideal gain plus
bounded perturbation, not a pure Lipschitz claim for the staircase.

## 3. Closed-loop gain with three independently aged inputs

The existing two-port router has the full-domain bound

    ||G(v,f,u)-G(v',f',u')||_infinity
    <= (3/4)||v-v'|| + (3/32)||f-f'|| + (3/64)||u-u'||.

Keep its prepared local coefficients, fixed supports, temperature 1 and
own-ready feature pair +/-1/4. Introduce one fixed rational 0<=lambda<=1,
and biases (+lambda*u_i/8, -lambda*u_i/8). Lambda is part of the full version.
Lambda=1 is the existing projection. Any other value needs a distinct outer
profile; the original Rust readout receipt must retain its original projection
fields and cannot be rewritten to say it applied that new coupling.

Define Ftheta(v,f,m)=G(v,f,lambda*u_theta(m)).
The value input v, feature input f and Memory input m are independent vectors
in C; each may itself be assembled from different retained history positions.
The common maximum norm on the three-input product yields

    alpha_theta = 27/32 + (3/64)*lambda*L
    epsilon_theta = 5/(4Q) + (3/64)*lambda*eta_u.

The first expression bounds the ideal map's joint gain.
The second bounds one successful physical step relative to that ideal map.
The original probability certification may still refuse; there is no fallback.
For comparisons of two physical steps, the perturbations add, at most
2*epsilon_theta under a common bound.

Consequently lambda*L < 10/3 is sufficient for ideal contraction.
It is not a generally necessary condition. Bounded logits alone, valid
artifact dimensions, and a frozen-head edit bound do not establish it.
A useful target also needs epsilon_theta/(1-alpha_theta) below that target.

For asynchronous use, retain all three materialized vectors and their actual
coordinate clocks. If each read age is at most D and every cell is updated
within H completed transitions, the same window proof applies with this
new common alpha and epsilon. Independently aged Memory input cannot be
replaced by current state or by the existing feature read without a binding.
The full executed artifact/encoder/coupling version must have its own
parameter-age bound P. Current logical and actually executed versions differ.

Fixed-artifact contraction gives a unique *ideal* fixed point in C.
It gives a bounded asymptotic physical error, not a unique integer fixed point.
For example the scalar map clip(1/(2Q)-x/2,0,1) is a 1/2 contraction.
Q24 half-up output sends 0 to 1/Q and 1/Q to 0. This two-cycle is an exact
illustration of the quantization limit, not a claim about a measured HCSN run.

## 4. A small exact integer admission profile

For E(m)=2m-1 and no saturation pruning let

    R_j = sum_{a=0..7} |w1_aj|
    G_k = sum_j |w2_jk| R_j
    J_k = sum_j |w2_jk| (R_j+S).

The simple, conservative conditions

    lambda*G_k <= Q,   lambda*J_k <= 2Q,   for every selected head k

imply lambda*L<=2 and lambda*eta_u<=1/S.
They imply the *common*, predeclared constants

    alpha_star = 15/16
    epsilon_star = 5/(4Q) + 3/(64S) = 773/67108864
    r_star = epsilon_star/(1-alpha_star) = 773/4194304 < 1/16.

The J inequality uses the uncapped upper bound for eta_j, so it remains
sufficient when the min(2,...) terms could have improved it.
First-layer and head bias words are excluded from R/G/J gain sums, but
must be included in any functional edit comparison.

Check these rational inequalities on the decoded signed integer words.
Widen i16 before abs: abs(-32768) must not overflow.
For the full HMCELL3 dimension limits G_k<=2^49 and
J_k<=2^49+2^37. For a reduced lambda=p/q with 0<=p<=q<2^64,
cross-products fit u128. The executable profile restricts reduced p and q
to less than 2^32, so p*drive/(8Qq) also fits the existing router's 64-bit
fraction numerator/denominator guards. Those exact guards still apply.
The finite profile has only 8 inputs and smaller bounds. No floating
epsilon is used to relax an equality.

The familiar unit fixture has R=S, selected head absolute sum at most S,
so G<=Q and J<=2Q, exactly on both sufficient boundaries.
A nonlinear two-unit example uses the same input coordinate with w1=S
and hidden biases -S/2,+S/2. Its selected head columns are

    (S/2,S/2), (S/2,-S/2), (S/4,S/2), (-S/2,S/4).

Each obeys the same two budgets. Hard-tanh saturation makes these heads
nonlinear; the constraints have not reduced the class to constant outputs.

A high-gain example w1=4S and w2_0=6S has L=48 and eta_u<=15/S.
It fails at lambda=1, but lambda=1/24 gives lambda*L=2 and
lambda*eta_u<=5/(8S), hence satisfies the same common profile.
This preserves the raw Memory function and limits its feedback strength.
It does not preserve the magnitude of its influence on the circuit.

## 5. An actual-source counterexample to unguarded feedback

Use the high-gain artifact above, with four real heads and heads 1..3 zero.
Let row 0's own-ready coordinate be x near 1/2, and hold its two peer-ready
values at 1 and 0. Those peers are cells 1 and 2, exactly its registered support.
Near the center u_0(x)=48(x-1/2), before any clipping. Its router gap is

    s_0(x) = (x-1/2)/2 + u_0(x)/4 = (25/2)(x-1/2).

The row-0 ready output derivative at x=1/2 is therefore (25/8)*d_a.
The original query run's retained first row-0 request (Q01 EVENTS sequence 26)
contains the exact coefficients

    (db,g,rb,da,ra) = (11316612,170811,1120286,11930877,3731867).

These existing Q24 words, their full original stream digest and source
identity are bound in SOURCE_MAP_V1.json. No call was replayed.
In particular d_a=11930877/Q, and the derivative is exactly
298271925/134217728 > 2. This avoids an unproved assumption about the
Float64 coefficient preparer's last-bit error.

Thus the actual-source continuous composite is not a contraction in the
specified maximum norm, despite valid artifact words, bounded drive and
contractive local cells. This does not prove divergence of every trajectory
or rule out another norm.

At x=1/2 +/- 1/S the actual encoder gives q_1=+/-2,
hidden H=+/-8 and raw selected logits (+/-196608,0,0,0).
These literal predictions are registered for future real Rust calls.
They have not been observed in this derivation.
No weight drift is needed for this failure: one fixed, high-gain artifact
already defeats an unguarded reuse of the old fixed-drive alpha.

## 6. Editing and expressivity within a feedback contract

For frozen first-layer words and fixed encoder, selected head edits satisfy

    Delta_u <= max_k min(2, sum_{j including bias} |Delta w2_jk|/S).

This is the same-input uniform function bound implemented by the actual
head_edit_bound API in Q24 integer units. It also bounds the ideal
continuous drive because every ideal hidden activation has absolute value
at most 1 and the bias activation is exactly 1.
One current-query readout difference is not a substitute.

If lambda also changes, a valid uniform ideal circuit drift bound is

    nu <= (3/64) [ min(lambda_old,lambda_new)*Delta_u
                  + |lambda_new-lambda_old| ].

Both complete endpoints must meet the common gain and perturbation limits.
The bound is over all independent v,f,m, not only the diagonal/current point.
A first-layer or encoder change invalidates the old frozen-head comparison;
it needs a new full-function comparison and new source-bound gain calculation.
Weight distance by itself is not a function drift argument.

For the same H/D/P semantics as NATIVE_TRACKING, adjacent full-map drift
at most nu gives the sufficient long-run envelope

    limsup error <= {[(H+alpha*D)/(1-alpha)+P]*nu + epsilon}/(1-alpha).

Here nu is a function drift, not a fixed-point drift. The latter is at most
nu/(1-alpha). With D=P=2 and the common profile above, target 1/16 gives

    nu_max,H = 261371 / [1073741824*(H+2)].

Thus H=4 permits the conservative selected head column l1 edit of at most
3 integer words per completed transition; H=2 permits at most 5.
These are sufficient uniform limits, not necessary accepted changes.
The older 22/33-word frozen-drive limits do not apply to this feedback profile.

Always compare a complete proposal to the active endpoint. For H=4, a +3-word
head edit passes but a +6-word endpoint fails, although the latter is only
+3 from the pending proposal. Repeated staging cannot spend the budget again.
At the center hidden activation, all three endpoints can have the same
current readout 0 while their feedback functions differ elsewhere.
The frozen-drive canonical bias alias therefore cannot be reused to decide
whole-feedback-function equivalence. Exact selected function identity or a
valid uniform zero bound needs a separate policy, preserving pending work.

For fixed features, G and J constraints are weighted l1 constraints on each
selected head. They can be imposed during a head fit or checked after an edit.
The final quantized artifact must pass again; pre-quantization feasibility
does not guarantee integer feasibility. The constraints leave hidden nonlinear
features, head biases, and unused output heads available, but that is a
capacity statement, not evidence of semantic usefulness or improved learning.
Unselected heads still belong to the authenticated complete artifact.

Feature expansion needs a new comparison: the old head-bound API requires
identical dimensions and first layer. Zero outgoing selected weights on added
features can preserve this feedback function, but source/configuration and
ownership changes still require an explicit version transition. A gradual
nonzero ramp must charge its whole-function drift. This note implements
neither that ramp nor online feature learning.

These constraints are independent of whether an optimizer used BP, a direct
head edit, or a constrained solve. They do not prove task improvement or a
training-time advantage. Dynamic feedback also incurs a real Memory forward
readout per materialized input (potentially shared by a frozen batch); that
cost and source checks cannot be omitted from a later performance comparison.

## 7. Required future owner boundary and diagnostic

The existing Memory origin binds one input/readout. Endogenous feedback needs
an artifact/encoder/coupling version and a separate per-transition raw readout.
It must not treat every state-dependent readout as a newly trained artifact,
reuse the old frozen-drive stage alias, or reset risk/origin accounting.

Before any real readout or Cell dispatch, the actual source/input guard must
cover the declared model and materialized Memory input. Retain the original
raw query, raw logits, selected drive, full source/profile identity and
request/return records. Source digests and a normal execution receipt do not
grant authority. Unknown completion poisons the governed path and does not
permit retry or reuse before confirmed quiescence.

One batch uses one frozen prestate and explicit independently aged v/f/m.
Only complete checked returns may publish one new state/version. Retain
latest actual materialized inputs even beyond the ordinary short D history
if a stopping diagnostic still relies on them.

For a current snapshot x and each cell's latest actual committed update,
a valid fixed-version residual is

    rho_i <= (3/4)||x-v_i|| + (3/32)||x-f_i||
             + (3/64)*lambda*L*||x-m_i|| + epsilon_star,
    ||x-x_star|| <= max_i rho_i/(1-alpha_star).

Coordinate restrictions need an actual support/encoder proof. In particular,
own-ready-only feature dependence does not make a global Memory encoder
own-ready-only. An old artifact update requires its additional full-map
difference in the residual. All records must refer to the actual executed
version, and workers must be confirmed quiescent before the snapshot is used.

The old 78/52 cold-query fallback used alpha=27/32 and a smaller error.
It cannot be reused. A feedback fallback must use this profile's new alpha,
epsilon and local transition clock. With a fresh center and fixed version,
the conservative block envelope is
r_star+(1/2-r_star)*alpha_star^floor(t/(H+D)).
The finite protocol here does not run a new closed-loop trajectory.

## 8. What this closes and what remains

The derivation supplies a source-mapped, integer-checkable sufficient gain
and perturbation gate; a valid high-gain counterexample; and explicit
constraints for functional editing with real Q12 weights.
PROTOCOL_V1.json registers a finite kernel/guard qualification before any
new execution. It uses actual Rust readouts where it claims raw predictions.

A live feedback owner, production input authorization, state-to-query
dispatch, native Memory/routing lowering, useful learned features and task
utility remain separate work. There is no claim of training acceleration,
a semantic neural circuit, automatic organization, or a foundation model.
