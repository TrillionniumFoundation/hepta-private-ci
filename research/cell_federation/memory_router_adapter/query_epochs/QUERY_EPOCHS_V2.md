# Query epochs for a fixed Memory-driven Circuit — V2

V1 (13,440 bytes, SHA-256 e8960d1c8dfe5133e3b1b11777dae0f863156b8b064b34409685b9c93d0ee9ea) remains unchanged. Independent V1 review: hcsn-runs/QUERY_EPOCHS_INDEPENDENT_REVIEW_V1.md, SHA-256 4a6d759d819fcf3b7307860a5a1ed31f6d43055cf754459b2a534866d85526b6. This V2 incorporates its context-clock and confirmed-quiescence clarifications; no numerical threshold or executed result changes.

Status: prospective mathematical and lifecycle design. No new arithmetic program, Memory call, Cell trajectory, native process or owner transition has been executed for this note. The current four-head builder/owner protocol and its sixteen-case limits remain unchanged.

Source baseline: research integration bcd28891735b1b2a442c2c6faeec57c63d39620b. The shared state-dependent gain proof is research/cell_federation/hcsn_state_router/BOUND.md, SHA-256 ba1a85e6649134dcbc8b741844a5839988783d5e82d253e3d69103484f06f75e. The preceding query-variation draft is retained at hcsn-runs/memory-router-adapter-clarification-v1/QUERY_CHANGE_DERIVATION_DRAFT.md, SHA-256 81b2fecd203d7681a504506dc79a4078b2dd60c41dda5b6f230c38659626ed57.

## 1. The distinct input operation

The existing same-query head bound compares two complete artifacts on the same encoded input. An unchanged artifact has head-edit bound zero. Its outputs can nevertheless move between opposite clipped drives when the query changes. The retained A04 arithmetic example exposes this distinction; it was not a Rust model execution.

Under the existing small continuous-drift gate, a coordinate moving from -1 to +1 needs at least 369 or 246 admitted functional transitions in the two declared schedules. Uniform same-query integer head steps require at least 373 or 249 steps in the constant-bias construction. Those are restrictions of the sufficient gate and its coordinate family, not universal neural-network lower bounds. A sixteen-transition owner cannot silently accommodate arbitrary query jumps under that same promise.

This note defines a different prospective operation: initialize an independent, explicitly identified query context, hold one actual model/query-derived map fixed, and let its own state converge from a declared initial condition. It gives a within-context convergence bound. It does not preserve a small continuous tracking error across the query boundary, and it does not amend the existing edit admission thresholds.

The shared learned artifact and parameter generation are distinct from context state. Multiple inference contexts using one artifact are not newly learned Cells, independent useful-work samples, new model capacity or evidence of organizational growth.

## 2. Fixed map and physical implementation assumptions

Use the existing four-Cell two-coordinate product box C = [0,1]^8 with the ordinary maximum norm. A context e binds all of:

- one complete actual Memory artifact and runtime/encoder/decoder semantics;
- one complete ordered raw query and its actual four genuine head readouts;
- the resulting fixed clipped drive u_e in [-1,1]^4;
- the complete local HCSN profiles, fixed supports, gamma=1/4, tau=1 and physical Q24 rules;
- the actual source-use guards, owner namespace, parameter generation and a fresh context identity.

The readout here is external and fixed for the lifetime of this context. If Memory is called on changing Circuit state, its input gain must be included in the joint gain; this proof cannot be reused by calling that feedback a frozen query.

Let Phi_e(v,f) be the ideal mixed-read update: value reads v and feature reads f may have independent coordinate ages. Its diagonal map F_e(x)=Phi_e(x,x) maps C into itself and has a unique fixed point p_e. The existing proof gives

    ||Phi_e(v,f) - Phi_e(p_e,p_e)||_infinity
        <= alpha max(||v-p_e||_infinity, ||f-p_e||_infinity),
    alpha = 27/32.

A fixed external bias changes probabilities and the fixed point but does not change the bound on the state-dependent logit slope. Both query endpoints must still use the actual admitted local profiles and complete state domain.

Each completed physical Cell update approximates the corresponding ideal mixed-read coordinate by at most epsilon=5/(4Q), Q=2^24, and returns a value in C. This includes the specified softmax rounding, mixer rounding and actual local-output rounding. A different physical kernel, unresolved exponential interval, altered mode or noncompliant return does not inherit this bound.

