"""Recover the two original frames; serialize one shared physical table per case."""
import hashlib
import json
from pathlib import Path
import struct
import sys

ARMS = ("KEEP", "EDIT", "GD128_FULL", "GD128_EIGHTH")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def prepare(root, output):
    import numpy as np
    sys.path.insert(0, str(root / "source"))
    import frame_groups
    import world_journal
    original = json.loads((root / "source/PROTOCOL.json").read_text())
    selection = json.loads((root / "actual_v1/owner/science/INPUT_selection.original").read_bytes())
    work = {}
    output.mkdir(exist_ok=False)
    receipts = {}
    for domain in ("IID", "OOD"):
        raw = (root / f"actual_v1/owner/science/INPUT_frame_{domain}.original").read_bytes()
        assert pin(raw) == original["input_files"][f"frame_{domain}"]
        index, body = frame_groups.decode(raw, work, lambda: None)
        saved = world_journal.recover(body, work, lambda: None)
        assert saved["tail"] == "COMPLETE"
        prefix = saved["checkpoint"]["prefix"]
        graph, arrays = prefix["graph"], prefix["raw"]
        observed = selection["cases"][domain]["observation"]
        canonical = lambda x: json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        assert hashlib.sha256(canonical(graph)).hexdigest() == observed["graph_sha256"]
        n = len(graph["states"])
        # New order is a deterministic bijection, not a new graph or model run.
        order = sorted(range(n), key=lambda i: (graph["states"][i]["tick"], i))
        inverse = {old: new for new, old in enumerate(order)}
        for i in range(n):
            for action in graph["edges"][i]:
                for _, child, _ in action:
                    assert inverse[child] > inverse[i]
        blob = bytearray(b"HWSPDG01" + struct.pack("<III", n, inverse[graph["initial"]], 4))
        for old in order:
            blob.extend(struct.pack("<B", sum(int(x) << a for a, x in enumerate(graph["masks"][old]))))
            blob.extend(struct.pack("<6d", *graph["terminal"][old]))
            for edges in graph["edges"][old]:
                blob.extend(struct.pack("<I", len(edges)))
                for probability, child, fee in edges:
                    blob.extend(struct.pack("<dId", probability, inverse[child], fee))
        for arm in ARMS:
            for key, value in arrays[arm].items():
                assert hashlib.sha256(value.tobytes()).hexdigest() == prefix["result"]["raw_array_pins"][arm][key]
            for old in order:
                blob.extend(struct.pack("<Bd", int(arrays[arm]["actions"][old]), float(arrays[arm]["values"][old])))
        (output / f"{domain}.bin").write_bytes(blob)
        # The independent reference uses the original graph and native arrays,
        # not a parse of the serialized Rust table or Rust-computed envelopes.
        reference = {"graph": graph, "order": order, "arms": {
            arm: {"actions": arrays[arm]["actions"].tolist(), "values": arrays[arm]["values"].tolist()}
            for arm in ARMS}}
        (output / f"{domain}.reference.private.json").write_bytes(canonical(reference))
        receipts[domain] = {"input": pin(blob), "frame": pin(raw), "states": n,
            "graph_sha256": observed["graph_sha256"], "original_index": index,
            "head_sha256": selection["heads"], "native_array_pins": prefix["result"]["raw_array_pins"],
            "reference": pin(canonical(reference)), "deterministic_topological_bijection": True}
    (output / "PREPARATION.json").write_text(json.dumps({"cases": receipts, "decoder_work": work,
        "new_model_forward_or_training": 0}, indent=2) + "\n")
    print(json.dumps({d: {"states": x["states"], "input": x["input"]} for d, x in receipts.items()}))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
