# A posteriori stopping for an observed fixed-map HCSN Circuit — V2

V1 remains unchanged (18,375 bytes, SHA-256 943174db41f93dd2bb65720c2fe4e579797550b009e975d3f53010c3dffa0270). The independent full review is hcsn-runs/CIRCUIT_APOSTERIORI_STOPPING_INDEPENDENT_REVIEW_V1.md (6,944 bytes, SHA-256 3b9ec8ddec410f81480791d5bbb5b1d2e9f0bf42000943ac0cd0c0b567119aea). V2 restricts the five-coordinate cost statement to the actual own-ready specialization, fixes strictness at Q>40, and makes latest-record retention independent of short history pruning. No numerical threshold or executed result changes.

Status: prospective theorem and implementation contract, 2026-12-28 UTC. This note executes no model, Cell, native process or arithmetic campaign. It does not change the frozen Memory-router control source, its sixteen-transition limit or its retained first-run failure.

Source bindings:
- Research integration c19a7072ef9220a921292a3ef732ecd11836f04b09 (subsequently retained in a73fdef1fe48b88b9affe115d74988acc121c34a).
- hcsn_state_router/BOUND.md, SHA-256 ba1a85e6649134dcbc8b741844a5839988783d5e82d253e3d69103484f06f75e.
- tools/hcsn/direct_stem_20261227/hia_renewal/state_router.py, SHA-256 41560befd20a0248a0c94d095b2cc0dd13899b39029bd6d5576505f1cacede2c.
- memory_router_adapter/query_epochs/QUERY_EPOCHS_V2.md, SHA-256 35ec616091393933613751f989cdc9bce961cfe3b875916bfb92cc0e3466955a.

## 1. Why the actual last update can give a sharper stopping condition

The query-epoch theorem supplies a sufficient worst-case convergence schedule: from the center of the four-Cell box, 78 serial or 52 two-member batch transitions suffice under the declared coverage/age assumptions. Those numbers concern a recurrence envelope. A specific observed state can already be close to its fixed point before the envelope reaches the target.

A small change in the most recently updated Cell alone cannot justify stopping an asynchronous circuit. Other Cells may not have been updated; a value read and a feature read may be stale in different ways; the last update may use another map. The useful observable is a complete latest-update record for every current Cell, tied to one immutable context and its actual committed state.

For each Cell, compare its actual retained value/feature inputs with the current snapshot. The proven mixed-read gains convert those discrepancies and the physical rounding bound into a bound on the current mathematical residual. A contraction converts that residual bound into distance to the ideal fixed point. This calculation reuses genuine committed observations; it does not call a Memory model or rerun a Cell.

This is a deterministic numerical stopping condition. It supplies neither task correctness nor an independent useful-work score.

## 2. Fixed map and observed records

Use the existing box C=[0,1]^8 with four two-coordinate Cells and the maximum norm. The fixed context e binds the complete artifact/query/readout, actual fixed drive, local coefficients, router rows and supports, runtime/physical profile and source-owner identity. Parameter changes are excluded from the main theorem.

Write the ideal mixed-read operator as

    Phi_i(v,f) = T_i(sum_(j in S_i) pi_ij(f) v_j),
    F_i(x) = Phi_i(x,x).

The admitted profiles give F(C) subset C and contraction alpha=27/32. Each local map is at most a=3/4 Lipschitz; R=1/2 and the normalized router row has L_W<=1/4. Therefore the separate mixed-read gains are a=3/4 for values and b=a R L_W<=3/32 for features. The scalar physical error bound is epsilon=5/(4Q), Q=2^24.

Take one coherent current owner snapshot x. For every Cell i, a retained record R_i must identify its latest committed complete pair y_i, the actual value input v_i, the actual feature input f_i, the same complete map/context and the physical return provenance. It must satisfy:

    x_i = y_i,
    ||y_i - Phi_i(v_i,f_i)||_infinity <= epsilon.

The second inequality follows only for the already admitted physical kernel and its successful complete return. It cannot be inferred from an arbitrary JSON object containing plausible values. An initialized but never updated Cell has no such record. A queued, failed, partly returned or uncommitted result is not R_i. An atomic batch publishes all declared records together with its state; a failed batch publishes none.

Both v_i and f_i are actual vectors in C, possibly assembled from different coordinate ages. Matching or recent timestamps alone do not replace their actual values and identities.

## 3. Residual theorem

