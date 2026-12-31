"""Immutable max-linear NDU head with semantic admission and rounding intervals."""
import hashlib
import io
import json
import math
from pathlib import Path
from types import MappingProxyType
import zipfile

import numpy as np

from ..numeric_belief_20261231.model import Belief
from .compiler import compile_head, canonical, exact, outward, RUNTIME as COMPILER_RUNTIME

RUNTIME = hashlib.sha256(Path(__file__).read_bytes()+COMPILER_RUNTIME.encode()).hexdigest()


def unpack(raw):
    if type(raw) is not bytes or len(raw) > 16777216:
        raise ValueError("bounded immutable NDU artifact required")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (not 1 <= len(entries) <= 29 or sum(item.file_size for item in entries) > 16777216
                or len({item.filename for item in entries}) != len(entries)):
            raise ValueError("bounded nonduplicate NDU archive required")
        arrays = {}
        for item in entries:
            if not item.filename.endswith(".npy") or not item.filename[:-4].isidentifier():
                raise ValueError("canonical NDU array member name required")
            payload = archive.read(item)
            stream = io.BytesIO(payload)
            version = np.lib.format.read_magic(stream)
            if version == (1, 0):
                shape, fortran, dtype = np.lib.format.read_array_header_1_0(stream)
            elif version == (2, 0):
                shape, fortran, dtype = np.lib.format.read_array_header_2_0(stream)
            else:
                raise ValueError("bounded NDU NPY version required")
            if (dtype.str not in ("<f4", "<f8", "<i4", "|u1") or len(shape) > 2
                    or any(type(size) is not int or size < 0 for size in shape)):
                raise ValueError("bounded NDU primitive array layout required")
            count = math.prod(shape)
            if stream.tell()+count*dtype.itemsize != len(payload):
                raise ValueError("NDU declared array extent differs from retained bytes")
            array = np.frombuffer(payload, dtype=dtype, count=count, offset=stream.tell())
            arrays[item.filename[:-4]] = array.reshape(shape, order="F" if fortran else "C").copy()
    if "metadata" not in arrays or arrays["metadata"].dtype != np.dtype("u1") or arrays["metadata"].ndim != 1:
        raise ValueError("NDU byte metadata required")
    metadata = json.loads(arrays.pop("metadata").tobytes())
    return metadata, arrays


class NDUHead:
    """The head proposes a terminal action or one more observation; no dispatch."""
    def __setattr__(self, name, value):
        if getattr(self, "_sealed", False):
            raise AttributeError("immutable NDU head")
        object.__setattr__(self, name, value)

    def __init__(self, raw, model):
        if type(model) is not Belief:
            raise ValueError("explicit numeric Belief required")
        metadata, arrays = unpack(raw)
        expected_raw, expected = compile_head(model, arrays["utility"], arrays["action_cost"],
            arrays["observation_cost"], arrays["discount"], metadata["horizon"])
        _, expected_arrays = unpack(expected_raw)
        if metadata != expected or set(arrays) != set(expected_arrays):
            raise ValueError("NDU model/objective/compiler identity mismatch")
        for name, array in arrays.items():
            wanted = expected_arrays[name]
            if (array.dtype != wanted.dtype or array.shape != wanted.shape
                    or array.tobytes() != wanted.tobytes()):
                raise ValueError("NDU exact semantic pullback mismatch: "+name)
            arrays[name] = np.frombuffer(array.tobytes(), dtype=array.dtype).reshape(array.shape)
        self.weights = MappingProxyType(arrays)
        self.metadata_bytes = canonical(metadata)
        self.identity, self.model, self.horizon = metadata["identity"], model, metadata["horizon"]
        self.actions = metadata["actions"]
        self.artifact_sha256 = hashlib.sha256(raw).hexdigest()
        self._sealed = True

    def select(self, state, horizon=None):
        self.model.validate(state)
        horizon = self.horizon if horizon is None else horizon
        if type(horizon) is not int or not 0 <= horizon <= self.horizon:
            raise ValueError("remaining horizon outside compiled profile")
        key = ("genesis" if state.cursor == 0 else "ordinary")+"_"+str(horizon)
        # The certificate is conditional on these actual materialized F64
        # posterior values. It does not certify log/exp/filter approximation.
        q = tuple(exact(value) for value in state.joint.ravel())
        weight, quantization = self.weights[key], self.weights[key+"_rounding"]
        policies = self.weights[key+"_policy"]
        values, bounds = [], []
        mass = sum(q)
        for row, delta in zip(weight, quantization):
            values.append(sum(exact(coefficient)*probability for coefficient, probability in zip(row, q)))
            bounds.append(exact(delta)*mass)
        best = max(range(len(values)), key=lambda i: values[i])
        action = int(policies[best, 0])
        lower = [value-error for value, error in zip(values, bounds)]
        upper = [value+error for value, error in zip(values, bounds)]
        action_lower = max(lower[i] for i in range(len(values)) if policies[i, 0] == action)
        other_upper = max(upper[i] for i in range(len(values)) if policies[i, 0] != action)
        return dict(schema="hepta.ndu-alpha-decision.v1", head=self.identity, runtime=RUNTIME,
                    model=self.model.identity, cursor=state.cursor, remaining_horizon=horizon,
                    table=key, policy_row=best, action=action,
                    kind="observe" if action == self.actions else "terminal",
                    child_rows=policies[best, 1:].tolist(), value=float(values[best]),
                    stored_policy_value_interval=[outward(values[best], False), outward(values[best], True)],
                    optimal_value_interval=[outward(max(lower), False), outward(max(upper), True)],
                    selected_policy_regret_bound=outward(max(0, max(upper)-lower[best]), True),
                    action_stable_to_weight_rounding=action_lower > other_upper,
                    arithmetic="exact rational dots of stored F32 rows and materialized F64 posterior",
                    interval_scope="coefficient rounding conditional on actual F64 joint, excluding filter/exp error",
                    external_action_executed=False)
