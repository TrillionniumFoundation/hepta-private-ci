"""Explicit-feature HCSN inference sessions with source-bound state replay.

This is an isolated research adapter, not a CellOwner or execution authority.
Weights are loaded once; each session owns its own recurrent state. No fitting.
"""
from dataclasses import asdict
import hashlib
import io
import json
from pathlib import Path

import numpy as np

from compile_weights import HERE, canonical, digest
from evaluate import read_manifest, read_tensor
from rules import INPUT_NAMES, RULE_NAMES, validate_inputs

PROFILE = "hepta.hcsn.direct-programmed-session.v1"


class DirectStemRuntime:
    def __init__(self, directory, device="cpu"):
        import torch
        from config import HCSNConfig
        from model import HCSNStem

        if device not in ("cpu", "cuda"):
            raise ValueError("device must be cpu or cuda")
        if device == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("Requested GPU is unavailable")
        self.torch, self.device = torch, device
        self.root, self.manifest = read_manifest(directory)
        source_names = {"direct_programmed_stem_20261227/compile_weights.py",
                        "direct_programmed_stem_20261227/rules.py",
                        "rsi_stem_20261227/config.py", "rsi_stem_20261227/model.py"}
        if set(self.manifest["source_hashes"]) != source_names:
            raise ValueError("Construction source inventory is incomplete")
        supplied = HCSNConfig(**self.manifest["config"])
        expected = HCSNConfig(width=supplied.width, layers=supplied.layers,
            input_dim=len(INPUT_NAMES), heads={"rules": {"kind": "mse", "dim": len(RULE_NAMES)}},
            initial_boundary=0.375, initial_ready=1.0)
        if asdict(supplied) != asdict(expected):
            raise ValueError("Unsupported dynamics profile")
        self.config = supplied
        model = HCSNStem(supplied, device="meta", dtype=torch.float32)
        model.to_empty(device=device)
        model.requires_grad_(False)
        model.eval()
        inventory = self.manifest["tensors"]
        by_name = {row["name"]: row for row in inventory}
        if len(by_name) != len(inventory) or set(by_name) != set(dict(model.named_parameters())):
            raise ValueError("Tensor inventory differs from the executable graph")
        with torch.inference_mode():
            for name, parameter in model.named_parameters():
                row = by_name[name]
                value = read_tensor(self.root, row)
                if (value.shape != tuple(parameter.shape) or row["elements"] != parameter.numel()
                        or row["dtype"] != "float32"):
                    raise ValueError("Tensor shape differs from parameter " + name)
                parameter.copy_(torch.from_numpy(value))
        if sum(p.numel() for p in model.parameters()) != self.manifest["total_parameters"]:
            raise ValueError("Parameter count differs from the manifest")
        self.model = model
        self.identity = self.manifest["identity"]
        self.runtime_sha256 = digest(Path(__file__))

    def session(self, owner_scope, generation=0):
        return StemSession(self, owner_scope, generation)


