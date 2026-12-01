# Reusable event-memory API and the existing 85/H49 boundary

## Status

This is a source-level integration note for the already completed, single public Rust mechanism. It introduces no new execution, candidate, world, efficacy test, or registered Runtime operation. The research module is source code inside a standalone crate, not an installed general-purpose filtering library.

The scientific source is [07d7732429b878119355d04bab799d2d10bb2190](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/07d7732429b878119355d04bab799d2d10bb2190/qualification/wsp_first_hit_memory_rust_20261201). The prior Python/SciPy numerical reconciliation remains NOT_RUN. The exact original public artifact is preserved in 19 authenticated Git chunks under `evidence/public_artifact_original_20261201`; no compiler or mechanism was rerun to preserve it.

## Implemented research-source API

All functions below are from `event_filter.rs`. `R` is the canonical checked-i128 rational type; `Check<T>` is `Result<T, String>`. Overflow or an invalid domain returns an error. It does not approximate, silently saturate, or provide arbitrary-precision arithmetic.

| Existing function | Actual contract |
| --- | --- |
| `initial(physical: usize) -> Check<Joint>` | Admit physical 0 or 1. Return unhit0 at 0 and hit1 at 1. Initial event membership counts as a hit. |
| `lift(q: [[R;2];2]) -> Check<Matrix>` | Validate a conservative two-state row generator and nonnegative off-diagonal rates, then construct the three-state generator for event state 1. |
| `fixed_transition(u: R) -> Check<Matrix>` | Only admit `u=1/2`. The caller fixes `Q=[[-1,1],[1,-1]]` and interval `log(2)`. This is the frozen closed-form transition, not a general matrix-exponential API. |
| `predict(p: Joint, transition: &Matrix) -> Check<Joint>` | Validate normalized nonnegative input and transition rows; multiply the row distribution by the supplied 3-by-3 transition. |
| `observe(p: Joint, physical: usize) -> Check<(Joint,R)>` | Apply a perfect 0/1 physical observation to both history layers; reject zero evidence; return one jointly normalized posterior and the observation evidence. |
| `event(p: &Joint) -> Check<R>` | Return hit0 + hit1. |
| `marginal(p: &Joint) -> Check<[R;2]>` | Return physical probabilities [unhit0 + hit0, hit1]. |
| `physical_reset_to_zero(p: Joint) -> Check<Joint>` | Move both physical locations to 0 while preserving event history: [unhit0, hit0 + hit1, 0]. |
| `sensor_repair(p: Joint, broken: &mut bool) -> Check<Joint>` | Clear only this fixture's broken-sensor flag; leave the event vector unchanged. This is not the original Hepta REPAIR action. |

The implemented state is exactly `Joint=[R;3]` in order **[unhit0, hit0, hit1]**. An episode restart uses `initial`; there is no exported general episode manager. The module does not currently accept arbitrary likelihood vectors, arbitrary state counts, arbitrary observation schedules, or an action-dependent CTMC model.

The head evaluator in `mechanism.rs` is a private research helper. Its fixed joint head (-1,+1,+1) computes the sign of

    -unhit0 + hit0 + hit1 = 2 P(ever hit state1 | observations) - 1.

It selects YES only for a strictly positive score and NO at zero. This head is Bayes-optimal for the declared binary +/-1 event reward. It is not an exported production head operation or a general Call/Put payoff formula.

## What an adapter must preserve

The following are requirements for a future adapter, not fields already implemented or validated in a production checkpoint:

1. A versioned state order and event definition. The adapter must identify the physical state space, which states count as the event, the event's episode boundary, and the transition/observation model versions.
2. The joint physical/history posterior across time. Saving only the current physical marginal generally loses event information. The update order is propagate, apply the observation likelihood to every history layer representing the same physical state, and normalize once over the whole joint vector.
3. Explicit action and reset semantics. Physical motion or a return/reset out of the event set must not erase a past hit. A reset into an event state must count as a hit. Only a newly defined episode restarts the event, including initial membership.
4. The exact terminal payoff and legal-action/tie contract. Event probability, a binary +/-1 expected reward, an existing terminal score, and a financial option payoff are different objects. The adapter needs an explicit conversion justified by the actual task.
5. Numeric and ownership identity for any new implementation. The present checked-i128 fixture and its fixed closed transition do not certify a general floating-point CTMC implementation. New source, shapes, rounding behavior, fees, clocks and resource ownership would need their own admitted contract.

