"""Verify the stored results and their per-row evidence using only the Python standard library."""
import hashlib
import json
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parent
rows = 3498
pin = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(name):
    return json.loads((ROOT / name).read_text())


model = (ROOT / "phase.bin").read_bytes()
assert len(model) == 10664 and sha(model) == pin
assert model[:8] == b"HCSNPD01" and len(model[8:]) == 2664 * 4
source = (ROOT.parent / "gpu_pen" / "gpu_result.json").read_bytes()
saved = {}
for name, report in [("aten","gpu_aten_replay.json"), ("scalar","gpu_rust_replay.json")]:
    result = load(report)
    assert result["source_result_sha256"] == sha(source) and result["model_sha256"] == pin
    assert result["rows"] == rows and result["logits"] == rows * 10
    assert result["byte_identical_second_cold_process"] and len(result["rejection_checks"]) == 19
    assert result["cpu_reference_gate"] == (name == "aten")
    wire = zlib.decompress((ROOT / (name + "_predictions.zlib")).read_bytes())
    assert len(wire) == 12 + 43 * rows and wire[:8] == b"PENLOG01"
    assert struct.unpack_from("<I", wire, 8) == (rows,) and sha(wire) == result["wire_output_sha256"]
    predictions, events = [], []
    for label, count, *logits in struct.iter_unpack("<BH10f", wire[12:]):
        assert label == max(range(10), key=logits.__getitem__) and 0 <= count <= 192
        predictions.append(label)
        events.append(count)
    assert sum(events) == result["total_spikes"] and sha(bytes(predictions)) == result["rust_class_sha256"]
    saved[name] = predictions, events
assert saved["aten"][1] == saved["scalar"][1]
assert [i for i,(a,b) in enumerate(zip(saved["aten"][0],saved["scalar"][0])) if a!=b] == [1313]
assert load("gpu_aten_replay.json")["max_logit_abs"] == 0
assert load("main_decoder.json")["result"].endswith("decoder=Encoding prediction_calls=0")
print("Verified frozen artifact, 6,996 stored native predictions, 69,960 logits, all per-row counts, and main decoder rejection.")
