"""Read archived arrays and hashes only; never import or execute Model."""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import tarfile

import numpy as np


def read_archive(path):
    with tarfile.open(path, "r:gz") as archive:
        members = archive.getmembers()
        assert len(members) == len({item.name for item in members})
        values = {}
        for item in members:
            name = PurePosixPath(item.name)
            assert item.isfile() and not name.is_absolute() and ".." not in name.parts
            values[item.name] = archive.extractfile(item).read()
        return values


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def arrays(raw):
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


def assert_same(left, right):
    assert set(left) == set(right)
    for key in left:
        a, b = left[key], right[key]
        assert a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evidence, source = read_archive(args.evidence), read_archive(args.source)
    sha = lambda value: hashlib.sha256(value).hexdigest()
    assert evidence["frozen-source.tar.gz"] == args.source.read_bytes()
    manifest = json.loads(source["PRE_EXECUTION_SOURCE_MANIFEST.json"])
    assert set(source) == set(manifest["files"]) | {"PRE_EXECUTION_SOURCE_MANIFEST.json"}
    for name, meta in manifest["files"].items():
        value = source[name]
        assert evidence["source/" + name] == value
        assert meta == {"bytes": len(value), "sha256": sha(value)}
    plan = json.loads(source["PLAN.json"])
    results = {key.removeprefix("source/results/"): value for key, value in evidence.items()
               if key.startswith("source/results/")}
    artifacts = json.loads(results["ARTIFACT_MANIFEST.json"])
    assert set(results) == set(artifacts) | {"ARTIFACT_MANIFEST.json"}
    for name, meta in artifacts.items():
        assert meta == {"bytes": len(results[name]), "sha256": sha(results[name])}
    report = json.loads(results["report.json"])
    assert report["all_checks_passed"] and report["plan_sha256"] == sha(source["PLAN.json"])
    assert json.loads(results["source-exception-events.json"]) == []
    for key, expected in plan["budget"]["source_calls"].items():
        value = report["source_calls_total"][key]
        assert value["attempted"] == value["returned"] == value["return_events"] == expected
        assert value["exception_events"] == value["returns_after_exception"] == 0
    fits = json.loads(results["fit-events.json"])
    tails = json.loads(results["optimizer-events.json"])
    assert len(fits) == 6 and len(tails) == 7 and all(row["completed"] for row in fits + tails)
    physical = sum(row["after"] - row["before"] for row in fits if row["operator"] == "original")
    physical += sum(row["after"] - row["before"] for row in tails)
    assert physical == report["physical_optimizer_steps"] == plan["budget"]["physical_optimizer_steps"] == 9
    refusals = json.loads(results["refusal-events.json"])
    assert sorted(row["id"] for row in refusals) == sorted(plan["refusal_cases"])
    assert all(row["completed"] and row["code"] == row["expected"] and row["unchanged"]
               and row["source_calls"] == 0 for row in refusals)
    a = lambda name: arrays(results[name])
    root = "ordinary_transition/"
    assert_same(a(root + "original-signal-after.npz"), a(root + "factored-signal-after.npz"))
    for label in ("original-zero", "factored-zero"):
        assert_same(a(root + label + "-before.npz"), a(root + label + "-after.npz"))
    assert_same(a("source-gradient-0.npz"), a("source-gradient-1.npz"))
    for index in (2, 3):
        assert all(np.count_nonzero(value) == 0 for value in a("source-gradient-" + str(index) + ".npz").values())
    candidates = json.loads(results["candidate-roster.json"])
    cold = json.loads(results["cold-report.json"])
    assert len(candidates) == len(cold["candidates"]) == 4 and cold["passed"]
    for key, value in cold["source_calls"].items():
        expected = 4 if key in ("candidate.__init__", "candidate.load") else 0
        assert value["attempted"] == value["returned"] == expected
    for name, recovered in zip(candidates, cold["candidates"], strict=True):
        record = json.loads(results[name + "/candidate.json"])
        assert sha(canonical(record["parent"])) == record["parent_digest"]
        assert sha(canonical(record["output"])) == record["output_digest"] == recovered["output_digest"]
        assert sha(bytes.fromhex(record["proposal_hex"])) == record["proposal_sha256"]
        raw = results[name + "/model.npz"]
        assert sha(raw) == record["model_sha256"] == recovered["file_sha256"]
        values = arrays(raw)
        assert int(values["steps"]) == record["output"]["steps"]
        for group, prefix in (("params", "p_"), ("m", "m_"), ("v", "v_")):
            for key, packed in record["output"]["groups"][group].items():
                value = values[prefix + key]
                assert value.shape == tuple(packed["shape"]) and value.dtype.str == packed["dtype"]
                assert value.tobytes().hex() == packed["hex"]
    for name, ref in ((candidates[0], root + "original-signal-after.npz"),
                      (candidates[1], "delayed_feedback_rebase/current-target-original-after.npz")):
        candidate = a(name + "/model.npz"); candidate.pop("config")
        assert_same(candidate, a(ref))
    scalars = []
    for index in (5, 6):
        before, after, grads = (a("optimizer-" + str(index) + suffix + ".npz")
                                for suffix in ("-before", "-after", "-gradients"))
        g = float(grads["by"][0]); norm = math.hypot(*(float(x) for v in grads.values() for x in v.flat))
        assert norm < plan["gradient_cap"] and -1 < g < 0
        m = 0.9 * float(before["m_by"][0]) + 0.1 * g
        v = 0.999 * float(before["v_by"][0]) + 0.001 * g * g
        p = float(before["p_by"][0]) - plan["learning_rate"] * (m / (1 - 0.9**2)) / (math.sqrt(v / (1 - 0.999**2)) + 1e-8)
        actual = [float(after[key][0]) for key in ("m_by", "v_by", "p_by")]
        np.testing.assert_allclose(actual, [m, v, p], atol=plan["scalar_tolerance"], rtol=plan["scalar_tolerance"])
        scalars.append({"actual": actual, "independent": [m, v, p], "delta": p - float(before["p_by"][0])})
    assert scalars[0]["delta"] < 0 < scalars[1]["delta"]
    output = {"schema": "hepta.optimizer-transition.readonly-qa.v1", "passed": True,
              "evidence_sha256": sha(args.evidence.read_bytes()), "source_sha256": sha(args.source.read_bytes()),
              "source_files": len(manifest["files"]), "artifact_files": len(artifacts),
              "archive_members": len(evidence), "refusals": len(refusals), "physical_optimizer_steps": physical,
              "candidate_checkpoints": len(candidates), "moment_scalar_checks": scalars,
              "original_factored_states_bitwise_equal": True, "trace_reference_states_bitwise_equal_in_these_cases": True,
              "missing_label_scope": "Execution record and source review; no new model operation in this QA",
              "model_imports": 0, "model_constructions": 0, "forward_calls": 0, "optimizer_calls": 0,
              "scope": "Pure archived byte/array/arithmetic readback, not a repeated scientific campaign"}
    args.output.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