Define

    d_v,i = max_(j in S_i) ||x_j-v_i,j||_infinity,
    d_f,i = ||x-f_i||_infinity,
    rho_i = (3/4) d_v,i + (3/32) d_f,i + epsilon,
    rho = max_i rho_i.

Then the ideal fixed point p of F satisfies

    ||x-p||_infinity <= rho/(1-alpha) = (32/5) rho.

Proof. Insert the actual inputs of the latest committed update:

    F_i(x)-x_i
      = Phi_i(x,x)-Phi_i(v_i,f_i)
        + Phi_i(v_i,f_i)-y_i.

For the first term, change values at fixed feature input and then features at fixed values. Convex mixing bounds the value change by d_v,i; cancellation of the common center bounds the effect of changing probabilities by R L_W d_f,i. Applying T_i gives

    ||F_i(x)-x_i|| <= (3/4)d_v,i + (3/32)d_f,i + epsilon.

Taking the maximum gives ||F(x)-x||<=rho. Since F(p)=p and F is alpha-contractive,

    ||x-p|| <= ||x-F(x)|| + ||F(x)-F(p)||
            <= rho + alpha ||x-p||.

Move the last term to the left. Existence and uniqueness of p follow from completeness of the closed box, F(C) subset C and alpha<1. QED.

The proof is pointwise. No H or D is needed to validate this particular snapshot once every latest record is valid. Fair coverage, bounded read ages and actual completion are still needed to prove that an execution will reach a passing snapshot in finite progress. A correct residual check does not make an unfair scheduler live.

There is also no requirement that value and feature snapshots coincide. Replacing them by one fictitious same-time state would lose the connection to what the Cell actually consumed.

## 4. Exact integer gate for the existing target

Let D_v,i=Q d_v,i and D_f,i=Q d_f,i. For Q24 snapshots these are nonnegative integers, at most Q. Define

    L_i = 24 D_v,i + 3 D_f,i + 40,
    L = max_i L_i.

Multiplying the residual expression by 32Q gives exactly

    rho <= L/(32Q),
    ||x-p|| <= L/(5Q).

Thus the existing target E=1/16 is guaranteed whenever

    16 L <= 5 Q,

or, because Q=2^24 is divisible by 16,

    L <= 5 * 2^20 = 5,242,880.

This gate requires no floating-point norm, exponential, division or tolerance decision. Invalid Q24 words, missing records or changed map identities refuse before arithmetic. The maximum valid L is 27Q+40<2^29, so checked 64-bit arithmetic is ample for this specialized calculation. An implementation must still check the inputs and arithmetic rather than reinterpret arbitrary wider integers.

If every retained input equals the current relevant state, L=40 and the error bound is 8/Q=2^(-21), the same physical floor as the recurrence theorem. This is a conditional statement about a valid snapshot, not an observed early-termination result.

A coarser single discrepancy D=max_i(D_v,i,D_f,i) gives L<=27D+40. D<=194179 is sufficient because

    27*194179+40 = 5,242,873 <= 5,242,880,
    27*194180+40 = 5,242,900 > 5,242,880.

These are exact integer identities, not a numerical experiment. The two-discrepancy gate is at least as permissive as this coarser shortcut.

## 5. Using the actual feature read set

The baseline prepared rows have normalized scores with opposite coefficients +1/4 and -1/4 on Cell i's own ready coordinate; their normalized bias may be any fixed admitted bias. Their probability depends only on that one feature coordinate. For this exact specialization,

    d_f,i = |x_(i,ready) - f_(i,ready)|

may replace the full feature-vector norm in Sections 3 and 4.

This replacement requires verification of the complete admitted row. It is not valid merely because a sparse row has two neighbors. An edited feature map using additional state coordinates must use its actual dependence and a justified bound.

For an arbitrary admitted affine two-port row, define normalized score difference coefficients c_i=a_i0-a_i1. The actual difference in score gap between x and f_i is

    Delta_i = c_i^T (x-f_i).

Fixed bias and common logit shifts cancel. The sigmoid derivative is at most 1/4, so

    |pi_i0(x)-pi_i0(f_i)| <= min(1, |Delta_i|/4).

This yields the support-spread refinement below without treating sampled Jacobians as global bounds.

## 6. A tighter support-spread bound

For the two actual incoming ports j,k, put

    d_i,a = max(|x_(j,a)-v_(i,j,a)|, |x_(k,a)-v_(i,k,a)|),
    s_i,a = |v_(i,j,a)-v_(i,k,a)|,
    q_i = min(1, |Delta_i|/4).

