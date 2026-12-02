"""Exercise actual archive/acceptance paths with file fixtures only; no model/world import."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import time
import zipfile
U = Path(__file__).resolve().parent
OUT = U / "source_capture_controls_v1"
OUT.mkdir()
started, cpu = time.monotonic(), time.process_time()
source = (U / "driver.py").read_bytes()
outcomes = []
for case, changed, failed, expected in [
    ("clean", False, False, True),
    ("source_drift", True, False, False),
    ("science_failure", False, True, False),
]:
    with tempfile.TemporaryDirectory(prefix="hepta-source-capture-test-") as temp:
        root = Path(temp)
        spec = importlib.util.spec_from_loader("archive_control_" + case, loader=None)
        mod = importlib.util.module_from_spec(spec)
        mod.__file__ = str(U / "driver.py")
        exec(compile(source, mod.__file__, "exec"), mod.__dict__)
        mod.HERE, mod.OUT = root / "source", root / "output"
        mod.HERE.mkdir(); mod.OUT.mkdir()
        (mod.OUT / "FROZEN_SOURCE").mkdir()
        frozen = b"initial authenticated source\n"
        (mod.HERE / "driver.py").write_bytes(frozen)
        (mod.OUT / "FROZEN_SOURCE" / "driver.py").write_bytes(frozen)
        mod.FROZEN_SOURCE_BYTES = {"driver.py": frozen}
        mod.FROZEN_FILE_PINS = {"driver.py": mod.file_pin(mod.HERE / "driver.py")}
        prefix = b"completed work prefix survives\n"
        (mod.OUT / "SCIENCE.stdout").write_bytes(prefix)
        if changed:
            (mod.HERE / "driver.py").write_bytes(b"later changed source\n")
        outcome = {"status": "qualification_incomplete" if failed else "qualification_complete"}
        error = {"type": "SyntheticScienceFailure"} if failed else None
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            accepted = mod.package(outcome, error)
        assert type(accepted) is bool and accepted is expected, (case, accepted)
        stability = json.loads((mod.OUT / "SOURCE_STABILITY.json").read_bytes())
        assert stability["all_source_files_unchanged"] is (not changed)
        receipt = json.loads((mod.OUT / "H_RECEIPT.json").read_bytes())
        assert (receipt["outcome"]["status"] == "qualification_complete") is expected
        with zipfile.ZipFile(mod.OUT / "QUALIFICATION_EVIDENCE.zip") as z:
            assert z.read("FROZEN_SOURCE/driver.py") == frozen
            assert z.read("SCIENCE.stdout") == prefix
            assert json.loads(z.read("H_RECEIPT.json")) == receipt
        assert (mod.HERE / "driver.py").read_bytes() == (b"later changed source\n" if changed else frozen)
        outcomes.append({"case": case, "accepted": accepted, "initial_source_bytes_archived": True,
                         "prefix_archived": True, "source_file_not_overwritten": True,
                         "receipt_status": receipt["outcome"]["status"]})
result = {"status": "passed", "driver_sha256": hashlib.sha256(source).hexdigest(),
          "cases": outcomes, "new_model_imports": 0, "new_model_forwards": 0, "new_worlds": 0,
          "new_optimizer_steps": 0, "new_final_worlds": 0,
          "CPU_seconds": time.process_time()-cpu, "wall_seconds": time.monotonic()-started}
raw = (json.dumps(result, indent=2, sort_keys=True)+"\n").encode()
with (OUT / "RESULT.json").open("xb") as f:
    f.write(raw); f.flush(); os.fsync(f.fileno())
assert (OUT / "RESULT.json").read_bytes() == raw
print(json.dumps({"status": "passed", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                  "driver_sha256": result["driver_sha256"], "cases": 3}, sort_keys=True))
