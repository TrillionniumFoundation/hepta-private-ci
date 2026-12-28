"""M04 continuation: only the dimension candidate changes declared comparison scope."""
from .builder import BuildRefused
from .model_fixtures import endpoint
from .records import require


def m04_remaining(c):
    # This actual initial call creates a new private origin in this new process.
    # It is charged as new work; the old initial's public JSON is not adopted.
    owner, _ = c.owner(c.initial())
    candidates = (
        ("dimensions", endpoint(c.case, dimension=2), "DimensionsDiffer", "fixed_drive_pair"),
        ("input-weight", endpoint(c.case, first=(1, 0)), "FeatureMapChanged", "uniform_same_query"),
        ("hidden-bias", endpoint(c.case, first=(0, 1)), "FeatureMapChanged", "uniform_same_query"))
    before = owner.snapshot()
    for label, candidate, reason, mode in candidates:
        c.proposal(owner, label, candidate, mode=mode, error=BuildRefused, contains=reason)
        require(owner.snapshot() is before, "feature_or_dimension_refusal_changed_owner")
    return dict(frozen_feature_refusals=3, candidate_predictions=0, new_initial_predictions=1,
                dimensions_mode="fixed_drive_pair", original_scope_refusal_preserved=True)