During this convergence interval, every dispatch uses the same complete context map. There are no parameter edits or old parameter versions from another map. Every feature/value coordinate read has age at most D completed transitions of this context. Every Cell is updated at least once in every H consecutive completed transitions of this context. An atomic batch counts as one transition only after all of its declared members are valid and published together. Failed/unresolved work does not advance this clock.

The clock in this theorem is the local completed-transition index tau_e of context e. Let ell be the continuing global owner/event sequence. Actual publications have a strictly increasing embedding sigma_e(k) into that global sequence. Initializing another context does not reset ell, model generation, grants, revocation history or risk accounting. Initial tau_e=0 denotes that context's new declared initial state, not a rewind of a previous context.

H and D are measured in the same context's actual transition indices. Interleaved work by other contexts cannot be silently counted as this context's coverage or progress. Conversely, excluding that work from tau_e supplies no wall-clock or global-service latency guarantee. If a scheduler specifies coverage in the global sequence instead, it must measure/prove the corresponding larger global H and recompute the budget; the constants H=4 or H=2 cannot be retained merely because each context has four Cells.

The embeddings sigma_e have no bounded gap by assumption here. A separate scheduler/deadline guarantee must bound waiting and execution under contention before local transition counts imply service latency. Observed gaps in a finite run are not a uniform future guarantee.

## 3. Initialization and the retained error floor

Initialize every state coordinate to the public center 1/2. No previous user's hidden state is required. Since p_e belongs to C,

    E_0 = ||x^0-p_e||_infinity <= R = 1/2.

For the proof, negative-time values are the same mathematical initial condition. The implementation need not invent historical executions: before D actual transitions exist, lagged reads refer to the retained initial snapshot with its real initialization identity. They must not borrow state from an older context and give it the new label.

The invariant error floor of the recurrence is

    r = epsilon/(1-alpha) = 8/Q = 2^(-21).

Since R >= r, a physical update with all read errors at most M >= r has error at most alpha M + epsilon <= M. Unchanged coordinates retain their previous bound. Thus the entire initialized trajectory stays within error R until a stronger coverage bound becomes available.

If a caller instead chooses an arbitrary authorized initial state in C, the safe uniform initial bound is 1, not 1/2. A smaller value requires its own valid knowledge of the new fixed point or a separately proved enclosure. Initializing to the center is an explicit operation, not an assertion that previous learned state was preserved.

## 4. Delayed coverage theorem

Define

    M_k = r + (R-r) alpha^k,    k >= 0,
    T_0 = 0,
    T_k = k H + (k-1) D,        k >= 1.

Under the assumptions above, every coordinate error is at most M_k for all completed times t >= T_k. In particular, the more conservative block clock t >= k(H+D) also suffices.

Proof. The invariant argument gives the k=0 bound at every time, including the mathematical initial history. In the first H transitions every coordinate is updated. Each such update reads only states bounded by M_0, hence writes an error at most M_1. All later updates also have that bound until the next improvement, because M_0 is a global invariant. Therefore all states at times t>=H have error at most M_1.

For the induction step, suppose all states at times t>=T_k have error at most M_k. For an update index t>=T_k+D, every permitted feature/value read time is at least T_k. Its output therefore has error at most M_(k+1). Within the following H completed transitions every coordinate has such an update. Subsequent updates continue to use states covered by the M_k bound. Thus all states from T_(k+1)=T_k+D+H onward satisfy M_(k+1). This is the claimed recurrence. No equality of feature and value read vectors is assumed. QED.

This is a bound on the physical trajectory's distance from the ideal fixed point. It does not assert that the quantized map is itself a contraction, has a unique quantized fixed point, or must stop changing. It also does not identify the ideal fixed point with a correct task answer.

The sharper T_k counts derive from complete coverage and the explicit indexing above. An initial implementation can use the simpler conservative k(H+D) bound to avoid relying on an unreviewed off-by-one interpretation of its scheduler.

## 5. Exact sufficient budget for the existing error target

Keep the existing E=1/16 target. The first k for which the recurrence envelope reaches the target is 13. This statement is about this sufficient envelope, not a lower bound on actual inference time.

For k=12,

    27^12 = 150094635296999121 > 2^57 = 144115188075855872,

so alpha^12 > 1/8 and M_12 >= alpha^12/2 > 1/16.

