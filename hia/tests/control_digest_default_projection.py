"""Strict whole-file projection for the seven reviewed native digest wrappers."""
import json
from prompt_portfolio_selection_repo import checked_row, track

WRAPPER_FIXTURES = (
    "control_owner_set_digest",
    "control_grant_requests_digest",
    "control_prepared_plan_digest",
    "control_ndu_evaluation_digest",
    "control_snapshot_digest",
    "control_plan_receipt_digest",
    "control_candidate_digest",
)

def admit(repo, fixture, manifest_sha256, report):
    path = fixture / "manifest.json"
    assert track(report, path)["sha256"] == manifest_sha256
    manifest = json.loads(path.read_bytes())
    source = "codex-rs/hepta-control-plane/src/planner.rs"
    original = checked_row(repo, manifest["files"][source], report).read_bytes()
    current = repo / source
    track(report, current)
    projected = current.read_bytes()
    wrappers = []
    for name in WRAPPER_FIXTURES:
        path = repo / "hia/tests/fixtures" / name / "native-wrapper.rs.txt"
        row = track(report, path)
        wrapper = path.read_bytes()
        assert wrapper and projected.count(wrapper) == 1, name
        projected = projected.replace(wrapper, b"", 1)
        wrappers.append(row)
    assert projected == original, "complete default planner projection differs"
    for source in manifest["types_source_paths"]:
        raw = checked_row(repo, manifest["files"][source], report).read_bytes()
        track(report, repo / source)
        assert (repo / source).read_bytes() == raw, "complete current types differ from original"
    report["complete_current_default_planner_projection_equal"] = True
    report["complete_current_default_types_equal"] = True
    report["exact_native_wrapper_projection_inputs"] = wrappers
