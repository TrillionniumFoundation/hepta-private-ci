"""Read fixed original archives and Git objects; execute no archived program."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import zipfile

HEAD = "614b164786086fe217afb1135aa804972b078704"
TREE = "f700d5eebca865cb0b0047b06d16e831c0afc14d"
PINS = {
    "KERNEL": (15479555781, 1315807, "fd6b0dd40b268ac8b915e7ffdd3eee91c51f7d5b6427ec182901988f5e2ff496", 1060, 46628758299, 142577393585),
    "ROUTER": (15477721975, 1176738, "57684365cffb06d6ead514ab397e5fa33923efb789ece7d7748590ce1401aa60", 1032, 46628758351, 142577393508),
    "ENGINEERING": (15478986273, 24993, "39279cfe92775147dd790e55b5ed0104aca4b37b2959a745b0a0582f54d53c87", 14, 46628758279, 142577394083),
    "REFUSAL": (15478790679, 1023, "67a31f9578f95fc9e7fc4a6eab682b4cea43ac1c392d3993a2fdb74a76c175ea", 2, 46628758279, 142577393436),
}
DATA_SHA = "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def git(repo, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(repo), *args])


def git_object(repo, kind, oid):
    raw = git(repo, "cat-file", kind, oid)
    require(hashlib.sha1(f"{kind} {len(raw)}\0".encode() + raw).hexdigest() == oid,
            f"actual Git {kind}: {oid}")
    return raw


def unpack(raw, count):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) == count, "ZIP complete unique members")
        require(all(not p.startswith("/") and ".." not in Path(p).parts
                    and not p.endswith("/") for p in names), "regular relative ZIP paths")
        members = {p: archive.read(p) for p in names}
    manifest = json.loads(members["MANIFEST.json"])
    require(set(manifest) == set(members) - {"MANIFEST.json"}, "manifest exact coverage")
    for path, expected in manifest.items():
        require(identity(members[path]) == expected, f"manifest member: {path}")
    return members


def tests(raw, count):
    text = re.sub(r"\x1b\[[0-9;]*m", "", raw.decode("utf-8"))
    passed = re.findall(r"^\s*PASS\s+\[[^\]]+\]\s+\(\s*(\d+)/" + str(count)
                        + r"\)\s+(\S+)\s+(\S+)\s*$", text, re.M)
    require(len(passed) == count and {int(n) for n, _, _ in passed} == set(range(1, count + 1)),
            "complete PASS ordinal denominator")
    require(len({(b, t) for _, b, t in passed}) == count, "unique binary/test pairs")
    require(not re.search(r"^\s*(FAIL|SKIP|RETRY|ABORT|TIMEOUT|TRY)\b", text, re.M), "no hidden test status")
    require(re.findall(r"Summary\s+\[[^\]]+\]\s+(\d+) tests run: (\d+) passed, (\d+) skipped", text)
            == [(str(count), str(count), "0")], "original summary")
    return {"passed": count, "failed": 0, "skipped": 0, "retried": 0}


def recount(members):
    read = lambda p: json.loads(members["router-study/" + p])
    result, selection, protocol = map(read, ("RESULT.json", "SELECTION.json", "PROTOCOL.json"))
    require(result["selection"] == selection, "selection identity")
    require(protocol["source_rows"] == 1797 and protocol["source_sha256"] == DATA_SHA, "development source")
    require(protocol["gate"]["new_correct_min"] == 48 and protocol["gate"]["old_regressions_max"] == 0,
            "unchanged development gate")
    frozen = read("FROZEN_ROWS.json")
    expected_rows = frozen["development_new"] + frozen["development_old"]
    expected = {row["index"]: row["label"] for row in expected_rows}
    require(len(expected_rows) == len(expected) == 160, "development unique rows")
    require(sum(v < 5 for v in expected.values()) == 100 and sum(v >= 5 for v in expected.values()) == 60,
            "old/new denominator")
    require(len(result["attempts"]) == 56 and len({a["name"] for a in result["attempts"]}) == 56,
            "all candidates retained")
    require(len(result["fits"]) == 4 and all(x["exit_code"] == 0 for x in result["fits"]), "all fits")
    require(result["all_failed_candidates_retained"] is True and result["parent_and_child_refitted"] is True,
            "attempt scope")
    recounted, parent_predictions = [], None
    for attempt in result["attempts"]:
        require(set(attempt["modes"]) == {"intact", "cut_parent", "cut_child", "mismatch"}, "all modes")
        scores = {}
        for mode, record in attempt["modes"].items():
            raw = members["router-study/" + record["result_path"]]
            require(identity(raw)["sha256"] == record["result_sha256"], "prediction bytes binding")
            pred = json.loads(raw)
            require(pred["authority"] == "DENY_ALL" and pred["intervention"] == mode
                    and pred["variant"] == attempt["variant"]
                    and pred["threshold_q24"] == attempt["threshold_q24"]
                    and pred["router_sha256"] == attempt["router_artifact_sha256"], "prediction subject")
            require(pred["head_forwards"] == pred["encoder_forwards"] == 480, "dense actual execution scope")
            rows = pred["predictions"]
            require(len(rows) == 160 and {p["index"] for p in rows} == set(expected), "prediction full coverage")
            require(all(p["actual"] == expected[p["index"]] for p in rows), "original labels")
            parent = {p["index"]: p["parent"] for p in rows}
            if parent_predictions is None:
                parent_predictions = parent
            require(parent == parent_predictions, "same original parent across every candidate and mode")
            if mode in ("cut_parent", "cut_child"):
                branch = "child" if mode == "cut_parent" else "parent"
                require(all(p["predicted"] == p[branch] for p in rows), "causal cut output")
            old, new = [p for p in rows if p["actual"] < 5], [p for p in rows if p["actual"] >= 5]
            regressions = sum(p["parent"] == p["actual"] and p["predicted"] != p["actual"] for p in old)
            correct = sum(p["predicted"] == p["actual"] for p in new)
            score = {"old_rows": len(old), "new_rows": len(new),
                     "old_correct": sum(p["predicted"] == p["actual"] for p in old),
                     "new_correct": correct, "old_regressions": regressions,
                     "eligible": regressions == 0 and correct >= 48}
            require(score == record["score"], "independent saved-prediction recount")
            scores[mode] = score
        require(attempt["eligible"] == scores["intact"]["eligible"], "candidate gate")
        recounted.append({"candidate": attempt["name"], "scores": scores})
    require(all(not a["scores"]["intact"]["eligible"] for a in recounted), "zero eligible candidates")
    require(selection["eligible_names"] == [] and selection["selected"] is None
            and selection["final_loaded"] is False and selection["final_scored"] is False
            and selection["reselected_after_final"] is False, "no final or reselection")
    require(result["development_gate_passed"] is False and result["final"]["scored"] is False
            and result["adoption"] is False and result["reward"] is False, "negative science preserved")
    download = json.loads(members["inputs/DOWNLOAD.json"])
    require(identity(members["inputs/digits.csv.gz"]) == {"bytes": 57523, "sha256": DATA_SHA}
            and download["sha256"] == DATA_SHA and download["bytes"] == 57523, "original development bytes")
    return {"candidates": 56, "modes_per_candidate": 4, "saved_predictions_recounted": 35840,
            "eligible_candidates": 0, "old_rows": 100, "new_rows": 60, "source_rows": 1797,
            "final_loaded": False, "final_scored": False, "independent_future_scientific_claim": False,
            "all_scores": recounted}


def run(args):
    root = Path(__file__).resolve().parent
    originals = {p.name: p.read_bytes() for p in root.iterdir()
                 if p.name.endswith(("_ORIGINAL.zip", ".json.gz", ".log.gz", ".CONTAINER.json"))}
    containers, decoded = {}, {}
    for name, raw in originals.items():
        if name.endswith(".CONTAINER.json"):
            target = name.removesuffix(".CONTAINER.json")
            container = json.loads(raw)
            packed = originals[target + ".gz"]
            data = gzip.decompress(packed)
            require(identity(packed) == {"bytes": container["gzip_bytes"], "sha256": container["gzip_sha256"]}
                    and identity(data) == {"bytes": container["raw_bytes"], "sha256": container["raw_sha256"]},
                    f"lossless container: {target}")
            containers[target], decoded[target] = container, data
    api = []
    for i in range(3):
        response = json.loads(decoded[f"API_ARTIFACTS_{i}.json"])
        require(response["total_count"] == len(response["artifacts"]), "complete artifact API")
        api.extend(response["artifacts"])
    require(len(api) == 4 and len({a["id"] for a in api}) == 4, "all original artifacts")
    api = {a["id"]: a for a in api}
    commit = git_object(args.repo, "commit", HEAD)
    require(commit.splitlines()[0] == f"tree {TREE}".encode(), "actual source commit/tree")
    git_object(args.repo, "tree", TREE)
    leaves = {}
    for entry in git(args.repo, "ls-tree", "-r", "-z", HEAD).split(b"\0"):
        if entry:
            header, path = entry.split(b"\t", 1)
            leaves[path.decode()] = tuple(header.decode().split())
    receipts, source_cache = {}, {}
    for name, (artifact, size, digest, count, run_id, job_id) in PINS.items():
        raw = originals[name + "_ORIGINAL.zip"]
        require(identity(raw) == {"bytes": size, "sha256": digest}, f"fixed ZIP: {name}")
        item = api[artifact]
        require(item["size_in_bytes"] == size and item["digest"] == "sha256:" + digest
                and item["workflow_run"]["id"] == run_id and item["workflow_run"]["head_sha"] == HEAD,
                "artifact API source/bytes")
        members = unpack(raw, count)
        log = decoded[f"{job_id}.FULL_JOB.log"].decode("utf-8")
        require(f"EXPECTED_SOURCE: {HEAD}" in log, "original job guarded source")
        receipt = {"artifact_id": artifact, "run_id": run_id, "job_id": job_id,
                   **identity(raw), "members": count, "manifest_entries": count - 1}
        if name == "REFUSAL":
            refusal = json.loads(members["REFUSAL.json"])
            require(refusal["status"] == "blocked_consumed_final" and refusal["native_commands_executed"] == 0
                    and refusal["candidate_gate_passed"] is None and refusal["authority"] == "DENY_ALL",
                    "study lifecycle refusal")
            require(all(refusal[k] is False for k in ("dataset_downloaded", "benchmark_execution_inputs_loaded",
                    "scientific_study_executed", "final_decoded", "final_scored", "archived_evidence_bytes_hashed",
                    "adoption", "reward")), "refusal before data and native work")
            require("Process completed with exit code 3." in log, "actual refusal exit")
            receipt["refusal"] = refusal
        else:
            source = json.loads(members["SOURCE.json"])
            require(source["commit"] == HEAD and source["tree"] == TREE
                    and source["workflow_run"] == str(run_id) and source["workflow_attempt"] == "1",
                    "source identity")
            count_expected = 119 if name == "ENGINEERING" else 99
            require(len(source["files"]) == count_expected, "selected source denominator")
            for path, expected in source["files"].items():
                mode, kind, oid = leaves[path]
                require(kind == "blob" and mode in ("100644", "100755"), "regular source")
                if path not in source_cache:
                    source_cache[path] = {**identity(git_object(args.repo, "blob", oid)), "git_blob": oid}
                require(source_cache[path]["sha256"] == expected, f"actual source bytes: {path}")
            execution = json.loads(members["EXECUTION.json"])
            commands = execution["commands"]
            actual_receipts = []
            for line in log.splitlines():
                payload = line.split(" ", 1)[-1]
                if payload.startswith("{"):
                    value = json.loads(payload)
                    if "argv" in value:
                        actual_receipts.append(value)
            require(actual_receipts == commands, "full job exact command receipts and order")
            for command in commands:
                require(command["exit_code"] == 0 and command == json.loads(members[f"logs/{command['name']}.json"]),
                        "command outcome and sidecar")
            receipt.update({"selected_source_files": source["files"], "commands": commands,
                            "tests": tests(members["logs/native-tests.log"], 243),
                            "binary_digests": json.loads(members["BINARIES.json"]), "binary_bytes_retained": False,
                            "complete_wall_seconds": execution["complete_wall_seconds"]})
            if name == "ENGINEERING":
                require(json.loads(members["SOURCE_AFTER.json"]) == source["files"], "engineering source unchanged")
                outcome = json.loads(members["OUTCOME.json"])
                require(outcome["engineering_qualified"] is True and outcome["candidate_gate_passed"] is None
                        and outcome["final_scored"] is False and outcome["scientific_study_executed"] is False,
                        "engineering scope")
                require(log.count("Ran 3 tests in ") == 1 and re.search(r"Z OK\s*$", log, re.M), "three lifecycle controls")
                receipt.update({"python_controls": 3, "examples_built": 3, "examples_executed": 0})
            else:
                require(members["FINAL_DIFF.patch"] == b"" and execution["tests_after_fix_or_format"] is False,
                        "original final source diff and command order")
                receipt["development_recount"] = recount(members)
                if name == "KERNEL":
                    receipt["encoder_tests"] = tests(members["logs/encoder-tests.log"], 7)
        receipts[name] = receipt
    fence = decoded["142577725196.FULL_JOB.log"].decode("utf-8")
    require("local_control_inventory_unavailable" in fence and "check_blob_size.py" not in fence,
            "Fence failed before original blob checker execution")
    require(all((root / n).read_bytes() == b for n, b in originals.items()), "originals unchanged")
    result = {"schema": "hepta.lifecycle-614-independent-readback.v1", "source_commit": HEAD, "source_tree": TREE,
              "status": "VERIFIED_ORIGINAL_EXECUTION_AND_NEGATIVE_SCIENCE", "archives": receipts,
              "source_files": source_cache, "containers": containers, "originals_unchanged": True,
              "reader": identity(Path(__file__).read_bytes()), "new_native_executions": 0, "new_model_executions": 0,
              "saved_development_predictions_recounted": 71680, "consumed_final_decoded_or_scored": False,
              "blob_policy_job": {"job_id": 142577725196, "status": "FAILED_FENCE_SETUP", "checker_executed": False},
              "all_repository_checks_passed": False, "adoption": False, "reward": False,
              "limits": ["Source selection is not complete build closure; executable bytes are not retained.",
                         "Saved development predictions were read; archived code and binaries were not executed.",
                         "Child CPU and enclosing wall receipts have different scopes and must not be summed twice.",
                         "Already observed development data provides no independent future quality claim."]}
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")
    print(json.dumps({"status": result["status"], "source_files": len(source_cache),
                      "saved_predictions_recounted": 71680, "new_native_executions": 0,
                      "new_model_executions": 0, "output": str(args.output)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
