"""Read retained bytes and arithmetic only; do not import or run any model."""
from pathlib import Path
import ast
import collections
import hashlib
import io
import json
import math
import os
import struct
import zipfile

BASE = Path("/tmp/hepta_observation400_29c21622cfa1")
OUT = Path("/workspace/scratch/29c21622cfa1/observation400_root_review")
HANDOFF = BASE / "execution_first_v2_handoff"
ORIGINAL = BASE / "execution_first_v2.original.zip"
LOCAL = BASE / "execution_first_v2"
SOURCE = BASE / "revision_v2/source/experiments/multimodal_output_portfolio/observation_bayes_full400_20261225"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def npy(raw):
    assert raw[:6] == b"\x93NUMPY"
    major = raw[6]
    assert major in (1, 2, 3)
    offset = 10 if major == 1 else 12
    length = struct.unpack("<H" if major == 1 else "<I", raw[8:offset])[0]
    header = ast.literal_eval(raw[offset:offset+length].decode().strip())
    assert header["fortran_order"] is False
    return header, raw[offset+length:]


def main():
    raw = ORIGINAL.read_bytes()
    assert len(raw) == 26378131
    assert digest(raw) == "ea5e07a15d6eac4aadd2a4d0a75283bd9b49387f07b75218e9530d3fe679bcb1"
    with zipfile.ZipFile(ORIGINAL) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) and archive.testzip() is None
        inventory = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
        assert set(names) == set(inventory) | {"FILE_MANIFEST.json"}
        for name, item in inventory.items():
            value = archive.read(name)
            assert len(value) == item["bytes"] and digest(value) == item["sha256"]
            assert value == (LOCAL/name).read_bytes()
        publication = json.loads((BASE/"revision_v2/PUBLICATION_MANIFEST.json").read_bytes())
        for name in publication["files"]:
            stored = "executor/"+name.removeprefix("execution/") if name.startswith("execution/") else "source/"+name
            assert archive.read(stored) == (SOURCE/name).read_bytes()
        result = json.loads(archive.read("science/data/RESULT.json"))
        assert archive.read("science/data/RESULT.json") == (HANDOFF/"RESULT.json").read_bytes()
        execution = json.loads(archive.read("EXECUTION.json"))
        assert execution["returncode"] == 0 and execution["retry_count"] == 0
        assert result["passed"] and result["source_commit"] == "42d4bcf2d86c7a6f4be0397cadf8d78051297750"
        journal = [json.loads(line) for line in archive.read("science/data/journal.jsonl").splitlines()]
        pending, entered, completed = {}, collections.Counter(), collections.Counter()
        qvi_returns = scalar_coordinates = 0
        max_mass_error = 0.0
        for index, row in enumerate(journal):
            assert row["sequence"] == index
            if row["phase"] not in ("before_call", "returned_call"):
                continue
            key = (row["scope"], row["kind"], row["label"])
            if row["phase"] == "before_call":
                assert key not in pending
                pending[key] = index
                entered[row["kind"]] += 1
                continue
            assert pending.pop(key) < index
            completed[row["kind"]] += 1
            receipt = row["original"]
            assert receipt["bytes_retained"] and receipt["scope"] == row["scope"]
            value = archive.read("science/data/"+receipt["path"])
            assert len(value) == receipt["bytes"] and digest(value) == receipt["sha256"]
            if row["kind"] != "qvi_step":
                continue
            with zipfile.ZipFile(io.BytesIO(value)) as arrays:
                assert arrays.testzip() is None
                header, data = npy(arrays.read("typed_tree_json.npy"))
                assert header["descr"] == "|u1"
                fields = json.loads(data)["fields"]["state"]["fields"]
                values = {}
                for name, shape in (("boundary", [2, 8]), ("active", [2, 8, 40]),
                                    ("age", [2, 8, 8]), ("escape", [2, 8])):
                    item = fields[name]
                    assert item["shape"] == shape and item["dtype"] == "<f8"
                    h, b = npy(arrays.read(item["array"]+".npy"))
                    assert list(h["shape"]) == shape and h["descr"] == "<f8"
                    assert len(b) == math.prod(shape)*8
                    values[name] = struct.unpack("<"+"d"*math.prod(shape), b)
                    assert all(math.isfinite(x) for x in values[name])
                for cell in range(16):
                    assert -.45-2e-14 <= values["boundary"][cell] <= -.05+2e-14
                    masses = (values["active"][40*cell:40*(cell+1)]
                              + values["age"][8*cell:8*(cell+1)]
                              + (values["escape"][cell],))
                    assert min(masses) >= -2e-14
                    max_mass_error = max(max_mass_error, abs(math.fsum(masses)-1))
                qvi_returns += 1
                scalar_coordinates += 800
        assert not pending
        assert dict(entered) == result["counts"]["entered"]
        assert dict(completed) == result["counts"]["completed"] == dict(entered)
        assert qvi_returns == 1776 and max_mass_error < 1e-9

    directions = result["derivatives"]["directions"]
    assert len(directions) == 36
    seen, maxima = set(), collections.defaultdict(float)
    for row in directions:
        key = (row["block"], row["kind"], row["h"])
        assert key not in seen
        seen.add(key)
        column = 0 if row["kind"] == "ndu" else 1
        central = (row["returned_values"][1][column]-row["returned_values"][0][column])/(2*row["h"])
        assert central == row["central"]
        error = abs(row["analytic"]-central)/max(1., abs(row["analytic"]), abs(central))
        assert error == row["scaled_error"] and error <= 2e-8
        maxima[row["kind"]] = max(maxima[row["kind"]], error)
    omitted = []
    for row in result["derivatives"]["omissions"]:
        witnesses = row["witnesses"]
        assert len(witnesses) == 18 and row["max_gradient_difference"] > 1e-12
        for witness in witnesses:
            assert abs(witness["central"]-witness["omitted_pairing"]) == witness["omitted_error"]
        assert any(w["omitted_error"] > max(10*w["complete_error"], 1e-10) for w in witnesses)
        omitted.append(row["omission"])
    assert len(omitted) == 5 and len(result["refusals"]) == 16
    assert all(x["no_new_physics"] for x in result["refusals"])
    storage = result["storage_only_contracts"]
    assert len(storage) == 3 and storage[0]["calls"] == 0
    assert storage[1]["original"]["bytes_retained"] is True
    assert storage[2]["retention_failures"][0]["retention"]["bytes_retained"] is False
    binding = json.loads((HANDOFF/"LIBRARY_BINDING.json").read_bytes())
    for name, value in binding["verified_xattrs"].items():
        assert os.getxattr(binding["file"], name).decode() == value
    receipt = {
        "schema": "hepta.observation400.root-original-readback.v1",
        "published_source": result["source_commit"], "original_sha256": digest(raw),
        "payloads_crc_sha_and_local_verified": len(inventory),
        "source_files_verified": len(publication["files"]), "journal_rows": len(journal),
        "actual_registered_entered_and_completed": dict(entered),
        "complete_qvi_returns_decoded": qvi_returns, "saved_state_coordinates_read": scalar_coordinates,
        "max_saved_mass_error_fsum": max_mass_error, "fd_saved_scalar_pairs_recalculated": len(directions),
        "max_fd_scaled_error_by_objective": dict(maxima), "omission_witnesses_checked": 90,
        "refusals": 16, "storage_only_cases": 3, "new_model_physics_gradient_calls": 0,
        "source_imports": 0, "library_xattrs_verified": True,
        "scope": "Complete original identities, actual journal/returned state layout and mass, saved scalar FD arithmetic; no new forward/backward or numerical qualification execution.",
    }
    (OUT/"FIRST_RESULT_READBACK.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
