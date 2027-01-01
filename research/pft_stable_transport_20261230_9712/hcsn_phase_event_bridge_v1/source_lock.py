"""Fixed-source loader. No model is imported until load_modules is called."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

PINNED_VENDOR = [
  {
    "path": "vendor/tools/hcsn/phase_network_20261230/model.py",
    "bytes": 10385,
    "sha256": "942d2365f16b9e818a661e46145481821ae840d2f258c82532239353abfab711"
  },
  {
    "path": "vendor/tools/hcsn/phase_network_20261230/feature_chart.py",
    "bytes": 2578,
    "sha256": "045465e951a6630b30b488ac4b47b871445e2bb2caebf95d5daff814bc9c710e"
  },
  {
    "path": "vendor/tools/hcsn/parameter_gauge_20261230/gauge.py",
    "bytes": 4289,
    "sha256": "8a0a4eb883512be0ac2c8809c186a1bd2b9d69bf8828cc99de55f51dfa0f76bb"
  },
  {
    "path": "vendor/tools/hcsn/feature_gauge_20261230/gauge.py",
    "bytes": 4769,
    "sha256": "d17a6e4ae20c6322c7ca06a5df54145074c0aeb6ee1ed9368cfded6002463e8d"
  },
  {
    "path": "vendor/tools/hcsn/parameter_flow_20261230/model.py",
    "bytes": 9130,
    "sha256": "dad471364eb3a943b049916d43cc630b2933b9cc2f72ff62cb12c20244dd10f4"
  },
  {
    "path": "vendor/tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py",
    "bytes": 11926,
    "sha256": "1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6"
  },
  {
    "path": "vendor/single_event/event_pullback.py",
    "bytes": 11537,
    "sha256": "698c281540a3933184b19bf1a6af8614f9911bf7ac951837677a73ad07d275a9"
  },
  {
    "path": "vendor/single_event/phase_event_geometry.py",
    "bytes": 3050,
    "sha256": "36b69600e4b98fbebdccd897ab5a7fefe3f6bdeea9e8c2cde25cc997a4ae7667"
  }
]

OWN_SOURCES = ("source_lock.py", "phase_bridge.py", "run_fixed_probe.py")
DOCS = ("THEORY_SCOPE_V1_ZH.md", "PROTOCOL_V1.json")
FILE_CAP = 65536
TOTAL_CAP = 524288


def read_bytes(path, ledger):
    ledger["reads_attempted"] = ledger.get("reads_attempted", 0) + 1
    with path.open("rb") as stream:
        raw = stream.read(FILE_CAP + 1)
        ledger["reads_returned"] = ledger.get("reads_returned", 0) + 1
        ledger["bytes_returned"] = ledger.get("bytes_returned", 0) + len(raw)
    if len(raw) > FILE_CAP or ledger["bytes_returned"] > TOTAL_CAP:
        raise ValueError("source read cap")
    ledger["reads_closed_and_within_cap"] = ledger.get("reads_closed_and_within_cap", 0) + 1
    return raw


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def check_freeze(root, expected_sha, ledger):
    if len(expected_sha) != 64 or any(c not in "0123456789abcdef" for c in expected_sha):
        raise ValueError("explicit external freeze SHA required")
    raw = read_bytes(root / "SOURCE_FREEZE_V1.json", ledger)
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError("freeze identity mismatch")
    doc = json.loads(raw, object_pairs_hook=unique_pairs,
                     parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)))
    if set(doc) != {"schema", "files", "prepared_execution_count", "source_scope"}:
        raise ValueError("freeze schema")
    if doc["schema"] != "hepta.hcsn.phase-event-bridge.source-freeze.v1":
        raise ValueError("freeze version")
    if doc["prepared_execution_count"] != 0:
        raise ValueError("prepared source record required")
    paths = [x["path"] for x in doc["files"]]
    roster = set(OWN_SOURCES + DOCS) | {x["path"] for x in PINNED_VENDOR}
    if len(paths) != len(roster) or set(paths) != roster:
        raise ValueError("exact source roster")
    expected = {x["path"]: x for x in PINNED_VENDOR}
    for row in doc["files"]:
        if set(row) != {"path", "bytes", "sha256"}:
            raise ValueError("source identity fields")
        if row["path"] in expected and row != expected[row["path"]]:
            raise ValueError("original source pin changed")
    return doc


def verify_files(root, doc, ledger):
    actual = {}
    for row in doc["files"]:
        path = root / row["path"]
        if path.is_symlink() or not path.is_file():
            raise ValueError("source must be an ordinary local file")
        raw = read_bytes(path, ledger)
        ident = identity(raw)
        if ident != {"bytes": row["bytes"], "sha256": row["sha256"]}:
            raise ValueError("source mismatch: " + row["path"])
        actual[row["path"]] = ident
    return actual


def module_at(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_modules(root, ledger):
    ledger["runtime_import_attempted"] = 1
    import numpy
    import scipy
    ledger["runtime_versions"] = {"numpy": numpy.__version__, "scipy": scipy.__version__}
    single = root / "vendor" / "single_event"
    sys.path.insert(0, str(single))
    import event_pullback
    import phase_event_geometry
    for mod, filename in ((event_pullback, "event_pullback.py"),
                          (phase_event_geometry, "phase_event_geometry.py")):
        if Path(mod.__file__).resolve() != (single / filename).resolve():
            raise ValueError("event module path mismatch")
    feature = module_at("pft_phase_event_feature_chart",
                        root / "vendor/tools/hcsn/phase_network_20261230/feature_chart.py")
    ledger["runtime_import_returned"] = 1
    return feature, event_pullback, phase_event_geometry