The mixed input coordinate difference is bounded by

    m_i,a = d_i,a + q_i s_i,a.

Indeed, write the mixer difference as a convex average of value differences plus (pi_i0(x)-pi_i0(f_i))(v_i,j-v_i,k). The first term is bounded by d_i,a and the second by q_i s_i,a. This uses the actual old value spread; when the two values agree, their probability choice has no effect on that coordinate.

The actual local HCSN affine profile is

    T_i(z)_boundary = db_i z_boundary/Q + g_i z_ready/Q + rb_i/Q,
    T_i(z)_ready    = da_i z_ready/Q + ra_i/Q.

All five coefficient words are nonnegative, db_i+g_i<=3Q/4 and da_i<=3Q/4. Therefore valid coordinate residual bounds are

    rho_i,boundary <= (db_i m_i,boundary + g_i m_i,ready)/Q + epsilon,
    rho_i,ready    <= da_i m_i,ready/Q + epsilon.

Use their maximum over Cells, then divide by 1-alpha as before. This is never worse than the corresponding bound obtained by replacing spreads with the box diameter and local coefficients with 3/4.

For the exact baseline +/-1/4 own-ready feature row, let A_b,A_a be the two value discrepancies in Q24 words, S_b,S_a the two old-port spreads, and D the own-ready feature discrepancy. Here q_i=D/(8Q). With the original conservative epsilon, integer numerators for denominator 8Q^3 are

    N_b = 8Q(db A_b + g A_a) + D(db S_b + g S_a) + 10Q^2,
    N_a = 8Q da A_a + D da S_a + 10Q^2.

For N=max_i(N_b,N_a),

    ||x-p|| <= 4N/(5Q^3),

and the target 1/16 is guaranteed by

    64N <= 5Q^3.

Under the declared domains, the first term is at most 6Q^3, the second at most (3/4)Q^3, and the last is 10Q^2. For the actual Q=2^24>40, N<7Q^3 and 64N<2^81 for Q=2^24. Checked signed i128 arithmetic is sufficient. This is an arithmetic range proof; it is not a timing result for an HIA or Rust implementation.

The simpler gate of Section 4 is an appropriate first implementation. The refined gate should retain its own exact-control cases, because incorrectly applying the own-ready formula to another row would invalidate it.

## 7. Owner and completion contract

A mathematical snapshot bound is useful only if it describes the state being returned. The owner operation must preserve the following relationships:

1. Capture the current complete state and its latest committed records under one owner synchronization boundary. Verify that each record's returned pair equals the current Cell pair. A newer state with older unrelated records is not a coherent snapshot.
2. Bind context, complete map, parameter generation, source lineage, physical profile and arithmetic domain. Every record used in the main theorem belongs to that same fixed map.
3. Retain the actual value and feature inputs or stable references to immutable history entries that reconstruct them exactly. A timestamp without the retained data is insufficient. In the serial H=4, D=2 schedule, a Cell's latest update record can outlive the ordinary short history. Retain its bounded materialized value/feature inputs independently of history pruning, or retain the exact referenced immutable entries. A missing old reference makes the diagnostic unavailable; substituting a newer snapshot is invalid.
4. Treat missing coverage as unavailable. Initialization is not a physical update, and a queued invocation does not count as completion.
5. Publish state and all records for an atomic batch in the same successful transition. After partial failure, keep both the original state and its original records; do not let successful slots of an uncommitted batch overwrite them.
6. A passing numerical check does not retire pending workers. Before closing/reusing a context or declaring a completed operation, confirm that governed work has finished and joined, or has been terminated with quiescence confirmed. Unknown work remains unresolved.
7. Validate the actual source owner's current authority at the output/use boundary under the applicable lease or guard. The numerical check supplies no new grant. A previously valid historical record is not permission to consume its source again.
8. Keep the global owner/event/risk sequence and source-use claims intact. An early stop does not refund an already exposed utility sample or create another independent trial.

The checker can produce a diagnostic for an immutable historical snapshot after work has moved on, provided it is labeled historical and retains its original scope. That diagnostic must not authorize serving the current state, reopening its source or declaring pending execution quiescent.

For the exact baseline +/-1/4 own-ready specialization, the simple checker reads two two-coordinate value ports and one own-ready feature per Cell. Its numerical comparison work is linear in Cell count with bounded support; complete lineage, synchronization, storage and output costs are additional. This observation is an operation-count statement, not measured throughput or a distributed latency guarantee.

## 8. Combining the new condition with the existing convergence envelope

