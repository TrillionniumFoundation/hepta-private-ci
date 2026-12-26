"""Verify saved scale evidence without rerunning training or changing records."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(data, panel):
    module = Path(__file__).resolve().parent
    data, panel = Path(data), Path(panel)
    pre = json.loads((module/"PRE_RUN.json").read_text())
    for name, expected in pre["source_sha256"].items():
        assert digest(module/name) == expected, name
    parent = json.loads((module.parent/"MANIFEST.json").read_text())
    for name, expected in parent["files"].items():
        assert digest(module.parent/name) == expected["sha256"], name
    receipt = json.loads((data/"RECEIPT.json").read_text())
    assert digest(data/"RECEIPT.json") == pre["data_receipt_sha256"]
    assert digest(data/"base.npz") == receipt["base_sha256"]
    base = np.load(data/"base.npz", allow_pickle=False)
    loaded = {}
    for row in receipt["records"]:
        source = data/row["input_file"]
        assert digest(source) == row["input_sha256"]
        with np.load(source, allow_pickle=False) as task:
            support, query = task["support"], task["query"]
        assert hashlib.sha256(support.tobytes()).hexdigest() == row["support_sha256"]
        assert hashlib.sha256(query.tobytes()).hexdigest() == row["query_sha256"]
        assert not np.intersect1d(support, query).size
        assert np.array_equal(np.sort(np.concatenate([support, query])), np.arange(len(base[f"labels_{row['speaker']}"])))
        assert np.all(np.bincount(base[f"labels_{row['speaker']}"][support], minlength=20) == row["shots"])
        loaded[row["speaker"], row["shots"]] = support
    for speaker in (11, 4, 5):
        assert np.isin(loaded[speaker, 5], loaded[speaker, 20]).all()
    result = json.loads((panel/"result.json").read_text())
    journal = [json.loads(line) for line in (panel/"driver_records.jsonl").read_text().splitlines()]
    assert result["complete"] and len(result["records"]) == 36
    assert result["records"] == journal
    assert result["schedule"] == [row["case"] for row in journal]
    assert result["protocol_sha256"] == digest(module/"PROTOCOL.json")
    records = []
    for index, row in enumerate(journal):
        case, saved = row["case"], row["result"]
        assert row["exit_code"] == 0 and not row["timed_out"]
        name = f"{index:02d}_{case['method']}_s{case['speaker']}_n{case['shots']}_p{int(case['protected'])}_{case['level']}"
        assert digest(panel/(name+".json")) == row["result_sha256"]
        assert digest(panel/(name+".log")) == row["log_sha256"]
        delta = np.load(panel/(name+".delta.npy"), allow_pickle=False)
        assert hashlib.sha256(delta.tobytes()).hexdigest() == saved["delta_sha256"]
        assert np.isfinite(delta).all() and delta.shape == (960, 20)
        assert saved["data_receipt_sha256"] == digest(data/"RECEIPT.json")
        for source, expected in saved["sources"].items():
            location = module/source if (module/source).exists() else module.parent/source
            assert digest(location) == expected, source
        assert saved["environment"]["cpu_affinity"] == [4]
        assert all(t["num_threads"] == 1 for t in saved["environment"]["threadpools"])
        records.append(dict(case=case, delta_sha256=saved["delta_sha256"], status=saved["audit"]["status"]))
    return dict(schema="hcsn.matrix-free.verification.v1", status="passed", fits=36,
                frozen_parent_files=len(parent["files"]), pre_run_files=len(pre["source_sha256"]),
                result_sha256=digest(panel/"result.json"), journal_equal=True,
                all_delta_hashes_verified=True, all_data_hashes_verified=True,
                support_query_disjoint_and_complete=True, support_nested=True,
                cpu4_singlethread=True, records=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--panel", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    result = run(args.data, args.panel)
    Path(args.out).write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({key: result[key] for key in ("status", "fits", "frozen_parent_files", "result_sha256")}))