class StemSession:
    def __init__(self, runtime, owner_scope, generation):
        if (not isinstance(owner_scope, dict) or set(owner_scope) != {"principal", "run", "cell"}
                or any(not isinstance(v, str) or not v or len(v) > 256 for v in owner_scope.values())):
            raise ValueError("scope requires nonempty principal, run and cell identifiers")
        if type(generation) is not int or generation < 0:
            raise ValueError("generation must be a nonnegative integer")
        self.runtime = runtime
        self.owner_scope = dict(owner_scope)
        self.generation, self.revision, self.steps = generation, 0, 0
        self.state = None

    def run(self, features, expected_revision):
        if type(expected_revision) is not int or expected_revision != self.revision:
            raise ValueError("stale or invalid session revision")
        validate_inputs(features)
        raw = np.asarray(features)
        if raw.dtype.kind not in "fiu" or raw.ndim != 2 or not 1 <= raw.shape[0] <= 4096:
            raise ValueError("features must be real [steps,32] with steps in 1..4096")
        validate_inputs(raw)
        values = raw.astype(np.float32)
        validate_inputs(values)
        runtime = self.runtime
        with runtime.torch.inference_mode():
            answer = runtime.model(runtime.torch.from_numpy(values[None]).to(runtime.device), state=self.state)
            hidden = answer["hidden"][0].detach().cpu().numpy().copy()
            rules = answer["heads"]["rules"][0].detach().cpu().numpy().copy()
            if not np.isfinite(hidden).all() or not np.isfinite(rules).all():
                raise ArithmeticError("Nonfinite model output; session was not advanced")
            next_state = [(b.detach().clone(), a.detach().clone()) for b, a in answer["state"]]
        self.state, self.steps, self.revision = next_state, self.steps + len(values), self.revision + 1
        return {"schema": PROFILE, "model_identity": runtime.identity,
                "owner_scope": dict(self.owner_scope), "generation": self.generation,
                "revision": self.revision, "steps": self.steps,
                "features_sha256": hashlib.sha256(values.tobytes()).hexdigest(),
                "raw_hidden": hidden, "rules": rules, "rule_names": list(RULE_NAMES),
                "input_profile": "explicit_typed_features_v1", "hidden_profile": "raw_hidden_v1",
                "native_cell_port_adoption": False, "effect_authority": "none"}

    def save(self, directory):
        if self.state is None:
            raise ValueError("Cannot snapshot an unexecuted session")
        output = Path(directory)
        output.mkdir(parents=True, exist_ok=False)
        arrays = {f"layer_{i}_{name}": part.detach().cpu().numpy()
                  for i, pair in enumerate(self.state) for name, part in zip(("b", "a"), pair)}
        with (output / "state.npz").open("xb") as stream:
            np.savez(stream, **arrays)
        value = {"schema": PROFILE, "model_identity": self.runtime.identity,
                 "runtime_sha256": self.runtime.runtime_sha256,
                 "owner_scope": dict(self.owner_scope), "generation": self.generation,
                 "revision": self.revision, "steps": self.steps,
                 "state_sha256": digest(output / "state.npz"),
                 "state_path": "state.npz", "effect_authority": "none",
                 "native_cell_port_adoption": False}
        value["identity"] = hashlib.sha256(canonical(value)).hexdigest()
        (output / "manifest.json").write_bytes(canonical(value) + b"\n")
        return value

    def restore(self, directory):
        if self.revision or self.state is not None:
            raise ValueError("Restore requires a fresh session")
        root = Path(directory).resolve()
        value = json.loads((root / "manifest.json").read_text())
        identity = value.pop("identity")
        if hashlib.sha256(canonical(value)).hexdigest() != identity:
            raise ValueError("Snapshot manifest identity mismatch")
        if (value["schema"] != PROFILE or value["model_identity"] != self.runtime.identity
                or value["runtime_sha256"] != self.runtime.runtime_sha256
                or value["owner_scope"] != self.owner_scope
                or type(value["generation"]) is not int or value["generation"] < 0
                or value["generation"] != self.generation
                or value["state_path"] != "state.npz" or value["effect_authority"] != "none"
                or value["native_cell_port_adoption"] is not False
                or type(value["revision"]) is not int or type(value["steps"]) is not int
                or not 1 <= value["revision"] <= value["steps"] <= value["revision"] * 4096):
            raise ValueError("Snapshot scope, generation or profile differs")
        path = root / "state.npz"
        if path.is_symlink():
            raise ValueError("Snapshot state must be a regular artifact")
        maximum_bytes = self.runtime.config.layers * self.runtime.config.width * 8 + 65536
        with path.open("rb") as stream:
            payload = stream.read(maximum_bytes + 1)
        if len(payload) > maximum_bytes or hashlib.sha256(payload).hexdigest() != value["state_sha256"]:
            raise ValueError("Snapshot state identity mismatch")
        names = [f"layer_{i}_{name}" for i in range(self.runtime.config.layers) for name in ("b", "a")]
        parts = []
        with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
            if sorted(archive.files) != sorted(names):
                raise ValueError("Snapshot state inventory differs")
            for name in names:
                array = archive[name]
                if (array.dtype != np.dtype("float32") or array.shape != (1, self.runtime.config.width)
                        or not np.isfinite(array).all() or np.any(array < -2e-6) or np.any(array > 1+2e-6)):
                    raise ValueError("Snapshot state shape or range differs")
                parts.append(self.runtime.torch.from_numpy(array.copy()).to(self.runtime.device))
        self.state = list(zip(parts[::2], parts[1::2]))
        self.revision, self.steps = value["revision"], value["steps"]
        return identity
