#!/usr/bin/env python3
"""Post-gate only: use the checked-in formatter's explicit-path API without Git writes."""
import hashlib, importlib.util, json, os, pathlib, sys
ROOT = pathlib.Path("/home/qian-qi/hepta-main-port-qualification-d01ae8c518bc-v1")
SOURCE = ROOT / "source"
FORMATTER = SOURCE / "scripts/format.py"
assert hashlib.sha256(FORMATTER.read_bytes()).hexdigest() == "40078eb696c3a4ca278c308de5d5ea80644db50b367da5d0d6dec3fe31a6dab5"
gate = json.loads((ROOT / "gate-attempt1/RESULT.json").read_text())
assert gate["completed"] and gate["gate_qualified"]
os.environ.update(json.loads((ROOT / "control/EXECUTION_PLAN.json").read_text())["environment"])
paths = json.loads((ROOT / "control/FORMAT_PATHS.json").read_text())
assert paths and all(p.endswith(".rs") and not p.startswith("/") and ".." not in pathlib.PurePosixPath(p).parts for p in paths)
spec = importlib.util.spec_from_file_location("hepta_fixed_scoped_formatter", FORMATTER)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
groups = module.scoped_formatter_groups(paths, check=False)
assert len(groups) == 1 and groups[0].name == "Rust"
results = [module.run_formatter_group(g) for g in groups]
print(repr(results))
raise SystemExit(0 if all(r.returncode == 0 for r in results) else 1)
