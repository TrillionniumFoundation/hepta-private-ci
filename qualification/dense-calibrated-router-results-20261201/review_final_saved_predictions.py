"""Read-only audit of the already consumed final attempt; never runs a model."""

import hashlib
import json
import subprocess
import tarfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ATTEMPT = ROOT / "final-attempt-v1"
FINAL = ATTEMPT / "final"
ARCHIVE = ROOT / "calibrated-final-e6dac557-20261201-fadf.tar.gz"
OUTPUT = ROOT / "final-publication-review"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def main():
    complete = read_json(ATTEMPT / "ARTIFACT_MANIFEST.json")["files"]
    actual = {
        str(path.relative_to(ATTEMPT))
        for path in ATTEMPT.rglob("*")
        if path.is_file()
    }
    assert actual == set(complete) | {"ARTIFACT_MANIFEST.json"}
    for name, expected in complete.items():
        data = (ATTEMPT / name).read_bytes()
        assert len(data) == expected["bytes"], name
        assert digest(data) == expected["sha256"], name

    archive_bytes = ARCHIVE.read_bytes()
    assert len(archive_bytes) == 1166904
    assert digest(archive_bytes) == (
        "87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d"
    )
    git_blob = hashlib.sha1(
        f"blob {len(archive_bytes)}\0".encode() + archive_bytes
    ).hexdigest()
    assert git_blob == "c283782d4e38ec41e52a96cdbc0892845134e1c6"
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        members = archive.getmembers()
        assert len(members) == len(actual)
        assert len({member.name for member in members}) == len(members)
        seen = set()
        for member in members:
            assert member.isfile(), member.name
            path = Path(member.name)
            assert not path.is_absolute() and ".." not in path.parts
            assert path.parts[0] == ATTEMPT.name
            relative = str(Path(*path.parts[1:]))
            assert relative in actual
            assert archive.extractfile(member).read() == (ATTEMPT / relative).read_bytes()
            seen.add(relative)
        assert seen == actual

    result = read_json(FINAL / "RESULT.json")
    protocol = read_json(FINAL / "PROTOCOL.json")
    rows = read_json(FINAL / "final-input.json")["rows"]
    count = len(rows)
    assert count == 3823
    assert [row["index"] for row in rows] == list(range(count))
    native = {
        name: read_json(FINAL / "evaluations" / f"final-{name}" / "RESULT.json")
        for name in ("intact", "cut_child", "cut_parent", "mismatch", "label-control")
    }
    primary = native["intact"]["predictions"]
    threshold = result["threshold_q24"]
    assert threshold == -541442
    scores = {}
    for name, document in native.items():
        predictions = document["predictions"]
        assert len(predictions) == count
        for index, prediction in enumerate(predictions):
            reference = primary[index]
            assert prediction["index"] == index
            expected_label = rows[index]["label"]
            if name == "label-control":
                expected_label = (expected_label + 3) % 10
            assert prediction["actual"] == expected_label
            assert prediction["parent"] == reference["parent"]
            assert prediction["child"] == reference["child"]
            margin_index = (index + count // 2) % count if name == "mismatch" else index
            expected_margin = int(primary[margin_index]["route_margin_q24"])
            assert int(prediction["route_margin_q24"]) == expected_margin
            if name == "cut_child":
                selected = False
            elif name == "cut_parent":
                selected = True
            else:
                selected = expected_margin > threshold
            assert prediction["child_selected"] == selected
            assert prediction["predicted"] == prediction["child" if selected else "parent"]

        old = [row for row in predictions if row["actual"] < 5]
        new = [row for row in predictions if row["actual"] >= 5]
        score = {
            "old_rows": len(old),
            "new_rows": len(new),
            "old_correct": sum(row["predicted"] == row["actual"] for row in old),
            "new_correct": sum(row["predicted"] == row["actual"] for row in new),
            "old_regressions": sum(
                row["parent"] == row["actual"] and row["predicted"] != row["actual"]
                for row in old
            ),
        }
        score["eligible"] = (
            score["old_regressions"] == 0 and 5 * score["new_correct"] >= 4 * len(new)
        )
        expected = (
            result["native_label_control"]["score"]
            if name == "label-control"
            else result["native_modes"][name]["score"]
        )
        assert score == expected, (name, score, expected)
        scores[name] = score

    assert scores["intact"] == result["primary"]
    assert result["primary_gate_passed"] is False
    assert result["final_pool_consumed"] is True
    assert result["native_controls_passed"] is True
    assert protocol["final"]["primary_gate"]["old_regressions_max"] == 0
    old = [row for row in primary if row["actual"] < 5]
    gains = sum(row["parent"] != row["actual"] and row["predicted"] == row["actual"] for row in old)
    source = ROOT / "final-source"
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=source, text=True)
    assert head == "30d4f13e517ffad9e72efd46b8f63c6517e74250"
    assert status == ""
    report = {
        "schema": "hepta.calibrated-final.saved-predictions-review.v1",
        "read_only": True,
        "native_executions": 0,
        "fits": 0,
        "selection_changes": 0,
        "source_head": head,
        "source_worktree_clean": True,
        "attempt_files_verified": len(actual),
        "manifest_entries_verified": len(complete),
        "archive_files_verified": len(members),
        "archive_bytes": len(archive_bytes),
        "archive_sha256": digest(archive_bytes),
        "archive_git_blob": git_blob,
        "all_prediction_rows_checked": count * len(native),
        "diagnostic_and_label_invariance_rechecked": True,
        "independent_recount": scores,
        "old_gains": gains,
        "old_net_correct_change": gains - scores["intact"]["old_regressions"],
        "primary_gate_passed": False,
        "final_pool_consumed": True,
        "no_future_untouched_holdout_claim": True,
        "authority": "DENY_ALL",
    }
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / "INDEPENDENT_SAVED_PREDICTIONS_REVIEW.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
