# Source design for an optional coupled guard

Status: non-executable design only. No Rust file, workflow or completed protocol
is changed by this document. No new control or scientific process is authorized
or claimed.

## Existing source boundary

The predecessor at 2f9fafad152e523f456ec1b7f0dbbfc89c5d129c has:

- input.rs: shared-state/topological/support admission, fixed-action declarations,
  exact saved-word import, and necessary same-action interval intersections.
- guard.rs: residual-aware per-policy Envelope values and the old root lower
  bound, with progress retained on failed checked arithmetic/budget.
- checked_ratio.rs: exact checked canonical i128 rational primitives.
- Certificate fields publicly represent the returned result. Their public
  constructibility is not authentication of a result supplied back by a caller.

A new consumer must not accept an arbitrary caller-constructed Certificate as
a verified old envelope merely because its field names match. The recommended
future integration is inside the admitted source pipeline, retaining an opaque
context whose constructors are private: the input identity, admitted exact
saved vectors, completed original envelopes, and shared physical-row
declarations. A persisted predecessor result instead needs its full validated
source/input/execution provenance. Hash equality alone is not proof that
arbitrary error-vector numbers satisfy the old theorem.

## Minimal proposed interface

Conceptual types, not compiled Rust:

    VerifiedPair {
        source_and_input_identity,
        shared_dag,
        candidate_policy,
        keep_policy,
        candidate_saved_exact,
        keep_saved_exact,
        candidate_envelope,
        keep_envelope,
        original_certificate_returned,
        physical_state_action_row_semantics
    }

    DifferenceIntervalRow {
        state_index,
        original_lower,
        original_upper,
        physical_action_relation,
        common_transition_interval_commitment,
        propagated_lower_or_none,
        propagated_upper_or_none,
        refined_lower,
        refined_upper
    }

    DifferenceProgress {
        stage,
        completed_reverse_topological_rows,
        attempted_interval_products,
        attempted_interval_intersections,
        returned_coupled_certificate
    }

    CoupledCertificate {
        source_and_input_identity,
        old_certificate_identity,
        completed_rows,
        old_root_lower,
        new_root_lower,
        new_root_upper,
        decision,
        external_model_premises_verified: false,
        production_authorization: false
    }

The old API currently only accepts one root. Do not silently add a probability
distribution or normalize weighted transition rows. Same-state/action equality
must mean a single true physical row across the policies, not just a matching
u16 identifier.

## Minimal recurrence pseudocode

    require fresh progress and complete authenticated predecessor
    require the same admitted physical state/action semantics and model set
    for i in reverse topological order:
        budget()
        g = checked_exact(saved_E[i] - saved_K[i])
        lo0 = checked(g - e_E[i] - e_K[i])
        hi0 = checked(g + e_E[i] + e_K[i])
        if physical actions at i differ:
            retain complete row [lo0, hi0], without a propagated interval
            continue

        sum_lo = 0
        sum_hi = 0
        for each possible j > i:
            budget()
            L = max(0, Phat_E[i,j]-E_E[i,j], Phat_K[i,j]-E_K[i,j])
            U = min(Pbar_E[i,j], Phat_E[i,j]+E_E[i,j],
                    Pbar_K[i,j], Phat_K[i,j]+E_K[i,j])
            require L <= U
            child = completed_row(j)
            count attempted lower product before operation
            term_lo = checked((L if child.lo >= 0 else U) * child.lo)
            count attempted upper product before operation
            term_hi = checked((U if child.hi >= 0 else L) * child.hi)
            sum_lo = checked(sum_lo + term_lo)
            sum_hi = checked(sum_hi + term_hi)

        lo = max(lo0, sum_lo)
        hi = min(hi0, sum_hi)
        count attempted intersection before validation
        require lo <= hi
        retain this complete row including both original and propagated bounds

    budget()
    form root decision from exact new lower endpoint
    budget()
    mark returned only now

Every comparison and arithmetic operation above must use the checked exact
primitive. Never branch on a floating display. Reuse imported exact saved values
from the admitted context rather than silently changing a binary64 parser or
subtraction mode. The input cap can remain N <= 32 and the same complete support;
this mathematical note does not authorize an increase.

Reward common-interval checks remain admission requirements even though the
common reward cancels from the recurrence. Dropping that check would allow an
obviously inconsistent assertion of a shared physical row.

## Optional different-action formulation

Do not silently add this to a minimal same-action implementation. A separately
reviewed version could retain certified delta-reward and delta-transition
intervals, plus provenance that they cover the same joint model set. It would
form both identities from THEORY.md using the old absolute-value intervals,
intersect each with the old difference interval, and record the contribution of
each enclosure separately. Missing extra delta bounds can use conservative
subtractions of already valid individual bounds; no zero-difference assumption
may be inferred from equal nominal rows.

Such a version still does not verify arbitrary correlations or complete joint
feasibility. Four-corner signed products are an outer enclosure, not an optimizer
over the true common model set. Source and budget changes require a new
protocol before any execution.

## Refusal and reporting contract

- Keep predecessor completion and refinement completion as different fields.
- A failed attempt retains only actually completed rows; an in-progress row is
  not completed merely because its first child product succeeded.
- Empty intersections refuse even when both individual intervals are nonempty.
- Unknown or incomplete possible support refuses; an absent edge cannot be
  imputed zero if its possible existence is unknown.
- Reuse of a populated Progress refuses; it cannot erase an earlier failed
  attempt or merge prefixes from different inputs.
- Budget and overflow refusal do not alter the predecessor's original artifact,
  but they do not produce a new coupled decision.
- Positive/zero/negative lower decisions have the predecessor's conditional
  meanings, with no deployment authorization.
- Record the added certificate pass as real arithmetic work and its complete
  observed cost. Do not count an old guard rerun or a new original-value DP as
  zero, and do not imply either is needed when authenticated old envelopes exist.

No additional controls are proposed for execution in this artifact. If a new
implementation is later authorized, its differential scope and necessary
controls must be reviewed then; the completed predecessor's four controls
cannot qualify new branches that did not yet exist.