Both valid bounds may be retained:

    ||x^t-p|| <= min(M_k, L/(5Q)),

where M_k applies only when the original local completed-transition coverage and age requirements have actually been met, and the second term applies only when the latest-update records satisfy this note. If one bound is unavailable, use the other only under its own assumptions.

The combined stop is an OR of two independently valid numerical bounds, not a requirement that both pass. The discrepancy-based bound is sufficient and can be conservative. A trajectory that already meets the error target under the old recurrence envelope need not make the new bound small enough at that exact transition. Keeping the original envelope as a fallback preserves its sufficient progress guarantee; replacing it by an unbounded wait for this gate would not.

A passing residual condition can be checked after a completed transition and can allow earlier stop if it passes. There is no new uniform claim that every trajectory needs fewer than 78 or 52 transitions. Checker cost, source checks, serialization, scheduling, failed work and worker shutdown must be measured in a future end-to-end comparison.

The formula applies to every eligible snapshot, so adaptive selection of a passing snapshot does not invalidate this deterministic error inequality. This does not give a statistical exemption for adaptive model selection or task-utility evaluation. Those use their separate original outcomes, source grouping and risk allocations.

## 9. Why omitted conditions matter

A zero last-update change in one Cell is insufficient: it says nothing about other unupdated coordinates. Complete latest-record coverage is necessary for the residual assembly used here.

A fixed-map identity is also substantive. As an abstract counterexample, consider two constant maps on [0,1], F_old(x)=0 and F_new(x)=1. Both are contractive. A retained old update at x=0 has zero input discrepancy and zero physical error, but the new fixed point is distance 1 away. Relabeling the record with the new map would turn a false conclusion into an apparent pass. This is a mathematical counterexample, not a new HCSN experiment.

Likewise, an arbitrary synthetic return equal to the current state can make both measured discrepancies zero while having unbounded inconsistency with the admitted local operator. The physical-return condition must come from the actual allowed execution path and its provenance. It cannot be replaced by a caller's boolean.

Stopping state updates does not stop already running work. A correct numerical bound and an unresolved worker can coexist; the correct outcome is a valid bound for a particular snapshot plus unresolved execution, not a completed/quiescent operation.

## 10. Conditional extension to retained older maps

This section is a theorem extension only; the initial entry point remains fixed-map. Suppose the desired current map F_t has contraction alpha on C and Cell i's latest record used another complete map F_s. If a justified uniform bound delta_i satisfies

    sup_(z in C) ||F_t,i(z)-F_s,i(z)|| <= delta_i,

then

    ||F_t,i(x)-x_i||
      <= delta_i + a_s,i d_v,i + b_s,i d_f,i + epsilon_s,i.

The proof inserts F_s,i(x) before applying Section 3. Taking a maximum and dividing by 1-alpha yields a current-fixed-point bound.

A sum of actual admitted adjacent functional-drift bounds may upper-bound delta_i. Raw parameter distance, a count of proposed edits, an unchanged artifact under a different query, or an uncommitted pending endpoint is not such a bound. Source lineage must include every actually used map; revoking an old source can prevent further use even when the numerical inequality is valid.

The extension permits analysis of older records when a complete functional comparison exists. It does not amend any existing owner edit gate, authorize a query jump, reset lifetime capacities or establish convergence of an arbitrary changing-map system.

## 11. Implementation and verification sequence

The first implementation should expose a narrow owner-derived diagnostic, with no public arbitrary-record constructor. It should use the exact integer gate, the actual complete map/context identity and one coherent latest-record snapshot. The existing frozen sixteen-case adapter controls remain unchanged.

Before a new actual run, fix separate source, protocol and literal cases covering a positive complete record set, an exact threshold refusal, missing coverage, changed context/map, mismatched output, mixed stale value/feature inputs, failed atomic publication and unresolved worker state. Actual calls must be counted from the real execution path. A pure arithmetic example cannot stand in for any of these execution relationships.

A later performance comparison must keep initial state, query, artifact, physical kernel, source scope, terminal error target and scheduler comparable. Report both completed transitions and all Cell/native calls, actual wall time and measured process costs. Record checker cost separately while keeping it inside the applicable total. Preserve failed/unknown attempts and no-update cases.

HIA can implement the bounded integer check and owner-bound record handling. Its arithmetic cost is small and explicit, but HIA syntax alone supplies no source authority, quiescence, learned routing gain or foundation-model capability. The practical advantage remains to be measured after the actual owner implementation.
