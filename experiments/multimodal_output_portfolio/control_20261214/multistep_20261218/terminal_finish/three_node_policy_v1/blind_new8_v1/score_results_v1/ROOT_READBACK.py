"""Read complete saved scoring records without producer or metric reevaluation."""
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import zipfile

BASE = Path("/workspace/scratch/81f07e346b54/actor_recovery/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/three_node_policy_v1/blind_new8_v1")
def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
raw_manifest = (BASE/"score_results_v1/PUBLICATION_MANIFEST.json").read_bytes()
assert git_blob(raw_manifest) == "66694efe9d05eb0dd7d35132f493ff8c7d39a263"
manifest = json.loads(raw_manifest)
identities = []
for entry in manifest["files"]:
    raw = (BASE/entry["original_path"]).read_bytes()
    assert len(raw) == entry["original_bytes"]
    assert hashlib.sha256(raw).hexdigest() == entry["original_sha256"]
    assert git_blob(raw) == entry["original_git_blob_identity"]
    relative = entry["path"].removeprefix(manifest["base_path"]+"/")
    assert relative != entry["path"]
    delivered = (BASE/relative).read_bytes()
    assert len(delivered) == entry["bytes"]
    assert hashlib.sha256(delivered).hexdigest() == entry["sha256"]
    assert git_blob(delivered) == entry["git_blob"]
    assert (gzip.decompress(delivered) if relative.endswith(".gz") else delivered) == raw
    identities.append({"original":entry["original_path"],"delivered":relative,
                       "raw_sha256":entry["original_sha256"],"delivered_git_blob":entry["git_blob"]})
assert len(identities) == 16
case_raw = (BASE/"score_results_v1/AUDIT_CASES.jsonl").read_bytes()
cases = [json.loads(line) for line in case_raw.splitlines()]
counts = Counter(row["kind"] for row in cases)
assert dict(counts) == {"metric_pair":480,"quality":60,"policy_return":144,"empirical_ce":48,"source_binding":1}
assert len(cases) == 733 and all(row["passed"] is True for row in cases)
maximum = {}
for kind, field in (("metric_pair","scaled_error"),("quality","absolute_error"),
                    ("policy_return","max_error"),("empirical_ce","max_error")):
    values = [row[field] for row in cases if row["kind"] == kind]
    assert all(math.isfinite(value) and 0 <= value <= 2e-12 for value in values)
    maximum[kind] = max(values)
binding = next(row for row in cases if row["kind"] == "source_binding")
assert all(binding[k] is True for k in ("source_unchanged","inputs_unchanged",
                                       "sealed_decisions_unchanged","policy_unchanged"))
evaluation = json.loads((BASE/"score_results_v1/POLICY_EVALUATION.json").read_bytes())
grid = {(r["path_id"],r["budget"],r["eta0"]) for r in evaluation["rows"]}
assert grid == set(itertools.product([f"cohort_{i:03d}" for i in range(12)],[2,4,16],[0,.125,1,2]))
assert len(evaluation["rows"]) == 144 and len(evaluation["cells"]) == 48
for row in evaluation["rows"]:
    assert row["stop_node"] == 0 and row["counterfactual_batch_nfe"] == 2
    assert row["return"] == row["constant_returns"]["finish0"] == row["action_hindsight_return"] == row["all_measured_hindsight_return"]
    assert row["return"] == max(row["constant_returns"].values())
for cell in evaluation["cells"]:
    assert cell["policy_ce"] == cell["constant_ce"]["finish0"] == cell["action_hindsight_ce"] == cell["all_measured_hindsight_ce"]
    assert cell["policy_minus_constant_ce"]["finish0"] == 0
metrics = json.loads((BASE/"score_results_v1/BATCH_METRICS.json").read_bytes())
assert len(metrics) == len({(r["path_id"],r["method"]) for r in metrics}) == 60
assert all(0 <= r["batch_quality"] <= 1 for r in metrics)
with zipfile.ZipFile(BASE/"score_results_v1/METRICS.npz") as archive:
    assert archive.testzip() is None
result = json.loads((BASE/"score_results_v1/SCORE_RESULT.json").read_bytes())
end = json.loads((BASE/"score_execution_v1/END.json").read_bytes())
assert result["complete"] and result["checks"] == 733 and result["failures"] == []
assert result["model_calls"] == result["fit_calls"] == 0 and result["near_ties"] == 0
assert end["child_exit_code"] == 0 and end["complete"] and end["source_unchanged"]
report = {"schema":"hepta.root-complete-new8-score-readback.v1","complete":True,
          "read_utc":datetime.now(timezone.utc).isoformat(),"originals":identities,
          "all_complete_gzip_original_bytes_equal":True,"case_records":len(cases),
          "case_sha256":hashlib.sha256(case_raw).hexdigest(),"case_counts":dict(counts),
          "maximum_recorded_errors":maximum,"all_144_grid_decisions_finish0":True,
          "all_48_ce_cells_equal_constant_and_both_hindsight_values":True,
          "model_policy_metric_or_fit_reevaluations":0,"npz_crc_complete":True,
          "readback_source_git_blob":git_blob(Path(__file__).read_bytes())}
with Path(__file__).with_name("ROOT_READBACK.json").open("x") as stream:
    stream.write(json.dumps(report,indent=2,allow_nan=False)+"\n")
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps({k:v for k,v in report.items() if k!="originals"},indent=2))
