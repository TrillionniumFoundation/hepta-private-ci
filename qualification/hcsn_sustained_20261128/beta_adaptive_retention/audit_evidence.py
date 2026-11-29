"""Recompute publication identities and decisions without loading a neural model."""

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def gains(metrics, parent):
    return {
        "current_gain": parent["current"]["nll"] - metrics["current"]["nll"],
        "past_gain": parent["past"]["nll"] - metrics["past"]["nll"]
        if "past" in metrics
        else None,
        "protected_nll_increase": metrics["protected"]["nll"]
        - parent["protected"]["nll"],
        "protected_top1_loss": parent["protected"]["top1"]
        - metrics["protected"]["top1"],
    }


def retention(value):
    return (
        value["protected_nll_increase"] <= 0.1
        and value["protected_top1_loss"] <= 0.02
        and (value["past_gain"] is None or value["past_gain"] >= 0.05)
    )


def gate(metrics, parent):
    value = gains(metrics, parent)
    return retention(value) and value["current_gain"] >= 0.1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root
    protocol = read(root / "PROTOCOL.json")
    selection = read(root / "evidence/SELECTION.json")
    evaluation = read(root / "evidence/EVALUATION.json")
    timing = read(root / "evidence/TIMING.json")
    index = read(root / "packages/PACKAGES.json")
    remote = read(root / "evidence/REMOTE_MANIFEST.json")
    assert (
        digest((root / "retention_followup.py").read_bytes())
        == protocol["runner_sha256"]
    )
    protocol_hash = digest((root / "PROTOCOL.json").read_bytes())
    selection_hash = digest((root / "evidence/SELECTION.json").read_bytes())
    assert selection["protocol_sha256"] == protocol_hash
    assert selection["runner_sha256"] == protocol["runner_sha256"]
    for value in (evaluation, timing):
        assert value["protocol_sha256"] == protocol_hash
        assert value["selection_sha256"] == selection_hash
    assert selection["new_held_arrays_opened"] is False
    assert (
        evaluation["blind_test"] is False
        and evaluation["rule_changed_after_held"] is False
    )
    for source, destination in (
        ("prepared/SELECTION.json", "evidence/SELECTION.json"),
        ("evaluation/RESULTS.json", "evidence/EVALUATION.json"),
        ("timing/RESULTS.json", "evidence/TIMING.json"),
        ("ACTOR_ALIGNMENT.json", "evidence/ACTOR_ALIGNMENT.json"),
    ):
        data = (root / destination).read_bytes()
        assert {"bytes": len(data), "sha256": digest(data)} == remote["files"][source]
    package_members = {}
    tensors = 0
    for name, expected in index["packages"].items():
        path = root / "packages" / name
        data = path.read_bytes()
        assert len(data) == expected["bytes"] < 512000
        assert digest(data) == expected["sha256"]
        with zipfile.ZipFile(path) as archive:
            blob = archive.read("PACKAGE_MANIFEST.json")
            assert digest(blob) == expected["manifest_sha256"]
            manifest = json.loads(blob)
            assert set(archive.namelist()) == set(manifest["members"]) | {
                "PACKAGE_MANIFEST.json"
            }
            for member, expected_member in manifest["members"].items():
                raw = archive.read(member)
                assert {"bytes": len(raw), "sha256": digest(raw)} == expected_member
                if name.startswith("heads-"):
                    assert raw.startswith(b"\x93NUMPY")
                    tensors += 1
                else:
                    if member in package_members:
                        assert package_members[member] == raw
                    package_members[member] = raw
            if name.startswith("heads-"):
                assert manifest["prepared_and_fresh_containers_identical"] is True
                for kind in ("prepared_container", "fresh_container"):
                    item = manifest[kind]
                    assert remote["files"][item["path"]] == {
                        key: item[key] for key in ("bytes", "sha256")
                    }
                assert (
                    manifest["prepared_container"]["sha256"]
                    == manifest["fresh_container"]["sha256"]
                )
    assert tensors == 72
    for category in ("source_sha256", "seal_sha256"):
        for name, expected in protocol[category].items():
            assert digest(package_members[name]) == expected
    for name, raw in package_members.items():
        if name in remote["files"]:
            assert remote["files"][name] == {"bytes": len(raw), "sha256": digest(raw)}
    assert digest(package_members["MANIFEST.json"]) == digest(
        (root / "evidence/REMOTE_MANIFEST.json").read_bytes()
    )
    alignment = read(root / "evidence/ACTOR_ALIGNMENT.json")
    assert alignment["same_ids_and_labels_all_three"] is True
    assert len({row["ids_sha256"] for row in alignment["rows"]}) == 1
    assert len({row["labels_sha256"] for row in alignment["rows"]}) == 1
    assert all(row["rows"] == 1311 and row["actors"] == 16 for row in alignment["rows"])
    candidate_count = 0
    dev_counts, joint_counts, failure_rows = {}, {}, []
    for arm in protocol["arms"]:
        dev_counts[arm] = 0
        joint_counts[arm] = 0
        for seed in protocol["seeds"]:
            reference = selection["rows"][f"{arm}/{seed}"]
            for trace in reference["traces"]:
                stage = trace["stage"]
                dev = gate(trace["metrics"], trace["parent"])
                assert dev == trace["dev_gate"]
                dev_counts[arm] += dev
                if arm == "adaptive_beta":
                    candidates = trace["candidate_metrics"]
                    assert [row["gain"] for row in candidates] == protocol["gains"]
                    candidate_count += len(candidates)
                    for row in candidates:
                        value = gains(row["metrics"], trace["parent"])
                        assert value == row["improvements"]
                        assert retention(value) == row["retention_feasible"]
                        assert (
                            gate(row["metrics"], trace["parent"])
                            == row["original_gate"]
                        )
                    eligible = [row for row in candidates if row["retention_feasible"]]
                    if eligible:
                        winner = max(
                            eligible,
                            key=lambda row: (
                                row["improvements"]["current_gain"],
                                row["improvements"]["past_gain"] or 0.0,
                                -row["gain"],
                            ),
                        )
                        assert (
                            winner["gain"] == trace["gain"]
                            and winner["metrics"] == trace["metrics"]
                        )
                    else:
                        assert (
                            trace["gain"] == 0
                            and trace["status"] == "NO_RETENTION_FEASIBLE_CANDIDATE"
                        )
                held = evaluation["rows"][f"{arm}/{seed}/{stage}"]
                assert held["dev_pass"] == dev and held["gain"] == trace["gain"]
                assert held["held_pass"] == gate(held["metrics"], held["parent"])
                assert held["both_pass"] == (dev and held["held_pass"])
                joint_counts[arm] += held["both_pass"]
                if not held["both_pass"]:
                    failure_rows.append(
                        {
                            "arm": arm,
                            "seed": seed,
                            "stage": stage,
                            "dev_pass": dev,
                            "held_gains": gains(held["metrics"], held["parent"]),
                        }
                    )
        assert joint_counts[arm] == evaluation["summary"][arm]["both_pass_total"]
    assert candidate_count == 162
    assert dev_counts == {
        "adaptive_beta": 18,
        "fixed_beta": 17,
        "rls32": 11,
        "task_bp32": 18,
    }
    assert joint_counts == {
        "adaptive_beta": 11,
        "fixed_beta": 14,
        "rls32": 9,
        "task_bp32": 18,
    }
    assert len(timing["rows"]) == 12
    assert len({row["result"]["pid"] for row in timing["rows"]}) == 12
    for row in timing["rows"]:
        arm, seed, result = row["arm"], row["seed"], row["result"]
        assert row["returncode"] == 0 and row["timed_out"] is False
        assert result["bp_actually_retrained_iterations"] == (
            768 if arm == "task_bp32" else 0
        )
        for field in ("feature_max_abs_vs_original", "deployed_head_max_abs_vs_frozen"):
            assert result[field] == 0
        raw = json.loads(package_members[f"timing/{arm}-{seed}/CHILD_RESULT.json"])
        assert result == raw
        for quality in result["quality"]:
            expected = evaluation["rows"][f"{arm}/{seed}/{quality['stage']}"]
            for field in ("both_pass", "dev_pass", "held_pass"):
                assert quality[field] == expected[field]
    timing_summary = {}
    for arm in protocol["arms"]:
        rows = [row for row in timing["rows"] if row["arm"] == arm]
        values = {
            "both_gate_count": sum(
                q["both_pass"] for row in rows for q in row["result"]["quality"]
            ),
            "launch_to_exit_median_s": statistics.median(
                row["launch_to_exit_s"] for row in rows
            ),
            "fit_median_s": statistics.median(row["result"]["fit_s"] for row in rows),
            "development_selection_median_s": statistics.median(
                row["result"]["development_and_selection_s"] for row in rows
            ),
        }
        assert values == timing["summary"][arm]
        timing_summary[arm] = values
    result = {
        "schema": "hepta.beta-retention-read-only-evidence-audit.v1",
        "status": "PASS",
        "scope": "Byte integrity and recomputation of recorded decisions; no new neural execution or held tuning.",
        "protocol_sha256": protocol_hash,
        "selection_sha256": selection_hash,
        "packages": len(index["packages"]),
        "complete_stage_tensors": tensors,
        "candidate_metrics_verified": candidate_count,
        "fresh_processes": 12,
        "dev_passes": dev_counts,
        "joint_passes": joint_counts,
        "timing": timing_summary,
        "failures_preserved": failure_rows,
        "scientific_goal_closed": False,
    }
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        with args.output.open("x") as stream:
            stream.write(text)
    print(text)


if __name__ == "__main__":
    main()
