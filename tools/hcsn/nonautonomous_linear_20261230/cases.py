"""Predeclared inputs for one fixed-grid linear-drift qualification."""

PARAMETER_ORDER = ("x", "sigma", "a", "b")
OUTPUT_ORDER = ("M", "JT", "F1")
GRID_LEVELS = (32, 64, 128, 256)
TIME_HORIZON = 2.0
REFRACTORY = 0.25

# All values are exact binary64 numbers.  Family membership is fixed before any run.
FAMILIES = (
    ("neutral", (0.5, 0.75, 0.0, 0.0)),
    ("constant_negative", (0.5, 0.75, -0.25, 0.0)),
    ("ramp_up", (0.5, 0.75, -0.125, 0.25)),
    ("ramp_down", (0.5, 0.75, 0.125, -0.25)),
)
EXTRA = (
    ("corner_small_slow_up", (0.25, 0.5, -0.25, 0.25)),
    ("corner_far_slow_positive", (1.0, 0.5, 0.25, 0.25)),
    ("corner_small_fast_negative", (0.25, 1.0, -0.25, -0.25)),
    ("corner_far_fast_up", (1.0, 1.0, 0.0, 0.125)),
)
CONSTANT_FAMILIES = ("neutral", "constant_negative")


def specs():
    """Return fresh dictionaries, with no tensor construction or model calls."""
    result = [
        {"name": f"{family}_N{N}", "family": family,
         "parameters": list(parameters), "N": N,
         "constant_drift": family in CONSTANT_FAMILIES,
         "grid_family": True}
        for family, parameters in FAMILIES for N in GRID_LEVELS
    ]
    result.extend(
        {"name": f"{name}_N64", "family": name,
         "parameters": list(parameters), "N": 64,
         "constant_drift": False, "grid_family": False}
        for name, parameters in EXTRA
    )
    return result
