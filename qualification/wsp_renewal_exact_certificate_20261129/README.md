# Exact stored-graph policy certificate

At publication this checker and its analytic controls are unexecuted.
The bounded CI workflow may subsequently validate parsing and unit controls;
its source-bound receipt must be read separately. No five-parent result
is implied by the source or by those controls.

This module independently evaluates supplied old/new action arrays using
Python Fraction on the original stored JSON numbers. It checks exact
payoff and incumbent-policy performance-difference identities, reports
all-node selected-action advantage signs, all-state value changes,
candidate occupancy and strict initial improvement.

Stored binary64 branch probabilities can sum to something other than one.
The checker preserves them, reports the exact discrepancies and terminal
mass, and describes its theorem as one about a nonnegative weighted
finite DAG. It does not silently normalize or claim an exact physical
probability law. The original source normalization bound is still checked.

The all-node condition is stronger than protecting the old visited
states: a candidate may reach formerly unvisited harmful decisions.
The analytic control includes that failure and an explicit continuation
fee. Controls verify algebra and artifact behavior, not model capability.

## Input binding remains essential

The command accepts one authenticated graph and a JSON object containing
old_actions and candidate_actions as complete integer arrays. The caller
must obtain these arrays by re-forwarding the actual serialized parent
and candidate heads through the original ordered-F64 score kernel.
The checker binds the graph and action file bytes but cannot authenticate
a head-to-action relationship from action arrays alone.

    python -B exact_dag_certificate.py \
      --graph /path/to/original/world.json.gz \
      --actions /path/to/bound_actions.json \
      --output /path/to/new_certificate.json

Outputs are create-only. No model or parameter file is changed.
For actual experiments, retain the original ordered-F64 DP difference
and its sign/margin beside the exact stored-graph result. A tiny positive
rational value alone is not evidence of deployable or market improvement.

## Integration scope

This is a Python research checker, independent of the proposed QP and
of HeptaRuntime's shared-cosine native implementation. It performs no
neural forward, optimizer step or task derivative. The source provenance
and numerical assumptions remain part of the qualification contract.
