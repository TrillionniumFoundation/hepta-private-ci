"""Separate-process recovery of saved research candidates; zero scientific forward."""
import hashlib
import json
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parent
manifest = json.loads((SOURCE / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
for name, meta in manifest["files"].items():
    raw = (SOURCE / name).read_bytes()
    assert len(raw) == meta["bytes"] and hashlib.sha256(raw).hexdigest() == meta["sha256"]
sys.path.insert(0, str(SOURCE / "vendor"))
import diag_trace as trace
from optimizer_transition import Model, transition_identity
from support import SourceCalls

results = Path(sys.argv[1]).resolve()
paths = json.loads((results / "candidate-roster.json").read_text())
calls = SourceCalls(results)
rows = []
calls.start()
try:
    for relative in paths:
        directory = results / relative
        body = (directory / "candidate.json").read_bytes()
        record = json.loads(body)
        assert trace.canonical(record) == body
        raw = (directory / record["model_file"]).read_bytes()
        assert len(raw) == record["model_bytes"]
        assert hashlib.sha256(raw).hexdigest() == record["model_sha256"]
        model = Model.load(directory / record["model_file"])
        identity, complete = transition_identity(model)
        assert identity == record["output_digest"] and complete == record["output"]
        assert trace.digest(bytes.fromhex(record["proposal_hex"])) == record["proposal_sha256"]
        assert model.steps == record["parent"]["steps"] + record["optimizer_steps_consumed"]
        rows.append({"candidate": relative, "output_digest": identity, "steps": model.steps,
                     "file_sha256": record["model_sha256"]})
finally:
    calls.stop()
record = {"schema": "hepta.optimizer-transition.cold-readback.v1", "passed": len(rows) == 4,
          "candidates": rows, "source_calls": calls.counts, "source_exceptions": calls.exception_log,
          "scope": "One second Python process; actual Model.load and full state identity; no forward, gradient, fit, installation or EVAL"}
(results / "cold-report.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record, indent=2))

