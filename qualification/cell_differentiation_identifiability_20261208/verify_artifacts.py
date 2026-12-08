"""Verify existing cloud artifacts with the standard library; no model rerun."""
import ast
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parent
ARCHIVE_SHA256 = "4ce3d056a1254a67890df30ead059f6566e744269972ce8dca2b7d642a359a25"
REPORT_SHA256 = "2fea660d7cef438edb44a862c17f14a6c2942f1c08e956b8cf532108792d4520"
PREFIX = "differentiation-originals/"

def npy_parts(data):
    assert data[:6] == b"\x93NUMPY"
    version = tuple(data[6:8])
    if version == (1, 0):
        size, begin = struct.unpack("<H", data[8:10])[0], 10
    else:
        assert version in ((2, 0), (3, 0))
        size, begin = struct.unpack("<I", data[8:12])[0], 12
    header = ast.literal_eval(data[begin:begin+size].decode())
    assert header["descr"] in ("<f8", "<i8")
    assert header["fortran_order"] is False
    body = data[begin+size:]
    assert len(body) == math.prod(header["shape"])*8
    if header["descr"] == "<f8":
        assert all(math.isfinite(x[0]) for x in struct.iter_unpack("<d", body))
    return header, body

def verify(directory):
    directory = Path(directory)
    packed = (directory/"originals.tar.gz").read_bytes()
    encoded = (directory/"report.json").read_bytes()
    assert hashlib.sha256(packed).hexdigest() == ARCHIVE_SHA256
    assert hashlib.sha256(encoded).hexdigest() == REPORT_SHA256
    report = json.loads(encoded)
    study = report["differentiation"]
    assert report["status"] == study["status"] == "passed"
    assert len(study["native_hepta_sgd"]) == len(study["numpy_adamw_reference"]) == 9
    arrays_checked = snapshots = receipts_checked = mse_checks = 0
    cases = []
    with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as archive:
        members = archive.getmembers()
        assert len({m.name for m in members}) == len(members)
        assert all(m.isdir() or m.isfile() for m in members)
        def read(name):
            member = archive.getmember(PREFIX+name)
            assert member.isfile()
            return archive.extractfile(member).read()
        assert read("cloud-report.json") == encoded
        for name, sha in report["source_sha256"].items():
            assert hashlib.sha256(read(name)).hexdigest() == sha, name
        for name, count in (("differentiation-tests.stderr", 13),
                            ("switching_study/switching-tests.stderr", 6)):
            text = read(name).decode()
            assert int(re.search(r"Ran (\d+) tests? in", text).group(1)) == count
            assert text.rstrip().endswith("OK")
        for case in study["native_hepta_sgd"]:
            name = f"hepta_sgd_seed{case['seed']}_rank{case['rank']}"
            with zipfile.ZipFile(io.BytesIO(read("results/"+name+"/trajectory.npz"))) as data:
                for suffix in ("parameters", "predictions"):
                    left = data.read("private_"+suffix+".npy")
                    assert left == data.read("bank_"+suffix+".npy")
                    header, _ = npy_parts(left)
                    assert header["shape"][0] == 85
                    arrays_checked += 1
                header, body = npy_parts(data.read("tasks.npy"))
                assert header["shape"] == (84,)
                tasks = [v[0] for v in struct.iter_unpack("<q", body)]
                assert [tasks.count(i) for i in range(7)] == [12]*7
                assert npy_parts(data.read("row_ids.npy"))[0]["shape"] == (84, 8)
            receipts = [json.loads(line) for line in read("results/"+name+"/training_receipts.jsonl").splitlines()]
            assert len(receipts) == 84
            for record in receipts:
                for arm in ("private", "bank"):
                    receipt = record[arm]
                    assert receipt["status"] == "completed" and receipt["completed_steps"] == 1
                    receipts_checked += 1
                for key in ("loss_before", "loss_after", "dataset_digest",
                            "source_bundle_digest", "candidate_bundle_digest"):
                    assert record["private"][key] == record["bank"][key]
            snapshots += 85
            cases.append(name)
        for case in study["numpy_adamw_reference"]:
            name = f"numpy_adamw_seed{case['seed']}_{case['schedule']}"
            with zipfile.ZipFile(io.BytesIO(read("results/"+name+"/trajectory.npz"))) as data:
                for suffix in ("weights", "first", "second", "steps", "selected_events", "predictions", "losses"):
                    left = data.read("private_blocks_"+suffix+".npy")
                    assert left == data.read("sparse_conditioned_bank_"+suffix+".npy")
                    header, _ = npy_parts(left)
                    assert header["shape"][0] == (210 if suffix == "losses" else 211)
                    arrays_checked += 1
                header, body = npy_parts(data.read("task_ids.npy"))
                assert header["shape"] == (210,)
                tasks = [v[0] for v in struct.iter_unpack("<q", body)]
                assert [tasks.count(i) for i in range(7)] == case["task_update_counts"]
                _, label_bytes = npy_parts(data.read("labels.npy"))
                labels = [x[0] for x in struct.iter_unpack("<d", label_bytes)]
                for arm, summary in case["arms"].items():
                    _, values = npy_parts(data.read(arm+"_predictions.npy"))
                    final = [x[0] for x in struct.iter_unpack("<d", values[-len(labels)*8:])]
                    mse = math.fsum((x-y)**2 for x, y in zip(final, labels))/len(labels)
                    assert math.isclose(mse, summary["final_panel_mse"], rel_tol=1e-12, abs_tol=1e-12)
                    mse_checks += 1
            snapshots += 211
            cases.append(name)
        owner = json.loads(read("results/hepta_sgd_seed17_rankNone/owner/owner_receipts.json"))
        assert owner == study["native_hepta_sgd"][0]["owner"]
        assert set(owner["statuses"].values()) == {"committed"}
        assert owner["all_state_applied"] is True
        assert owner["first_provider_calls"] == 3 and owner["cold_replay_provider_calls"] == 0
    result = dict(schema="hepta.differentiation-retained-evidence-verification.v1",
        archive_sha256=ARCHIVE_SHA256, report_sha256=REPORT_SHA256,
        source_files_verified=len(report["source_sha256"]),
        paired_complete_trajectory_arrays_checked=arrays_checked,
        matched_state_snapshots_including_initial=snapshots,
        actual_native_training_receipts_checked=receipts_checked,
        raw_final_mse_summaries_recomputed=mse_checks,
        cases=cases, owner_receipts_match_report=True,
        differentiation_tests_in_original_log=13, switching_tests_in_original_log=6,
        no_training_rerun=True, no_new_task_samples=True)
    (directory/"artifact_verification.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    return result

if __name__ == "__main__":
    print(json.dumps(verify(ROOT/"cloud/v2"), sort_keys=True))
