"""Sparse lattice inference composed with the actual HCSN phase dynamics."""

import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

from .artifacts import CheckpointReader
from .hcsn_adapter import HCSNCell, HCSNState
from .program import (CHANNELS, FAMILIES, GRIDS, MODEL_SCHEMA, coordinates,
                      family_name, knowledge_field, source_identity, specification,
                      tensor_specs)


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate head patch JSON key: {key}")
        result[key] = value
    return result


def _nonfinite_json_constant(value):
    raise ValueError(f"nonfinite head patch JSON constant: {value}")


class StructuredStem:
    """Explicit-state, typed numeric stem. It does not tokenize natural language."""

    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.reader = CheckpointReader(self.directory, cache_chunks=16)
        self.metadata = self.reader.manifest["metadata"]
        if self.metadata.get("schema") != MODEL_SCHEMA:
            raise ValueError("not a structured HCSN parameter-field model")
        label = self.metadata.get("label")
        if type(label) is not str or label not in GRIDS:
            raise ValueError("unknown model scale")
        expected = specification(label)
        if set(self.metadata) != set(expected) | {"compiler_source_sha256"}:
            raise ValueError("model metadata fields do not match the exact specification")
        for key, value in expected.items():
            actual = json.dumps(self.metadata[key], sort_keys=True, allow_nan=False)
            if actual != json.dumps(value, sort_keys=True, allow_nan=False):
                raise ValueError(f"model specification mismatch: {key}")
        compiler = self.metadata["compiler_source_sha256"]
        if (type(compiler) is not str or len(compiler) != 64
                or any(char not in "0123456789abcdef" for char in compiler)):
            raise ValueError("invalid compiler source identity")
        if compiler != source_identity():
            raise ValueError("checkpoint compiler source differs from the loaded program")
        if self.reader.manifest["counts"]["parameter_scalars"] != expected["stored_parameter_count"]:
            raise ValueError("actual scalar count differs from model specification")
        self.grid = tuple(self.metadata["grid"])
        specs = {spec.name:spec for spec in tensor_specs(self.metadata["label"])}
        if set(self.reader.tensors) != set(specs):
            raise ValueError("unconsumed or missing model tensors")
        for name,spec in specs.items():
            tensor = self.reader.tensors[name]
            if (tuple(tensor["shape"]) != tuple(spec.shape)
                    or tensor["category"] != spec.category or tensor["owner"] != spec.owner):
                raise ValueError("model tensor layout/owner mismatch")
        for role in FAMILIES:
            tensor = self.reader.tensors.get(f"{role}_field")
            if tensor is None or tuple(tensor["shape"]) != self.grid+(14,):
                raise ValueError("missing or incompatible family parameter field")
        if tuple(self.reader.tensors["role_heads"]["shape"]) != (7,14,14):
            raise ValueError("incompatible role heads")
        self.heads = self.reader.read_slice("role_heads", 0, 7*14*14).reshape(7,14,14)
        self.crease = self.reader.read_slice("crease_parameters",0,9).astype(np.float64)
        profile = self.reader.read_slice("cell_profile", 0, 2)
        self.cell = HCSNCell(dt=float(profile[0]), risk_weight=float(profile[1]))
        self.base_digest = hashlib.sha256((self.directory/"manifest.json").read_bytes()).hexdigest()
        self.generation = 0

    @property
    def model_digest(self):
        identity = bytes.fromhex(self.base_digest) + self.heads.astype("<f4").tobytes()
        return hashlib.sha256(identity).hexdigest()

    def initial_state(self):
        return self.cell.initial_state()

    def field(self, role, values):
        role = family_name(role)
        a = coordinates(values)
        if a.shape != (4,):
            raise ValueError("field evaluates one typed event at a time")
        axes = [np.linspace(-1,1,self.grid[0]), np.linspace(-1,1,self.grid[1]),
                np.linspace(0,1,self.grid[2]), np.linspace(0,1,self.grid[3])**2]
        stencils = []
        for dim,nodes in enumerate(axes):
            low = min(max(int(np.searchsorted(nodes,a[dim],side="right"))-1,0),len(nodes)-2)
            if dim < 2:
                first = min(max(low-1,0),len(nodes)-4)
                indices = np.arange(first,first+4)
                weights = []
                for j in indices:
                    weights.append(float(np.prod([(a[dim]-nodes[k])/(nodes[j]-nodes[k])
                                                   for k in indices if j != k])))
            else:
                indices = np.array([low,low+1])
                alpha = (a[dim]-nodes[low])/(nodes[low+1]-nodes[low])
                weights = [1-alpha,alpha]
            stencils.append(list(zip(map(int,indices),weights)))
        output = np.zeros(14, dtype=np.float64)
        for choice in itertools.product(*stencils):
            weight = float(np.prod([item[1] for item in choice]))
            if weight == 0:
                continue
            vertex = int(np.ravel_multi_index(tuple(item[0] for item in choice),self.grid))
            output += weight*self.reader.read_slice(f"{role}_field", vertex*14, 14)
        c = self.crease
        absolute = c[4]*max(c[0]*a[0]+c[1]*a[1],0) + c[5]*max(c[2]*a[0]+c[3]*a[1],0)
        output[9] += c[6]*absolute
        output[10] *= c[7]+absolute
        output[13] += c[8]*absolute
        result = self.heads[FAMILIES.index(role)].astype(np.float64) @ output
        if not np.all(np.isfinite(result)):
            raise ArithmeticError("nonfinite parameter-field output")
        return result

    def step(self, role, values, state=None):
        before = self.initial_state() if state is None else state
        if isinstance(before, dict):
            before = HCSNState(**before)
        output = self.field(role, values)
        result = self.cell.step(before, float(output[0]), float(output[1])).to_dict()
        result["outputs"] = output.tolist()
        result["family"] = family_name(role)
        result["model_digest"] = self.model_digest
        result["generation"] = self.generation
        result["executed_external_action"] = False
        return result

    def project_cell_v1(self, step):
        """Explicit bounded numeric projection, not a native owner invocation."""
        drive = np.asarray(step["outputs"], dtype=np.float64)
        state = step["state"]
        prediction = drive.copy()
        prediction[:5] = [state["x"], state["v"], step["margin"], step["risk"], step["call"]]
        if not np.all(np.isfinite(drive)) or not np.all(np.isfinite(prediction)):
            raise ValueError("nonfinite Cell projection")
        if np.max(np.abs(drive)) > 8 or np.max(np.abs(prediction)) > 8:
            raise ValueError("out-of-range Cell V1 values; no silent clipping")
        scale = 1 << 24
        return dict(schema="hepta.hcsn.stem.q24-projection.v1",
                    drive=np.rint(drive*scale).astype(np.int64).tolist(),
                    prediction=np.rint(prediction*scale).astype(np.int64).tolist(),
                    model_digest=step["model_digest"], family=step["family"],
                    projection_id="fourteen-channel-state-first-five.v1",
                    runtime_owner_call=False)

    def snapshot(self, state):
        if isinstance(state, HCSNState):
            state = dict(x=state.x, v=state.v, b=state.b)
        checked = self.cell.operator.state([state[k] for k in ("x","v","b")])
        return dict(schema="hepta.hcsn.stem.snapshot.v1", model_digest=self.model_digest,
                    generation=self.generation,
                    state=dict(zip(("x","v","b"), map(float,checked))))

    def restore(self, snapshot):
        if snapshot.get("schema") != "hepta.hcsn.stem.snapshot.v1":
            raise ValueError("snapshot schema")
        if (snapshot.get("model_digest") != self.model_digest
                or type(snapshot.get("generation")) is not int
                or snapshot["generation"] != self.generation):
            raise ValueError("state migration required after a weight change")
        state = snapshot["state"]
        checked = self.cell.operator.state([state[k] for k in ("x","v","b")])
        return HCSNState(*map(float, checked))

    def save_heads(self, path):
        """Persist edited coefficients with an immutable base binding."""
        p = Path(path)
        payload = dict(schema="hepta.hcsn.stem.head-patch.v1", base_digest=self.base_digest,
                       model_digest=self.model_digest, generation=self.generation,
                       shape=[7,14,14], dtype="float32",
                       heads=self.heads.astype(np.float32).tolist())
        with p.open("x") as stream:
            json.dump(payload, stream, sort_keys=True, allow_nan=False, indent=2)
            stream.write("\n")
        return payload

    def load_heads(self, path):
        """Load an exact base-bound research patch, including explicit rollback.

        The supplied generation may be older than the current local generation.
        This is a local restore facility, not production monotone admission or a
        quality/authority decision. A production owner must supply those gates.
        """
        with Path(path).open("rb") as stream:
            raw = stream.read((1 << 20) + 1)
        if len(raw) > 1 << 20:
            raise ValueError("head patch exceeds its bounded JSON envelope")
        payload = json.loads(raw, object_pairs_hook=_unique_json_object,
                             parse_constant=_nonfinite_json_constant)
        fields = {"schema", "base_digest", "model_digest", "generation", "shape", "dtype", "heads"}
        if not isinstance(payload, dict) or set(payload) != fields:
            raise ValueError("head patch fields do not match the exact schema")
        if payload.get("schema") != "hepta.hcsn.stem.head-patch.v1" or payload.get("base_digest") != self.base_digest:
            raise ValueError("head patch base identity mismatch")
        shape = payload["shape"]
        if (not isinstance(shape, list) or any(type(dim) is not int for dim in shape)
                or shape != [7, 14, 14] or payload["dtype"] != "float32"):
            raise ValueError("head patch declared shape or dtype mismatch")
        heads = payload["heads"]
        if (not isinstance(heads, list) or len(heads) != 7
                or any(not isinstance(rows, list) or len(rows) != 14 for rows in heads)
                or any(not isinstance(row, list) or len(row) != 14 for rows in heads for row in rows)
                or any(type(value) not in (int, float) for rows in heads for row in rows for value in row)):
            raise ValueError("head patch requires a numeric 7x14x14 array")
        value = np.asarray(payload["heads"], dtype=np.float32)
        if value.shape != (7,14,14) or not np.all(np.isfinite(value)):
            raise ValueError("invalid head coefficients")
        digest = hashlib.sha256(bytes.fromhex(self.base_digest)+value.astype("<f4").tobytes()).hexdigest()
        if digest != payload.get("model_digest"):
            raise ValueError("head patch digest mismatch")
        generation = payload.get("generation")
        if type(generation) is not int or generation < 0:
            raise ValueError("invalid generation")
        self.heads = value
        self.generation = generation


class AnalyticStem:
    """Compact direct-formula control: same assigned functions, no lattice."""

    def __init__(self, *, dt=float(np.float32(0.1)), risk_weight=1.0):
        self.cell = HCSNCell(dt=dt, risk_weight=risk_weight)

    def initial_state(self):
        return self.cell.initial_state()

    def field(self, role, values):
        return knowledge_field(role, values)

    def step(self, role, values, state=None):
        before = self.initial_state() if state is None else state
        if isinstance(before, dict):
            before = HCSNState(**before)
        output = self.field(role, values)
        result = self.cell.step(before, float(output[0]), float(output[1])).to_dict()
        result["outputs"] = output.tolist()
        return result
