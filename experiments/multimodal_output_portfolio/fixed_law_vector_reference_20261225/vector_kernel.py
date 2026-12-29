"""Identity-bound original F64 driver; external Fraction risks are separate."""
import hashlib
import importlib.util
from pathlib import Path

SHA = "12ac94cab9321c63c553d930e0962def3068386294599b066e7791bf96e7f4fd"


def load_driver():
    path = Path(__file__).resolve().parent / "upstream/weighted_implicit_feedback.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("The original weighted driver bytes differ")
    import sys
    name = "_fixed_law_vector_frozen_weighted_driver"
    if name in sys.modules:
        module = sys.modules[name]
        if Path(module.__file__).resolve() != path:
            raise ValueError("A different frozen driver is already loaded")
        return module
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        del sys.modules[name]
        raise
    return module


def backup(driver, action, probabilities, children):
    # Risk-possible but nominal-zero children stay in the witness/work vector.
    # Only their numerical NDU contribution is absent from this local kernel.
    values = tuple(None if p == 0 else child.utility
                   for p, child in zip(probabilities, children))
    step = driver.implicit_bernoulli(values, probabilities[1],
        driver.coefficients_from_features(action.features), driver.REFERENCE_BOX)
    value = driver.subtract_current_fee(step, action.current_ndu_fee)
    return value, {"value": step.value, "residual": step.residual,
                   "monotonicity_margin": step.monotonicity_margin,
                   "current_ndu_fee": action.current_ndu_fee}
