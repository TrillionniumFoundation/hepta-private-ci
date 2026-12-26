"""Finite saved-generator diagnosis; this profile never calls physical code."""
ETA, PRICE = 4.0, .0005
INIT, EMIT, REFINE, CAP = 1, 3, 18, 40
FLOOR, INTERIOR = 1 / 16, 13 / 16
TOLERANCE = 1e-12
MASS_TOLERANCE = 2e-13
PROFILE = "hepta.qvi.weighted-visible-control.v1.h1.eta4.floor1_16.cap40"
SCHEMA = "hepta.full885.saved-policy-diagnostic.v1"
INTERNAL = ((), ((1, -1),), ((1, 1),), ((2, -1),), ((2, 1),))

def paths():
    result = []
    def visit(path):
        result.append(path)
        if len(path) < 2:
            for action in (1, 2):
                for sign in (-1, 1):
                    visit(path + ((action, sign),))
    visit(())
    return tuple(result)

ALL_PATHS = paths()
EXPECTED = {"coefficient_map": 20, "implicit_bernoulli": 10520,
            "context_policy_returns": 1052, "snapshots": 2,
            "contexts_per_snapshot": 2, "internal_rows_per_context": 5,
            "deterministic_tables": 19, "floor_corner_tables": 243,
            "shared_menu_size": 245}
ROLE_LIMITS = {
    "qualify": {"child_seconds": 30, "outer_seconds": 60, "cpu": [25, 30],
                "raw_bytes": 16 << 20, "archive_bytes": 16 << 20},
    "diagnose": {"child_seconds": 180, "outer_seconds": 240, "cpu": [175, 180],
                 "raw_bytes": 256 << 20, "archive_bytes": 128 << 20}}
AS_LIMIT, FILE_LIMIT, NOFILE = 1 << 30, 64 << 20, 64
CHUNK_BYTES, MAX_EVENT_BYTES, RETURN_RESERVE = 8 << 20, 1 << 20, 1 << 16
FAILURE_RESERVE = 2 << 20
