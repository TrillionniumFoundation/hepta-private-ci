"""Frozen, bounded artifacts for the isolated Linux composite research store."""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys
from functools import lru_cache

ROOT = Path(__file__).resolve().parent
FROZEN = ROOT / "frozen_v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("invalid SHA256 identity")
    return value


def identifier(value):
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", value) is None:
        raise ValueError("invalid bounded operation or store identifier")
    return value


def regular_bytes(path, maximum=32 * 1024 * 1024):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= maximum:
            raise ValueError("bounded nonempty regular file required")
        raw = stream.read(maximum + 1)
    if len(raw) != info.st_size:
        raise ValueError("file size changed while reading")
    return raw


def document(raw):
    value = json.loads(raw)
    if canonical(value) != raw:
        raise ValueError("canonical JSON required")
    return value


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(canonical(value))


def require_sources(protocol):
    for path, expected in protocol["sources"].items():
        if digest(regular_bytes(ROOT / path)) != expected:
            raise ValueError("frozen source changed: " + path)
    for path, expected in protocol["frozen_inputs"].items():
        if digest(regular_bytes(ROOT / path)) != expected:
            raise ValueError("frozen input changed: " + path)


def load_protocol():
    raw = regular_bytes(FROZEN / "STORE_PROTOCOL.json")
    value = document(raw)
    if value["schema"] != "hepta.composite-research-store.protocol.v1":
        raise ValueError("unsupported store protocol")
    require_sources(value)
    return value, digest(raw)


@lru_cache(maxsize=1)
def modules():
    result = []
    for stem in ("model", "phase_context_gate", "safe_binary_blend", "context_owner", "rounding_environment"):
        name = "_pft_research_store_" + stem
        spec = importlib.util.spec_from_file_location(name, ROOT / "source" / (stem + ".py"))
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        result.append(module)
    return tuple(result)


def build_bundles(source_pins):
    """Construction loads F32 bytes but performs no initial/observe/forecast."""
    model, gate_module, _, _, _ = modules()
    raws = tuple(regular_bytes(FROZEN / (name + ".json")) for name in ("parent", "candidate"))
    cells = tuple(model.Model.loads(raw) for raw in raws)
    gate = gate_module.PhaseContextGate(model, cells, prior=(.5, .5))
    common = dict(schema="hepta.composite-research.bundle.v1", production_model=False,
                  source_pins=source_pins, checkpoint_import_allowed=False)
    items = [dict(artifact_sha256=digest(raw), model_id=cell.identity,
                  artifact_base64=base64.b64encode(raw).decode("ascii")) for raw, cell in zip(raws, cells)]
    parent = dict(common, kind="parent_only", ordered_cells=items[:1], stored_f32_count=25,
                  predictor_id=cells[0].identity, single_f32_model=True)
    safe = dict(common, kind="safe_composite", ordered_cells=items, stored_f32_count=50,
                predictor_id=digest(regular_bytes(FROZEN / "SAFE_COMPOSITE_ARTIFACT.json")),
                single_f32_model=False, gate_artifact=json.loads(gate.composite_artifact()),
                safe_artifact=document(regular_bytes(FROZEN / "SAFE_COMPOSITE_ARTIFACT.json")))
    return {kind: canonical(value) for kind, value in (("parent_only", parent), ("safe_composite", safe))}


def validate_bundle(raw, protocol):
    item = document(raw)
    kind = item.get("kind")
    if kind not in ("parent_only", "safe_composite") or digest(raw) != protocol["bundles"][kind]:
        raise ValueError("unknown or modified immutable bundle")
    if item["source_pins"] != protocol["bundle_source_pins"]:
        raise ValueError("bundle source identity mismatch")
    model, gate_module, _, _, _ = modules()
    cells = []
    for index, entry in enumerate(item["ordered_cells"]):
        cell_raw = base64.b64decode(entry["artifact_base64"], validate=True)
        expected_name = "parent" if index == 0 else "candidate"
        if cell_raw != regular_bytes(FROZEN / (expected_name + ".json")):
            raise ValueError("ordered original F32 artifact mismatch")
        cell = model.Model.loads(cell_raw)
        if cell.dumps() != cell_raw or digest(cell_raw) != entry["artifact_sha256"] or cell.identity != entry["model_id"]:
            raise ValueError("noncanonical or inconsistent F32 model")
        cells.append(cell)
    gate = None
    if kind == "safe_composite":
        gate = gate_module.PhaseContextGate(model, cells, prior=(.5, .5))
        if canonical(item["gate_artifact"]) != gate.composite_artifact():
            raise ValueError("gate artifact mismatch")
        if canonical(item["safe_artifact"]) != regular_bytes(FROZEN / "SAFE_COMPOSITE_ARTIFACT.json"):
            raise ValueError("frozen safe composite identity mismatch")
    return item, tuple(cells), gate
