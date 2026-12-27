"""CPU constrained discount editing of an immutable programmed semantic head."""

import hashlib
import importlib.util
import json
from numbers import Real
from pathlib import Path
import sys

import numpy as np

try:
    from .rules import INPUT_NAMES, RULE_NAMES, make_rules
except ImportError:
    from rules import INPUT_NAMES, RULE_NAMES, make_rules

_HERE = Path(__file__).resolve().parent
_SOLVER = _HERE.parent / "rsi_stem_20261227/anchored_edit_candidate/anchored_edit.py"
_SPEC = importlib.util.spec_from_file_location("_hcsn_direct_anchor_solver", _SOLVER)
_MODULE = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _MODULE
_SPEC.loader.exec_module(_MODULE)
hard_edit, Tolerances = _MODULE.hard_edit, _MODULE.Tolerances


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compile_discount_patch(model_directory, output_directory, gamma=0.975):
    """Create one new head and manifest; leave the parent and its body untouched.

    Three typed outputs share gamma. All other semantic axes are protected.
    This is a chosen policy fixture, not a claim that the new policy is better.
    """
    if isinstance(gamma, (bool, np.bool_)) or not isinstance(gamma, Real):
        raise ValueError("gamma must be a real scalar")
    gamma = float(gamma)
    if not np.isfinite(gamma) or not 0 <= gamma <= 1 or abs(gamma - 0.95) < 1e-6:
        raise ValueError("gamma must be in [0,1] and differ from 0.95 by at least 1e-6")
    parent, output = Path(model_directory).resolve(), Path(output_directory).resolve()
    manifest_path = parent / "manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    identity = manifest.pop("identity", None)
    if identity != hashlib.sha256(_canonical(manifest)).hexdigest():
        raise ValueError("parent manifest identity mismatch")
    matrix, _, rule_contract = make_rules()
    if (manifest.get("schema") != "hepta.hcsn.direct-programmed.v1"
            or manifest.get("construction_kind") != "explicit_analytic_cpu_program"
            or manifest.get("semantic_dimension") != len(INPUT_NAMES)
            or manifest.get("rule_contract") != rule_contract):
        raise ValueError("unsupported parent schema or semantic rule contract")
    width = manifest["config"]["width"]
    if isinstance(width, bool) or not isinstance(width, int) or width < 32:
        raise ValueError("invalid parent hidden width")
    inventory = manifest["tensors"]

    def load(name, shape):
        entries = [item for item in inventory if item["name"] == name]
        if len(entries) != 1 or entries[0]["path"] != name + ".npy":
            raise ValueError("ambiguous or unsafe tensor entry: " + name)
        entry = entries[0]
        path = parent / entry["path"]
        with path.open("rb") as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
            if digest.hexdigest() != entry["sha256"] or stream.tell() != entry["size_bytes"]:
                raise ValueError("tensor bytes differ from manifest: " + name)
            stream.seek(0)
            array = np.load(stream, allow_pickle=False)
        if (array.shape != shape or entry["shape"] != list(shape)
                or array.dtype != np.dtype("<f4") or not np.isfinite(array).all()):
            raise ValueError("invalid stored tensor: " + name)
        return array, entry

    basis, basis_entry = load("input_projection.weight", (width, 32))
    head, head_entry = load("heads.rules.weight", (len(RULE_NAMES), width))
    e, old = basis.astype(np.float64), head.astype(np.float64)
    if (np.max(np.abs(e.T @ e - np.eye(32))) > 2e-6
            or np.max(np.abs(old - matrix @ e.T)) > 2e-6):
        raise ValueError("parent semantic basis or literal head is inconsistent")
    coordinate = INPUT_NAMES.index("next_value")
    axes = np.eye(32)
    old_keys = np.delete(axes, coordinate, axis=1)
    new_keys = axes[:, coordinate:coordinate + 1]
    target_names = ("continuation_value", "chosen_ndu_score", "bellman_residual")
    target = np.zeros((len(RULE_NAMES), 1))
    target[[RULE_NAMES.index(name) for name in target_names], 0] = gamma - 0.95
    candidate = hard_edit(old_keys, new_keys, target, tolerances=Tolerances())
    conflict = hard_edit(axes, new_keys, target, tolerances=Tolerances())
    if not candidate.accepted or candidate.delta is None or conflict.accepted or conflict.delta is not None:
        raise ArithmeticError("feasible edit or full-rank conflict decision failed")
    new = (old + candidate.delta @ e.T).astype("<f4")
    effective_delta = (new.astype(np.float64) - old) @ e
    old_error = float(np.max(np.abs(effective_delta @ old_keys)))
    new_error = float(np.max(np.abs(effective_delta @ new_keys - target)))
    if not np.isfinite(new).all() or max(old_error, new_error) > 2e-6:
        raise ArithmeticError("stored FP32 head failed actual semantic edit checks")
    output.mkdir(parents=True, exist_ok=False)
    filename = "heads.rules.weight.npy"
    with (output / filename).open("xb") as stream:
        np.save(stream, new, allow_pickle=False)
        stream.flush()
    receipt = dict(
        schema="hepta.hcsn.direct-discount-patch.v1", base_identity=identity,
        parent_directory=str(parent), parent_manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        parent_head_path=str(parent / head_entry["path"]), parent_head_sha256=head_entry["sha256"],
        semantic_basis_sha256=basis_entry["sha256"], head_path=filename,
        new_head_sha256=_sha(output / filename), head_shape=list(new.shape), dtype="float32",
        source_gamma=0.95, gamma=gamma, delta_gamma=gamma - 0.95, target_rule_names=list(target_names),
        protected_semantic_axes=[name for name in INPUT_NAMES if name != "next_value"],
        changed_head_elements=int(np.count_nonzero(new != head)),
        semantic_old_anchor_max_error=old_error, semantic_new_target_max_error=new_error,
        semantic_fp32_acceptance_atol=2e-6, solver_diagnostics=candidate.diagnostics,
        full_rank_conflict_rejected=True, full_rank_conflict_diagnostics=conflict.diagnostics,
        source_hashes={"edit_rules.py": _sha(__file__), "anchored_edit.py": _sha(_SOLVER),
                       "rules.py": _sha(_HERE / "rules.py")},
        cpu_only=True, optimizer_steps=0, gpu_weight_updates=0, body_mutations=0,
        rollback_parent_path=str(parent / head_entry["path"]), production_adoption=False,
        effect_authority="none", policy_quality_claim=False,
        validation_scope="finite semantic constraints and stored FP32 head; model forward evaluated separately",
    )
    receipt["identity"] = hashlib.sha256(_canonical(receipt)).hexdigest()
    with (output / "manifest.json").open("xb") as stream:
        stream.write(_canonical(receipt) + b"\n")
    return receipt