For k=13,

    27^13 = 4052555153018976267
          < 15 * 2^58 = 4323455642275676160,

so alpha^13 < 15/128. Consequently

    M_13 < 2^(-21) + 15/256 < 1/16.

All arithmetic in these inequalities is exact integer/rational reasoning. No timed solver or numerical trajectory has been run for them.

| Declared schedule | H | D | Conservative 13(H+D) completed transitions | Sharper 13H+12D |
| --- | ---: | ---: | ---: | ---: |
| Four Cells, serial coverage | 4 | 2 | 78 | 76 |
| Four Cells, two-member atomic batch coverage | 2 | 2 | 52 | 50 |

These are completed-transition counts under the actual fairness/age assumptions. They are not milliseconds or a measured speed ratio. Under exactly one Cell update per serial transition and exactly two per batch transition, the conservative counts correspond to 78 and 104 Cell updates respectively. If each actual local pair update uses two scalar native calls, those contributions are 156 and 208 scalar calls before builder, verification, logging, failed work and other costs. The smaller batch transition count therefore does not by itself imply less total work or faster inference.

An unbounded worker delay may prevent a completed transition. It cannot be charged as zero latency or counted as progress. The caller's deadline/source guard remains an independent requirement; an otherwise mathematically sufficient number of transitions may be unaffordable within a real request deadline.

## 6. Lifecycle requirements for a real context entry point

A context operation is not a reset of the global owner. Required state relationships are:

1. The canonical artifact generation, grants, revocation history, risk allocation and global event order never rewind. A new context obtains a fresh identity under those continuing owners.
2. Initialization binds the actual artifact/query/readout and complete map before any Cell dispatch. It records the center state as initialization, not as a successful older native trajectory.
3. Every history entry, IPC request/response, pending batch and publication includes the context and parameter identity. A response from a previous context cannot be relabeled or published into the new one.
4. Source authority remains current through actual readout construction, Cell dispatch and accepted publication under the declared guard/lock order. Context creation alone cannot renew expired or revoked permission.
5. Reusing workers requires old work to finish and join, or to be observably terminated with all governed use confirmed quiescent, before their state is repurposed. A failure return alone is not quiescence; the failed invocation must also have confirmed termination and no continuing governed use. An unresolved worker remains accounted for and cannot be declared quiescent because its result was ignored.
6. In this initial frozen-map mode, parameter adoption occurs between contexts after the appropriate canonical owner checks. Supporting bounded edits during a context requires the existing moving-map theorem plus the actual complete drift accounting; it is a separate mode.
7. Closing one inference context does not delete original outcomes, refund a holdout exposure, reset an e-process, or allocate another independent trial from a duplicate query. Source grouping and global risk accounting retain their own identities.
8. Concurrent contexts need separate state/history/storage bounds and actual resource scheduling. Multiplying contexts cannot be reported as learned expert growth or additional independent users.

Without these properties, the numerical theorem may describe a map that the actual processes never executed. A stale response containing an old context's state can violate even the new initialization bound; a matching scalar output alone does not establish context provenance.

## 7. Relation to continuous online training

This operation makes arbitrary query changes compatible with a fresh, bounded inference convergence analysis while preserving the original head-edit gate for parameter changes. It does not make query variation free. Each context pays for authorized feature extraction, actual head readout, construction, initialization, all completed/failed Cell work, guard checks, retained histories and output verification.

Online learning still needs genuine observable trajectories, task outcomes, complementary information, representation learning where required, exact source-use conditions and independent measured net utility. A continuous shared parameter learner can propose versions while contexts infer on their frozen snapshots; canonical adoption and use remain separately observed events.

The theoretical separation is useful because query-conditioned routing and learned parameter improvement have different clocks. It supplies no new foundation-model quality, no real-user generalization, no global NDU optimum, no automatic organizational growth, and no full-network BP replacement result.

## 8. Next verification gate

First obtain independent review of the complete theorem, schedule indexing, actual profile assumptions and lifecycle contract. Any exact-arithmetic checker must be separately registered before execution. A later actual Rust-builder/native-Circuit protocol must bind the new context entry point, retained original failures, stale-context replies, guard expiry, worker quiescence, complete costs and every actual scalar call.

The existing nine arithmetic results, previous two-process trajectories and the current sixteen-case adapter plan are unchanged. None is counted as an execution of this new context operation.
