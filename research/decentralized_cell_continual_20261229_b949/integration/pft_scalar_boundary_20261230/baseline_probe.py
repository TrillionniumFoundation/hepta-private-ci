"""Read fixed scalar admission only; no model, fit, or decomposition executes."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import json
from pathlib import Path
import sys
import warnings
from unittest.mock import patch
import numpy as np

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "base"))
from tools.parameter_field import margin_readout as margin
from tools.parameter_field import mergeable_readout as mergeable
from tools.parameter_field import summary_transport as transport
from tools.parameter_field import completion_readout as completion
from tools.parameter_field import metric_margin_readout as metric
from tools.parameter_field import observable_readout as observable

class DecompositionReached(RuntimeError):
    pass

def no_decomposition(*args, **kwargs):
    raise DecompositionReached("scalar passed before decomposition")

summary = mergeable.Summary(np.ones((1, 1)), np.zeros((1, 2)), 0., (0,), "fixed")
field = np.array([[2.], [0.]])
def residual(value):
    altered = mergeable.Summary(summary.r, summary.rhs, value, summary.row_ids, summary.coordinate_id)
    return mergeable._validate(altered)[3]
def recover(value):
    with patch.object(np.linalg, "svd", no_decomposition):
        mergeable.recover(summary, rcond=value)
def completion_drift(value):
    completion.completion_margin_patch(field, [[1.]], [0], 1.,
        query_ids=[0], coordinate_id="fixed", max_protected_drift=value)
    return "accepted-noop"
def metric_ridge(value):
    metric.minimum_metric_margin_patch(summary, "fixed", field, [1.], 0, 1., value)
    return "accepted-noop"
def epsilon(value):
    with patch.object(np.linalg, "norm", no_decomposition):
        transport.perturbation_bound(summary, np.zeros((2, 1)), ridge=1.,
            drift_spectral_bound=value, evidence_scope="fixed-interface-control")

operations = {
    "margin._positive": lambda x: margin._positive(x, "control"),
    "transport._positive": lambda x: transport._positive(x, "control"),
    "observable._nonnegative": lambda x: observable._nonnegative(x, "control"),
    "summary._validate.residual": residual,
    "mergeable.recover.rcond": recover,
    "transport.perturbation_bound.epsilon": epsilon,
    "completion.max_protected_drift": completion_drift,
    "metric.minimum_metric_margin_patch.ridge": metric_ridge,
}
inputs = {
    "numpy_complex128_nonzero_imag": np.complex128(.5+2j),
    "numpy_complex128_zero_imag": np.complex128(.5+0j),
    "python_complex": .5+2j,
    "python_bool": True,
    "numpy_bool": np.bool_(True),
    "zero_dim_bool_true": np.array(True),
    "zero_dim_bool_false": np.array(False),
    "nan": float("nan"),
    "positive_infinity": float("inf"),
    "negative_infinity": -float("inf"),
    "positive_python_float": .5,
    "positive_numpy_float": np.float64(.5),
}
rows = []
for name, operation in operations.items():
    for label, value in inputs.items():
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            try:
                result = operation(value)
                status, detail = "accepted", repr(result)
            except DecompositionReached as error:
                status, detail = "passed_scalar_gate_decomposition_blocked", str(error)
            except Exception as error:
                status, detail = "rejected", type(error).__name__+": "+str(error)
        rows.append({"operation": name, "input": label, "input_type": type(value).__name__,
            "status": status, "detail": detail,
            "warnings": [{"category": item.category.__name__, "message": str(item.message)} for item in caught]})
print(json.dumps({"schema": "hepta.pft.scalar-boundary.baseline.v1",
    "source_commit": "cfd765bee95f5beff7a4985ab5b9d11f890d0e39",
    "numpy_version": np.__version__, "python_version": sys.version,
    "interface_calls": len(rows), "model_forwards": 0, "fits": 0,
    "decompositions_blocked": True, "rows": rows}, indent=2, allow_nan=False))
