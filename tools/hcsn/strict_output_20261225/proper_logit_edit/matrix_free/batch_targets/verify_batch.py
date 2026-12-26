"""Verify preregistration, immutable ancestors, each saved weight and journal."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(panel, data):
    module, panel, data = Path(__file__).resolve().parent, Path(panel), Path(data)
    pre = json.loads((module/"PRE_RUN.json").read_text())
    for name, expected in pre["source_sha256"].items(): assert digest(module/name) == expected, name
    ancestors = []
    for parent in (module.parent, module.parent.parent):
        manifest = json.loads((parent/"MANIFEST.json").read_text())
        for name, info in manifest["files"].items(): assert digest(parent/name) == info["sha256"], name
        ancestors.append(dict(module=parent.name, manifest_sha256=digest(parent/"MANIFEST.json"), files=len(manifest["files"])))
    result = json.loads((panel/"result.json").read_text())
    journal = [json.loads(line) for line in (panel/"records.jsonl").read_text().splitlines()]
    assert result["complete"] and result["records"] == journal and len(journal) == 12
    assert result["schedule"] == [row["case"] for row in journal]
    assert result["protocol_sha256"] == digest(module/"PROTOCOL.json")
    assert result["pre_run_sha256"] == digest(module/"PRE_RUN.json")
    assert digest(data/"RECEIPT.json") == result["protocol"]["data_receipt_sha256"]
    receipt = json.loads((data/"RECEIPT.json").read_text())
    assert digest(data/"base.npz") == receipt["base_sha256"]
    for record in receipt["records"]:
        assert digest(data/record["input_file"]) == record["input_sha256"]
    records = []
    for index, row in enumerate(journal):
        case = row["case"]
        name = f"{index:02d}_{case['variant']}_s{case['speaker']}_p{int(case['protected'])}"
        assert digest(panel/(name+".log")) == row["log_sha256"]
        if "result" not in row:
            records.append(dict(case=case, returned=False)); continue
        assert digest(panel/(name+".json")) == row["result_sha256"]
        saved = row["result"]
        delta = np.load(panel/(name+".delta.npy"), allow_pickle=False)
        assert hashlib.sha256(delta.tobytes()).hexdigest() == saved["delta_sha256"]
        assert delta.shape == (960, 20) and np.isfinite(delta).all()
        assert saved["environment"]["cpu_affinity"] == [4]
        assert all(item["num_threads"] == 1 for item in saved["environment"]["threadpools"])
        for source, expected in saved["continuation_sources"].items(): assert digest(module/source) == expected
        records.append(dict(case=case, returned=True, status=saved["audit"]["status"], delta_sha256=saved["delta_sha256"]))
    return dict(schema="hcsn.batch-targets.verification.v1", status="passed", fits=12,
                all_weight_hashes_checked=True, journal_equal=True, ancestors=ancestors,
                sources=len(pre["source_sha256"]), data_hashes_checked=True, cpu4_singlethread=True,
                result_sha256=digest(panel/"result.json"), records=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--panel", required=True)
    parser.add_argument("--data", required=True); parser.add_argument("--out", required=True)
    args = parser.parse_args(); result = run(args.panel, args.data)
    Path(args.out).write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(dict(status=result["status"], fits=result["fits"], result_sha256=result["result_sha256"])))
