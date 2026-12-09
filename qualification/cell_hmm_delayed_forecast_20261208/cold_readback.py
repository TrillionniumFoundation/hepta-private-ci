"""One second-process restore of six final checkpoints; no prediction or update."""
import hashlib
import json
from pathlib import Path
import sys
import traceback

SOURCE = Path(__file__).resolve().parent
manifest = json.loads((SOURCE / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
for name, meta in manifest["files"].items():
    raw = (SOURCE / name).read_bytes()
    assert meta == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
sys.path.insert(0, str(SOURCE / "vendor"))
from audit import SourceAudit
from learners import CANDIDATE_SHA, ORIGINAL_SHA, Model, Original
from optimizer_transition import transition_identity
from records import COST, canonical, full_state, sha, write_json

results = Path(sys.argv[1]).resolve()
roster = json.loads((results / "final-checkpoints.json").read_text())
audit = SourceAudit(results / "cold-audit")
record = {"schema": "hepta.hmm-delayed-forecast.cold.v1", "passed": False, "rows": []}
audit.start()
try:
    for item in roster:
        original = item["arm"] == "bptt_replay"
        cls, source_sha = (Original, ORIGINAL_SHA) if original else (Model, CANDIDATE_SHA)
        path = results / item["path"]
        assert sha(path.read_bytes()) == item["checkpoint_sha256"]
        with audit.scope(str(item["repeat"]) + ":" + item["arm"] + ":cold", "cold"):
            model = cls.load(path)
            state = full_state(model, source_sha)
            assert state == item["state"] and sha(canonical(state)) == item["state_sha256"]
            if not original:
                assert transition_identity(model)[0] == item["transition_digest"]
        record["rows"].append({"arm": item["arm"], "repeat": item["repeat"], "steps": model.steps,
                               "checkpoint_sha256": item["checkpoint_sha256"], "state_sha256": item["state_sha256"]})
    assert len(record["rows"]) == 6 and all(row["steps"] == 32 for row in record["rows"])
    record["passed"] = True
except BaseException:
    record["error"] = traceback.format_exc()
finally:
    audit.stop()
record.update(audit=audit.finish(), record_cost=dict(COST),
              scope="Actual same-source Model.load in one new Python process; no forward, gradient, fit, production owner or adoption")
write_json(results / "cold-report.json", record)
print(json.dumps(record, indent=2))
raise SystemExit(0 if record["passed"] else 1)
