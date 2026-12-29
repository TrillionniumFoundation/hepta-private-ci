# Scaling Cell circuits with bounded feedback and explicit coordination — V2

## 1. Scope

More users can supply more data and compute, while more Cells supply more state and parameters. Stable feedback, useful learning and a coherent shared representation require additional conditions. This note gives a dimension-uniform sufficient bound for a circuit family, a controlled growth argument and a coordination counterexample. It is a mathematical design result; no additional model, distributed run or benchmark is represented as executed here.

The dynamic-circuit V2 and birth/retirement V2 documents supply the finite-time tracking and single-birth conditions used below. A numerical gain checker verifies its supplied matrix; the gain bound must still match the actual operator on its invariant domain.

## 2. Dimension-uniform numerical conditions

For each finite N of scheduling blocks, let X^(N)=product_i X_i be a nonempty complete invariant product domain, with a norm on each block. Choose w_i>0 and ||x||_w=max_i ||x_i||_i/w_i. Suppose every time/version map F_t^(N):X^(N)->X^(N) satisfies

    ||F_t,i^(N)(x)-F_t,i^(N)(y)||_i
       <= sum_j A_t,ij^(N) ||x_j-y_j||_j,
    A_t,ij^(N)>=0,
    sum_j A_t,ij^(N) w_j <= kappa w_i,
    0<=kappa<1.

Substituting ||x_j-y_j||_j<=w_j||x-y||_w proves contraction in the same weighted block norm. Completeness and invariance give a unique proxy fixed point for every finite N and fixed t.

Suppose the actual asynchronous implementation meets the same constants H,D,P,epsilon,delta for every N: every required block updates in every H-transition window, state age is at most D, parameter age at most P, numerical discrepancy at most epsilon, and uniform ||F_(t+1)^(N)-F_t^(N)||_w at most delta. The dynamic-circuit V2 theorem then applies with B=H+D and

    R = epsilon/(1-kappa)
        + (B+P) delta/(1-kappa)
        + B delta/(1-kappa)^2,
    E_k <= R + kappa^k (E_0-R)_+.

The radius R has no explicit N under the enumerated uniform constants. A dimension-uniform finite-time envelope also requires E_0^(N)<=E_init<infinity for the entire compared initial history; then E_k^(N)<=R+kappa^k(E_init-R)_+. Without this additional hypothesis, a common finite horizon does not follow. For example, take X_i=[0,i], unit weights, F_i(x)=x_i/2, simultaneous updates and x_i=i. The radius is zero and all update constants are uniform, while E_0^(N)=N and the error after k updates is N/2^k. This is a symbolic counterexample, not an executed trial. The equations do not establish that a particular implementation can maintain the stated constants. Uniqueness concerns the continuous proxy; quantized actual updates can have bounded cycles.

For comparison in physical coordinates across N, also require 0<w_min<=w_i<=w_max<infinity independent of N and a common unit convention. Otherwise a fixed weighted error can hide growing physical-coordinate error. Actual outputs need their own relation between state discrepancy and task error.

## 3. Fairness and communication resources

If at most b of N required scheduling blocks update per logical transition, coverage in every H-transition window requires bH>=N, hence H>=ceil(N/b). With fixed b, growing N changes the tracking budget through H. If b grows proportionally with N, this counting obstruction disappears, while required processing and communication resources also grow. A block can contain several scalar states: the existing fixture has four two-state Cells, hence four scheduling blocks.

For a sparse family with at most d incoming edges per block and at most s bytes per edge per logical round, fixed d,s give at most N d s total and d s per-block incoming payload per round. Headers, retries, synchronization, encoding, validation and physical network placement add costs. Bounded incoming degree does not bound outgoing degree: a shared upstream Cell can still have a fan-out bottleneck. Bound both relevant directions or provide a measured multicast/cache design.

Every physical link must support its own message rate times full message size. Aggregate capacity does not repair a saturated individual link. Local circuits and hierarchical interfaces can reduce distant traffic, but every level needs numerical, version and source contracts. A central owner, chain transaction or global barrier traversed by every raw activation creates a centralized rate limit. Finite version/task/outcome settlement records can be batched separately from internal activations, using existing standard integrity mechanisms. Consistent recording alone does not identify usefulness.

The small dense native gain profile is a bounded numerical primitive. A large sparse implementation requires its own sparse representation, degree and message bounds, physical placement and distributed scheduling evidence.
## 4. Controlled growth and finite-prefix convergence

At one birth, extend F on X to G(x,z)=(F(x),g(x,z)) on X times Z. Assume the same contraction factor kappa in a common extended weighted norm, and exact preservation of the old component functions, inputs and update schedule. Zero outgoing influence from the new coordinate makes the old projection of G's unique fixed point equal to the old fixed point. It also preserves the old execution trajectory when the initial old states and retained histories, actual numerical old update kernel, old inputs and update schedule, and actual stale-read/version choices are identical. New-block scheduling must leave those compared old transitions unchanged. Equality of the continuous proxy and an error bound alone permits different numerical trajectories. A gain matrix equality alone does not establish this functional equality.

