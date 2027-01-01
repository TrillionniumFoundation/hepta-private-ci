"""Read-only audit of the already consumed final attempt; never runs a model."""

import argparse
import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path
from pathlib import PurePosixPath


ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "calibrated-final-e6dac557-20261201-fadf.tar.gz"
SOURCE_COMMIT = "30d4f13e517ffad9e72efd46b8f63c6517e74250"
FINAL = PurePosixPath("final")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_json(files, path):
    return json.loads(files[str(path)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument(
        "--source-checkout", type=Path,
        help="Optionally also verify a clean checkout of the exact qualified source.",
    )
    parser.add_argument("--output", type=Path, help="Create a new JSON report; default is stdout only.")
    args = parser.parse_args()
    if not __debug__:
        parser.error("audit checks require assertions; run without -O or PYTHONOPTIMIZE")

    archive_bytes = args.archive.read_bytes()
    assert len(archive_bytes) == 1166904
    assert digest(archive_bytes) == (
        "87ca4efaa71e1285c924369deea242a02640d13158a6e7f162374f5859e5ac8d"
    )
    git_blob = hashlib.sha1(
        f"blob {len(archive_bytes)}\0".encode() + archive_bytes
    ).hexdigest()
    assert git_blob == "c283782d4e38ec41e52a96cdbc0892845134e1c6"
    saved = {}
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
        members = archive.getmembers()
        assert len(members) == 52
        assert len({member.name for member in members}) == len(members)
        for member in members:
            assert member.isfile(), member.name
            path = PurePosixPath(member.name)
            assert not path.is_absolute() and ".." not in path.parts
            assert path.parts[0] == "final-attempt-v1"
            relative = str(PurePosixPath(*path.parts[1:]))
            assert member.name == "final-attempt-v1/" + relative
            assert relative not in saved
            data = archive.extractfile(member).read()
            assert len(data) == member.size
            saved[relative] = data

    complete = read_json(saved, "ARTIFACT_MANIFEST.json")["files"]
    actual = set(saved)
    assert actual == set(complete) | {"ARTIFACT_MANIFEST.json"}
    for name, expected in complete.items():
        data = saved[name]
        assert len(data) == expected["bytes"], name
        assert digest(data) == expected["sha256"], name

    result = read_json(saved, FINAL / "RESULT.json")
    protocol = read_json(saved, FINAL / "PROTOCOL.json")
    rows = read_json(saved, FINAL / "final-input.json")["rows"]
    count = len(rows)
    assert count == 3823
    assert [row["index"] for row in rows] == list(range(count))
    native = {
        name: read_json(saved, FINAL / "evaluations" / f"final-{name}" / "RESULT.json")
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
    command = read_json(saved, "FINAL_COMMAND_RESULT.json")
    assert command["source_clean"] is True
    assert command["repeat_allowed"] is False
    expected_source_index = command["argv"].index("--expected-source") + 1
    assert command["argv"][expected_source_index] == SOURCE_COMMIT
    head, source_clean = None, None
    if args.source_checkout is not None:
        git = ["git", "--no-replace-objects", "-c", "core.fsmonitor=false", "-C", str(args.source_checkout)]
        head = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
        status = subprocess.check_output(git + ["status", "--porcelain", "--untracked-files=all"], text=True)
        assert head == SOURCE_COMMIT, "source checkout is not the qualified commit"
        assert status == "", "source checkout is dirty"
        source_clean = True
    report = {
        "schema": "hepta.calibrated-final.saved-predictions-review.v2",
        "read_only": True,
        "native_executions": 0,
        "fits": 0,
        "selection_changes": 0,
        "qualified_source_commit": SOURCE_COMMIT,
        "recorded_original_source_clean": True,
        "local_source_checkout_verified": args.source_checkout is not None,
        "source_head": head,
        "source_worktree_clean": source_clean,
        "archive_extracted_to_disk": False,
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
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as destination:
            destination.write(rendered)
    print(rendered, end="")


if __name__ == "__main__":
    main()
