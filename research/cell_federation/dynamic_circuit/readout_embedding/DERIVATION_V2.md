# A sparse contractive circuit can preserve an arbitrary learned readout — V2

Status: a constructive mathematical result, not a new model run or an extension
of the currently qualified HMCELL3 feedback profile. This note separates
input/output approximation from convergence of internal circuit state.

## Fixed-point construction

Let C=prod_i [a_i,b_i] be a nonempty closed bounded box in R^K,
with finite a_i<=b_i, w_i>0, and
||z||_w=max_i |z_i|/w_i. Let A be a fixed real sparse matrix satisfying

    |A| w <= kappa w,                 0 <= kappa < 1.

For any measurable h:X->C, define the query-conditioned circuit

    F_h(x,s) = Pi_C( h(x) + A(s-h(x)) ),       s in C,

where Pi_C clips each coordinate to its interval in C. Then F_h maps C into C,
is kappa-contractive in s in the same weighted maximum norm, and its unique
fixed point is exactly h(x), for every x.

Proof. Coordinate clipping is nonexpansive in the weighted maximum norm.
Consequently

    ||F_h(x,s)-F_h(x,t)||_w
      <= ||A(s-t)||_w <= kappa ||s-t||_w.

The finite box is complete in this norm. Substituting s=h(x) gives
Pi_C(h(x))=h(x). The contraction theorem supplies uniqueness and convergence.
The entries of A can be nonzero on the prescribed sparse communication graph;
this is a coupled construction, although A=0 is also allowed.

This is an existence statement. The value h(x) has to be learned and evaluated.
Injecting it into the circuit does not solve that learning problem or reduce
its cost. In particular, the construction does not make the current fixed
Memory basis universal, select the best teacher, or create task-utility labels.

## Exact whole-map drift implication

Keep A, C and w fixed. For two readouts h and h', nonexpansiveness gives

    sup_(s in C) ||F_h'(x,s)-F_h(x,s)||_w
      <= ||(I-A)(h'(x)-h(x))||_w
      <= (1+kappa) ||h'(x)-h(x)||_w.

Their fixed points differ by exactly h'(x)-h(x). A generic fixed-point drift
bound delta/(1-kappa) is therefore sufficient but can be loose for this family.
These are statements about whole maps at the same external query x, not about
renaming an owner context or comparing two unrelated queries.

A uniform-over-query drift budget requires a uniform bound on h'-h over the
registered query domain. An L2 approximation result alone cannot supply it.
If A changes, an additional term must account for (A'-A)(s-h(x)); the displayed
bound cannot be reused without that term. Changing the box or clipping profile
also changes the contract.

## Statistical approximation and physical computation

Assume the target f*:X->C and an estimated readout h_n:X->C satisfy

    E ||h_n(X)-f*(X)||_2^2 <= r_n.

For example, coordinate projection of the growing-basis estimator in the
separate reviewed derivation cannot increase its squared Euclidean distance
to a target in C. All sampling, basis, finite-precision and representation
assumptions of that derivation still apply.

Within one fixed n and query, consider synchronous physical iterations in C
whose error from this exact F_(h_n) at each step is at most epsilon_n in
||.||_w. Let E0 bound the actual initial distance from h_n(X), uniformly in the
registered query domain, before outcomes are observed. After t_n steps,

    ||s_(t_n)-h_n(X)||_w <= b_n,
    b_n = kappa^(t_n) E0
          + epsilon_n (1-kappa^(t_n))/(1-kappa).

The recurrence follows by adding the physical error to the contraction bound.
Since ||z||_2 <= ||w||_2 ||z||_w, Minkowski's inequality gives

    E ||s_(t_n)-f*(X)||_2^2
       <= ( sqrt(r_n) + ||w||_2 b_n )^2.

The cross term must be retained; the estimator error and execution error are
not assumed independent or orthogonal. For fixed K,w and kappa<1, sufficient
conditions for consistency are r_n->0, kappa^(t_n)E0->0, and epsilon_n->0.
At kappa=0 one physical step suffices for the contraction term to vanish;
t_n=0 remains the actual initial state case.

This displayed iteration bound is for the stated synchronous fixed-readout
execution. Delayed asynchronous updates and in-flight parameter changes need
the separate coverage, state-age, parameter-age, common-norm and map-drift
conditions. No measured number of physical steps is asserted here.

## Distributed cost and growth

A sparse implementation evaluates h_i(x) locally and shares h_j(x) with the
neighbors that use it whenever that readout changes, including a new external
query x even if model parameters stay fixed. State messages s_j are needed
for each circuit iteration. The arithmetic per iteration is O(K+|E|), where E is the represented edge set;
state message count is O(|E|). Readout evaluation and any changed neighbor
readouts add their own costs.
A sparse graph alone does not bound wall time, tail latency or fair scheduling.

If K or the weights grow, the factor ||w||_2 must stay in the physical-error
account. A uniform maximum-norm error does not imply a dimension-independent
global squared Euclidean error. This matters when adding cells or output
coordinates; increasing basis size at fixed K is a separate limit.

## Relation to the present implementation

The result answers a narrow architecture question positively: contraction of
query-conditioned internal state does not by itself limit the class of fixed
point input/output functions, provided the readout class can approximate them.
The ability and cost of learning that readout remain the main problem.

The affine-centering-plus-clipping family above is not the exact fixed
four-cell route/Memory/local-operator profile currently qualified by native
gain extraction. Its clipping, offsets, numeric errors and provenance would
require their own native implementation and matching checks. It is not
covered by copying an existing gain digest or by treating a successful old
control as an execution of this construction.

No BP, model prediction, experiment, reward, production activation or wall-time
speedup is established merely by this proof.