Let F_new on the same extended domain be another kappa-contraction with

    sup_v ||F_new(v)-G(v)||_w <= delta_birth.

For their fixed points z_new and z_cold,

    ||z_new-z_cold||_w
       <= ||F_new(z_new)-F_new(z_cold)||_w
          + ||F_new(z_cold)-G(z_cold)||_w
       <= kappa ||z_new-z_cold||_w + delta_birth.

Thus ||z_new-z_cold||_w<=delta_birth/(1-kappa). The same weighted bound holds for the old-coordinate shift. An old output that is L-Lipschitz in that state shifts by at most L delta_birth/(1-kappa). This bounds proxy output stability, not outcome benefit.

For successive births, keep nested old coordinates, consistent weights and kappa, initialize zero outgoing influence at every birth, and let delta_n bound the complete activation discrepancy, including all intervening learning or routing edits. An edge or parameter distance alone is not this complete-map discrepancy. For coordinate i already present before birth m,

    ||z_i^(q)-z_i^(m)||_i / w_i
       <= sum_(n=m)^(q-1) delta_n/(1-kappa).

The inequality follows by applying the single-birth bound at each step and telescoping. If sum_n delta_n<infinity, every fixed old coordinate and finite old prefix is Cauchy and converges in its complete block space. This establishes finite-prefix convergence. It does not imply convergence of the growing whole vector in an infinite-dimensional supremum norm: a new coordinate may have nonzero size at every birth. An infinite circuit map and its invariant space would need a separate construction.

Summable activation drift is sufficient, not necessary for lifelong learning. Changing environments can require continuing nonsummable adaptation. Finite-window tracking with measured drift then describes the claim more accurately than convergence to a permanent state. Retirement also requires actual old-version and in-flight use conditions; zeroing an edge does not revoke an outstanding reader.

## 5. Coordination theorem and a local optimum counterexample

Let N Cells choose configurations a in a finite product of admissible local sets. Suppose an exactly measured common value U(a) is available and a single-Cell change is accepted only if it strictly increases U. Every accepted transition increases U and no configuration is revisited. Finiteness therefore bounds the number of accepted transitions. If every currently available strict improvement is eventually tried, the accepted-update sequence ends at a configuration with no strictly improving admissible unilateral change.

It need not end at a global optimum. For two Cells choosing 0 or 1, take

    U(0,0)=1, U(1,1)=2, U(0,1)=U(1,0)=0.

At (0,0), neither Cell can improve U alone, although the joint change to (1,1) improves it. A population can stabilize at an inferior organization even with perfectly aligned local acceptance. Approximate, stale or selectively observed scores introduce additional problems; they do not remove this counterexample.

Joint circuit proposals can cross this particular barrier, while incurring additional search and evaluation costs. For an infinite or continuous configuration space, strict improvement alone gives no finite-termination result. Bounded utility values alone also do not identify convergence of configurations. The finite theorem retains its explicit hypotheses.

The actual system has no exact common-value oracle. An NDU or other global utility definition must specify which observed outcomes and costs identify it, what uncertainty and selection effects remain, and which actions it compares. Head fitting, source authorization, stable feedback and consistent chain settlement each supply different facts; an outcome identification argument connects them to useful work.

## 6. Implementation implications and evidence scope

A concrete growth pipeline can preserve old behavior at birth, validate bounded outgoing activation, retain a common gain profile, and record state and parameter ages. Separate learning evaluation measures prequential error and independently observed outcomes on a declared cohort. Runtime ownership binds source and model versions; settlement refers to actual results and costs.

Existing live feedback evidence supplies finite state-dependent trajectories and recorded failure behavior. It does not yet execute online head growth inside that feedback loop. The native gain primitive supplies an exact numerical row check. Remaining engineering work includes actual gain extraction, invariant domains, measured scheduling and message costs, joint candidate search, independent outcome identification and a complete cost comparison.

This document contains new mathematical deductions and a hand-specified finite counterexample. It adds no empirical trials and does not change the result of any frozen experiment.

## 7. Revision and independent review binding

V1 remains unchanged at SHA256 076a103241db47f814d7a0996d0039a20d1cbd9c3da224384b6d8f9574e9aae5. The complete independent V1 review is INDEPENDENT_REVIEW_V1.md, 5,530 bytes, SHA256 8beeac8ea98aa9b5c824c136fed73c80a1e6aa8d0c6c75ab1d24a09f08d2469b. V2 incorporates R1 (a uniform initial-history bound for a uniform finite-time conclusion) and R2 (identical actual kernels, retained histories and read/version choices for trajectory preservation), plus the complete-map interpretation of intervening edits. These are derivation corrections, with no new numerical execution.
