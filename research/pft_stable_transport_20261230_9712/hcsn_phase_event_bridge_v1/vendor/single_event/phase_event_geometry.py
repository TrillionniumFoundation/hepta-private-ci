"""Four-state Phase field wiring for a NEW deterministic neural event.

No PhaseNetwork import or model evaluation occurs here. The caller supplies
builtin lists obtained from the frozen _flow return values. This is not a
financial-default event and is not an existing mechanism of PhaseNetwork.
"""
from fractions import Fraction
from event_pullback import ZERO, ONE, run

SCHEMA = "hepta.hcsn.phase-single-event-geometry.v1"
STATE_ORDER = ("z0", "a0", "z1", "a1")
SEVEN_COLUMNS = (0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 15)
THRESHOLD_INDEX = 14
RESET_INDEX = 15
PARAMETER_COUNT = 16


def phase_reset_geometry(state_minus, threshold, reset_value, *, trace=None):
    """g=q[0]-threshold; R=(reset_value,q[1],q[2],q[3]).

    Returns the actual supplied guard residual. It never projects state_minus
    onto the guard. event_pullback separately requires this residual to be zero.
    Domain validity, event isolation and trajectories are caller obligations.
    """
    def calculate(w):
        q = w.vector(state_minus, 4)
        h, reset = w.scalar(threshold), w.scalar(reset_value)
        aq = [[ZERO for _ in range(4)] for _ in range(4)]
        for j in range(1, 4):
            aq[j][j] = ONE
        gtheta = [ZERO for _ in range(PARAMETER_COUNT)]
        gtheta[THRESHOLD_INDEX] = Fraction(-1)
        rtheta = [[ZERO for _ in range(PARAMETER_COUNT)] for _ in range(4)]
        rtheta[0][RESET_INDEX] = ONE
        return dict(
            geometry_schema=SCHEMA, state_order=list(STATE_ORDER),
            parameter_count=PARAMETER_COUNT,
            threshold_index=THRESHOLD_INDEX, reset_index=RESET_INDEX,
            guard_value=w.sub(q[0], h), state_plus=[reset, q[1], q[2], q[3]],
            guard_q=[ONE, ZERO, ZERO, ZERO], guard_t=ZERO,
            reset_q=aq, reset_t=[ZERO for _ in range(4)],
            guard_theta=gtheta, reset_theta=rtheta,
            existing_financial_default_semantics=False,
            flow_evaluations_performed=0, event_location_performed=False,
            source_domain_validity_verified=False)
    return run("phase_reset_geometry", trace, calculate)


def phase_parameter_columns(raw_fp, *, trace=None):
    """Frozen Phase _flow fp (4x16) -> fourteen eta columns + zero h/r partials.

    Fixed maturity, coupon reference, gains, epsilon and adaptation are not
    optimization coordinates of this helper. Zero h/r columns mean only that
    the continuous vector field has no DIRECT dependence on the new parameters.
    State sensitivity and event dependence are not zeroed.
    """
    def calculate(w):
        fp = w.matrix(raw_fp, 4, 16)
        selected = [[row[j] for j in SEVEN_COLUMNS] + [ZERO, ZERO] for row in fp]
        return dict(
            geometry_schema=SCHEMA, source_fp_shape=[4, 16],
            selected_original_columns=list(SEVEN_COLUMNS),
            f_theta=selected, parameter_count=PARAMETER_COUNT,
            direct_threshold_reset_columns_zero=True,
            model_evaluations_performed=0)
    return run("phase_parameter_columns", trace, calculate)
