"""Declared invalid inputs; CPU/meta only and no hidden successful evaluations."""

import numpy as np
import torch
from . import operator, reference

OP_SPECS = (
    ("operator_x_plain", 0, "plain", 0.5),
    ("operator_sigma_plain", 1, "plain", 0.75),
    ("operator_a_plain", 2, "plain", 0.0),
    ("operator_b_plain", 3, "plain", 0.0),
    ("operator_x_float32", 0, "float32", 0.5),
    ("operator_sigma_float32", 1, "float32", 0.75),
    ("operator_a_float32", 2, "float32", 0.0),
    ("operator_b_float32", 3, "float32", 0.0),
    ("operator_x_shape", 0, "shape", 0.5),
    ("operator_sigma_shape", 1, "shape", 0.75),
    ("operator_a_shape", 2, "shape", 0.0),
    ("operator_b_shape", 3, "shape", 0.0),
    ("operator_x_meta", 0, "meta", None),
    ("operator_sigma_meta", 1, "meta", None),
    ("operator_a_meta", 2, "meta", None),
    ("operator_b_meta", 3, "meta", None),
    ("operator_x_nan", 0, "nan", None),
    ("operator_sigma_nan", 1, "nan", None),
    ("operator_a_nan", 2, "nan", None),
    ("operator_b_nan", 3, "nan", None),
    ("operator_x_below", 0, "value", 0.125),
    ("operator_x_above", 0, "value", 1.25),
    ("operator_sigma_below", 1, "value", 0.25),
    ("operator_sigma_above", 1, "value", 1.25),
    ("operator_a_below", 2, "value", -0.5),
    ("operator_a_above", 2, "value", 0.5),
    ("operator_b_below", 3, "value", -0.5),
    ("operator_b_above", 3, "value", 0.5),
    ("operator_x_positive_infinity", 0, "positive_inf", None),
    ("operator_b_negative_infinity", 3, "negative_inf", None),
    ("operator_x_integer_dtype", 0, "int_tensor", 1),
    ("operator_x_boolean_dtype", 0, "bool_tensor", True),
    ("operator_b_complex_dtype", 3, "complex_tensor", 0.0),
    ("operator_x_sparse", 0, "sparse", 0.5),
    ("operator_N_bool", "N", "plain", True),
    ("operator_N_zero", "N", "plain", 0),
    ("operator_N_negative", "N", "plain", -32),
    ("operator_N_31", "N", "plain", 31),
    ("operator_N_33", "N", "plain", 33),
    ("operator_N_512", "N", "plain", 512),
    ("operator_N_float", "N", "plain", 32.0),
    ("operator_N_tensor", "N", "int_tensor", 32),
    ("operator_N_numpy_integer", "N", "numpy_int", 32),
    ("operator_N_none", "N", "plain", None),
)
REF_SPECS = (
    ("reference_x_integer", 0, "plain", 1),
    ("reference_sigma_bool", 1, "plain", True),
    ("reference_a_float32", 2, "float32", 0.0),
    ("reference_b_array", 3, "shape", 0.0),
    ("reference_x_tensor", 0, "tensor", 0.5),
    ("reference_sigma_meta", 1, "meta", None),
    ("reference_a_nan", 2, "nan", None),
    ("reference_b_infinity", 3, "positive_inf", None),
    ("reference_x_below", 0, "value", 0.125),
    ("reference_sigma_above", 1, "value", 1.25),
    ("reference_a_below", 2, "value", -0.5),
    ("reference_b_above", 3, "value", 0.5),
    ("reference_N_float", "N", "plain", 32.0),
    ("reference_N_numpy_integer", "N", "numpy_int", 32),
)


def _bad(kind, value, backend):
    if kind == "plain":
        return value
    if kind == "numpy_int":
        return np.int64(value)
    if kind == "meta":
        return torch.empty((), dtype=torch.float64, device="meta")
    if kind == "sparse":
        return torch.sparse_coo_tensor(torch.tensor([[0]]),
                                      torch.tensor([value], dtype=torch.float64), (1,))
    if kind in ("int_tensor", "bool_tensor", "complex_tensor", "tensor"):
        dtype = {"int_tensor": torch.int64, "bool_tensor": torch.bool,
                 "complex_tensor": torch.complex128, "tensor": torch.float64}[kind]
        return torch.tensor(value, dtype=dtype)
    if kind == "nan":
        value = float("nan")
    elif kind == "positive_inf":
        value = float("inf")
    elif kind == "negative_inf":
        value = -float("inf")
    if backend == "operator":
        return torch.tensor([value] if kind == "shape" else value,
                            dtype=torch.float32 if kind == "float32" else torch.float64)
    if kind == "shape":
        return np.array([value], dtype=np.float64)
    return np.float32(value) if kind == "float32" else value


def run(check, operator_counts, reference_counts):
    records = []
    for backend, module, specs, counters in (
        ("operator", operator, OP_SPECS, operator_counts),
        ("reference", reference, REF_SPECS, reference_counts),
    ):
        for name, field, kind, value in specs:
            before = dict(counters)
            error = None
            recognized = False
            try:
                params = [0.5, 0.75, 0.0, 0.0]
                if backend == "operator":
                    params = [torch.tensor(v, dtype=torch.float64) for v in params]
                N = 64
                invalid = _bad(kind, value, backend)
                if field == "N":
                    N = invalid
                else:
                    params[field] = invalid
                module.evaluate(*params, N, counters=counters)
            except Exception as exc:
                error = {"type": type(exc).__name__, "message": str(exc)}
                recognized = isinstance(exc, (TypeError, ValueError, RuntimeError,
                                               ArithmeticError))
            delta = {key: counters[key]-before.get(key, 0) for key in counters}
            passed = (recognized and delta.get("evaluate_attempts") == 1
                      and delta.get("evaluate_completed") == 0
                      and all(v == 0 for k, v in delta.items()
                              if k != "evaluate_attempts"))
            check("rejected_before_scientific_work", passed, name)
            records.append({"name": name, "backend": backend, "field": field,
                            "kind": kind, "declared_value": value,
                            "passed": passed, "exception": error,
                            "entry_count_deltas": delta})
    return records
