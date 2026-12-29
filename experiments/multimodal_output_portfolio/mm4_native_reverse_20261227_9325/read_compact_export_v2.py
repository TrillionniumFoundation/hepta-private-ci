"""Read the compact MM4 export without loading any model or live class."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np

ARCHIVE_SHA = "9fe4a872ea977d262f5c976f1f1ad5ef66e849d8d164ca852ed72e1773fefb7c"
ORIGINAL_SHA = "3988697144eecfe04e159adf1ddf9bd277267ff77d19a2060cd555e66d7b97d7"


def readback(path):
    started = time.perf_counter()
    raw = path.read_bytes()
    assert len(raw) == 3039597
    assert hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names)) == 32
        manifest = json.loads(archive.read("MANIFEST.json"))
        expected_names = {r["name"] for r in manifest["members"]}
        assert set(names) == expected_names | {"MANIFEST.json"}
        for row in manifest["members"]:
            data = archive.read(row["name"])
            assert len(data) == row["bytes"]
            assert hashlib.sha256(data).hexdigest() == row["sha256"]
        docs = {name: json.loads(archive.read(name))
                for name in names if name.endswith(".json")}
        packed_arrays = archive.read("TYPED_ARRAYS.npz")
    origin = docs["PROVENANCE.json"]["full_original_archive"]
    assert origin["sha256"] == ORIGINAL_SHA
    assert origin["bytes"] == 937107177
    with np.load(io.BytesIO(packed_arrays), allow_pickle=False) as arrays_file:
        arrays = {name: arrays_file[name] for name in arrays_file.files}
    assert len(arrays) == 197
    seen = set()

    def resolve(value):
        if isinstance(value, dict):
            if set(value) == {"npz_array"}:
                info = value["npz_array"]
                array = arrays[info["key"]]
                assert array.dtype.str == info["dtype"]
                assert list(array.shape) == info["shape"]
                assert array.size == info["words"]
                assert np.isfinite(array).all()
                assert hashlib.sha256(array.tobytes(order="C")).hexdigest() == info["raw_sha256"]
                seen.add(info["key"])
                return array
            return {key: resolve(item) for key, item in value.items()}
        if isinstance(value, list):
            return [resolve(item) for item in value]
        return value

    decoded = {name: resolve(value) for name, value in docs.items()}
    assert seen == set(arrays)
    assert sum(a.size for a in arrays.values()) == 890994
    pullback = decoded["complete_live_pullback_return.json"][0]["value"]
    directions = decoded["frozen_probe_and_all_directions.json"][0]["value"]
    bars = pullback["parameters"]

    def dot(left, right):
        assert left.shape == right.shape and left.dtype == right.dtype
        return float(np.sum(left * right))

    generator = directions["generator"]
    ad = {
        "generator": dot(bars["text_weight"], generator["T_weight"])
        + dot(bars["text_bias"], generator["T_bias"])
        + sum(dot(a, b) for a, b in zip(
            bars["numeric_weights"], generator["numeric_weights"], strict=True))
        + sum(dot(a, b) for a, b in zip(
            bars["numeric_biases"], generator["numeric_biases"], strict=True)),
        "physical": dot(bars["body"], directions["physical"]["body"])
        + dot(bars["drive_raw"], directions["physical"]["drive"]),
        "critic": dot(bars["critic_weight"], directions["critic"]["weight"])
        + dot(bars["critic_bias"], directions["critic"]["bias"]),
        "embedding": sum(dot(a, b) for a, b in zip(
            pullback["embedding"], directions["embedding"], strict=True)),
    }
    saved_ad = decoded["CENTRE_DERIVATIVES.json"]["derivatives"]
    ad_errors = {key: abs(value - saved_ad[key]) for key, value in ad.items()}
    assert max(ad_errors.values()) <= 32 * np.finfo(np.float64).eps
    result = decoded["RESULT.json"]
    ledgers = result["point_ledgers"]
    scalars = decoded["complete_live_scalar_forward.json"]
    assert len(ledgers) == len(scalars) == 17
    for point, saved in zip(ledgers, scalars, strict=True):
        value = saved["value"]
        assert value["value"] == point["objective"]
        assert [x["row_identity"] for x in value["local_returns"]] == point["row_identities"]
        assert value["terminal_definition_identity"] == result["terminal_identity"]
    points = {row["point"]: row for row in ledgers}
    fd = []
    for kind in ("generator", "physical", "critic", "embedding"):
        for step, h in enumerate((2.0 ** -12, 2.0 ** -13)):
            plus = points[f"{kind}_h{step}_plus"]
            minus = points[f"{kind}_h{step}_minus"]
            assert plus["delta"] == h and minus["delta"] == -h
            difference = (plus["objective"] - minus["objective"]) / (2 * h)
            saved = [x for x in result["checks"] if x["kind"] == kind and x["h"] == h]
            assert len(saved) == 1
            assert difference == saved[0]["finite_difference"]
            error = abs(ad[kind] - difference)
            assert error <= saved[0]["tolerance"]
            fd.append({"kind": kind, "h": h, "ad": ad[kind],
                       "fd": difference, "absolute_error": error,
                       "original_tolerance": saved[0]["tolerance"]})
    native = decoded["native_original.json"]
    assert len(native) == 583
    requests, returns = {}, {}
    for item in native:
        value = item["value"]
        if value["operation"] != "native_numeric":
            continue
        wire = bytes.fromhex(value["raw_hex"])
        assert wire.endswith(b"\n") and b"\r" not in wire
        seq = value["sequence"]
        if value["phase"] == "request":
            assert seq not in requests
            assert hashlib.sha256(wire[:-1]).hexdigest() == value["request_sha256"]
            assert wire[:-1].decode("ascii").split("\t")[:2] == [value["command"], str(seq)]
            requests[seq] = value
        elif value["phase"] == "returned":
            assert seq not in returns
            assert hashlib.sha256(wire).hexdigest() == value["return_sha256"]
            fields = wire[:-1].decode("ascii").split("\t")
            assert fields[-1] == "DENY_ALL"
            assert fields[0] == "OK" and int(fields[1]) == seq
            returns[seq] = (value, fields)
        else:
            raise AssertionError("Unknown native phase")
    assert set(requests) == set(returns) == set(range(1, 147))
    for seq, request in requests.items():
        returned, fields = returns[seq]
        assert request["command"] == returned["command"] == fields[2]
        assert fields[3] == request["request_sha256"]
    counts = Counter(row["command"] for row in requests.values())
    assert counts == {"HELLO": 1, "LINEARIZE": 136, "VJP": 8, "QUIT": 1}
    return {
        "schema": "ndu.mm4.compact-export-root-readback.v2",
        "archive_sha256": ARCHIVE_SHA,
        "original_archive_sha256": ORIGINAL_SHA,
        "archive_members": 32,
        "manifested_members": len(manifest["members"]),
        "arrays": len(arrays), "array_words": 890994,
        "native_records": len(native),
        "native_wire_pairs": len(requests),
        "native_commands": dict(counts),
        "typed_point_values": len(scalars),
        "ad_reconstruction_errors": ad_errors,
        "finite_differences": fd,
        "new_scientific_or_codec_or_target_calls": 0,
        "full_original_archive_read_in_this_process": False,
        "scope": "Complete compact-export integrity and saved AD/FD recomputation.",
        "passed": True,
        "wall_seconds": time.perf_counter() - started,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = readback(args.archive)
    text = json.dumps(result, indent=2) + "\n"
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(text)
    print(text, end="")
