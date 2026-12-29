"""Bind the current snapshot entry wrapper to the complete frozen ingress.

Only the exact reviewed feature split is admitted. The original collect,
prepare, NDU, finalize, grant and clock functions must all remain byte-equal.
This is source admission, not an execution or authority claim.
"""
ANCHOR = b"pub fn collect_snapshot(\n"
NATIVE_PREFIX = b"""#[cfg(feature = "hia-native")]
pub fn collect_snapshot(
    request: SnapshotRequestV1,
    owners: Vec<OwnerSummaryV1>,
) -> Result<GlobalStateSnapshotV1, PlannerError> {
    crate::planner::collect_snapshot_ingress(request, owners)
}

#[cfg(not(feature = "hia-native"))]
"""


def admit_snapshot_ingress(current, original):
    if original.count(ANCHOR) != 1:
        raise ValueError("the frozen ingress collect declaration is ambiguous")
    expected = original.replace(ANCHOR, NATIVE_PREFIX + ANCHOR, 1)
    if current != expected:
        raise ValueError("current ingress differs from the complete original plus reviewed snapshot wrapper")