For this two-state fixture only, if the complete current physical marginal (p0,p1) is already retained, one additional scalar u0=unhit0 is enough to reconstruct the joint state as (u0,p0-u0,p1). The current implementation deliberately stores all three normalized components. This algebraic observation does not prove that any particular coordinate in the existing 85-dimensional feature vector retains the required marginal, and does not provide a generic one-scalar solution for a larger state space.

For a general finite state space S and event A, the existing THEORY describes unhit states U=S\A plus a hit copy of S. That is a mathematical construction. The Rust implementation here only implements the two-state specialization. Multiple first-hit causes would require a declared mutually exclusive history label such as none/lower/upper, preserving survival mass and locking the first cause. Such a multi-cause implementation was not run or supplied by this study.

## Why this is not an 85/H49 weight replacement

The existing research checkpoint contracts have a fixed 85-dimensional public-feature map and an existing encoder producing the 49-dimensional readout vector. Q147 and B49 edits act on that already specified representation. They do not automatically create an episode-local memory variable, add observation history to the feature map, or change the physical law.

Two integration paths must therefore remain distinct:

- **Independent analytic sidecar.** Retain the new joint event state alongside the old model and expose its event probability as a separately identified diagnostic or policy input. Until another component consumes it, the old 85/H49 model remains unchanged. A policy that does consume it belongs to a new explicitly defined information structure.
- **New feature/model schema.** Add explicitly identified event channels, or explicitly replace documented input coordinates, and version the feature map, encoder/checkpoint shape, training/initialization provenance and runtime admission. Even a dimension-preserving replacement changes input semantics. It cannot retain the old checkpoint identity merely because the array shape is unchanged.

A pure edit of existing readout weights is sufficient only if the required event information is already present in the retained representation and the desired decision lies in the admitted head family. Neither fact follows from the manufactured counterexample. The prior full417-word alias audit did not establish an actual conflicting event-history pair in the current H49. Absence of contradictions for that audit's recorded oracle-action targets is not proof of sufficiency for a different ever-hit target. This study makes no new current-checkpoint alias claim.

The original Hepta REPAIR may advance time and affect observations, legal actions or fees. The correct conceptual adaptation is to carry the event flag through those same physical and observation dynamics. It is not to replace the original action by this fixture's identity update. Similarly, a conditional posterior can decrease after new evidence even though the underlying latent ever-hit flag never resets.

## Exactly what the completed mechanism established

For the fixed CTMC, observation schedule, event and reward, complete enumeration of the 4 SKIP and 16 READ terminal maps at each of the two frozen costs gives the information-structure optimum. Any randomized policy is a mixture and cannot exceed that maximum.

- With cost 1/8, the joint arm selects READ and attains 19/32; the best collapsed-current-state arm attains 1/2.
- With cost 1/4, the joint arm selects SKIP and attains 1/2; forcing READ would produce 15/32.
- The gross retained-history information value is 7/32. This supports the analytic cost threshold in THEORY; it was not an adaptive fee sweep.
- A network that receives only the collapsed current state cannot overcome the missing information by greater depth, larger weights or more training in this specified mechanism. This is not evidence that the actual Hepta representation has that information loss.

The experiment did not modify a real checkpoint, read H49 or original world graphs, compare fresh financial outcomes, call a broker, run the old 2880-case semantics study, or register a new Runtime operation. Its reusable contribution is an explicit event-history state contract and a checked finite mechanism demonstrating why representation, terminal readout and information-acquisition cost must be separated.
