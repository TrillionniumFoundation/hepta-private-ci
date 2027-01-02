"""Read the original CI log and the unchanged reviews; do not run a scanner."""

from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
out = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "codespell_gate_review", root / "source/scripts/check_codespell_evidence.py"
)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
raw = (out / "job164921074146.log").read_bytes()
assert len(raw) == 255841
assert hashlib.sha256(raw).hexdigest() == "e0403d741c58e170caf1a1d0290aa9502d1cb73cc9b682a12ed3f43c349a10c7"


def reviewed(path, loader, digest):
    return loader((root / "source" / path).read_bytes(), digest)


current = reviewed(gate.CURRENT_REVIEW_PATH, gate.load_current_review, gate.CURRENT_REVIEW_DIGEST)
for path, loader, digest in (
    (gate.CURRENT_SUPPLEMENT_PATH, gate.load_current_supplement, gate.CURRENT_SUPPLEMENT_DIGEST),
    (gate.CURRENT_INTEGRATION_PATH, gate.load_integration_review, gate.CURRENT_INTEGRATION_DIGEST),
):
    current = gate.combine_current_reviews(current, reviewed(path, loader, digest))
current = gate.combine_main_sync_review(current, reviewed(
    gate.CURRENT_MAIN_SYNC_PATH, gate.load_main_sync_review, gate.CURRENT_MAIN_SYNC_DIGEST
))
for path, loader, digest in (
    (gate.CURRENT_MAIN_CONTINUATION_PATH, gate.load_main_continuation_review, gate.CURRENT_MAIN_CONTINUATION_DIGEST),
    (gate.CURRENT_SOURCE_CAPSULE_PATH, gate.load_source_capsule_review, gate.CURRENT_SOURCE_CAPSULE_DIGEST),
):
    current = gate.combine_current_reviews(current, reviewed(path, loader, digest))
_, expected, warnings = current
assert sum(expected.values()) == 875
_, historical, _ = reviewed(
    "scripts/codespell_evidence_ledger.json", gate.load_ledger, gate.LEDGER_DIGEST
)
_, _, frozen = reviewed(gate.ADDENDUM_PATH, gate.load_frozen_addendum, gate.ADDENDUM_DIGEST)
historical = historical + frozen
assert sum(historical.values()) == 224
rows = []
for number, line in enumerate(raw.decode().splitlines(), 1):
    text = re.sub(r"^\d{4}-\d\d-\d\dT[0-9:.]+Z ", "", line)
    text = text.removeprefix("##[error]")
    match = gate.DIAGNOSTIC.fullmatch(text)
    if match:
        fields = match.groupdict()
        rows.append({
            "log_line": number,
            "path": gate.canonical_path(fields["path"].removeprefix("./")),
            "line": int(fields["line"]),
            "token": fields["token"],
            "suggestion": fields["suggestion"],
            "diagnostic_sha256": gate.diagnostic_digest(fields["token"], fields["suggestion"]),
        })
assert len(rows) == 1236


def key(row):
    return row["path"], row["line"], row["diagnostic_sha256"]


assert Counter(map(key, rows[:224])) == historical
current_rows = rows[224:]
actual = Counter(map(key, current_rows))
missing = expected - actual
unexpected = actual - expected
assert not missing
assert sum(unexpected.values()) == 137
selected = []
remaining = unexpected.copy()
for row in current_rows:
    item = key(row)
    if remaining[item]:
        selected.append(row)
        remaining[item] -= 1
assert len(selected) == 137
groups = Counter(row["path"] for row in selected)
summary = {
    "run_id": 53255111474,
    "job_id": 164921074146,
    "attempt": 1,
    "candidate_head": "8db6a41da371a273f0b1af4762735a9f11d29f81",
    "executed_merge": "4a3f7d4fc96a4322a57325336eab805f56f52f32",
    "merge_base": "3bbac8992ff765e9b13e9871f9a4895c5028babf",
    "raw_log_bytes": len(raw),
    "raw_log_sha256": hashlib.sha256(raw).hexdigest(),
    "unit_tests_passed": 65,
    "historical_diagnostics": 224,
    "historical_counter_exact": True,
    "current_diagnostics": len(current_rows),
    "existing_review_diagnostics": sum(expected.values()),
    "unexpected_diagnostics": sum(unexpected.values()),
    "missing_or_stale": sum(missing.values()),
    "current_encoding_warning_count_expected_by_unchanged_gate": sum(warnings.values()),
    "unexpected_paths": len(groups),
    "paths": [{"path": path, "count": count} for path, count in sorted(groups.items())],
    "projection": "Only remove GitHub timestamp and error annotation prefixes for parsing. Original log is unchanged; each record preserves its original log line.",
    "scanner_rerun": False,
    "review_modified": False,
}
for name, data in (("SUMMARY.json", summary), ("UNEXPECTED_137.json", selected)):
    (out / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(summary, ensure_ascii=False, indent=2))
