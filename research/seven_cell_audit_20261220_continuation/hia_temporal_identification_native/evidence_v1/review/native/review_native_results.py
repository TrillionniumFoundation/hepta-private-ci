"""Offline independent review of retained native records; never loads a library."""

import argparse
import hashlib
import json
import struct
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path


def require(value, description):
    if not value:
        raise ValueError(description)


def independent_frame(source, initial, workspace):
    """Direct Python-integer oracle; no production limbs or oracle imports."""
    invalid = 0xFFFFFFFF
    if len(workspace) != 16 or len(initial) != 80:
        return invalid, initial, None
    count, prior_l, prior_o, version = struct.unpack("<QHhI", workspace)
    if not (count <= 512 and 64 <= prior_l <= 512 and -768 <= prior_o <= 768 and version == 1):
        return invalid, initial, None
    if len(source) != 22 * count:
        return invalid, initial, None
    rows = list(struct.iter_unpack("<iiiiHhh", source))
    for hx, hy, zx, zy, tick, ux, uy in rows:
        if not (tick <= 512 and abs(ux) <= 4096 and abs(uy) <= 4096):
            return invalid, initial, None
        if not (hx * hx + hy * hy <= 2**54 and zx * zx + zy * zy <= 2**54):
            return invalid, initial, None
    denominator = numerator_l = numerator_o = 0
    for hx, hy, zx, zy, tick, ux, uy in rows:
        rx, ry = zx - hx - 16 * tick * ux, zy - hy - 16 * tick * uy
        denominator += tick * tick * (zx * zx + zy * zy)
        numerator_l -= 65536 * tick * (zx * rx + zy * ry)
        numerator_o += 65536 * tick * (-zy * rx + zx * ry)
    if denominator == 0:
        return 0, initial, {"rows": count, "D": "0"}
    # Python // floors for negative inputs, hence negative halves also go upward.
    def quantize(numerator, low, high):
        value = (2 * numerator + denominator) // (2 * denominator)
        return min(high, max(low, value))
    lam, omg = quantize(numerator_l, 64, 512), quantize(numerator_o, -768, 768)
    payload = bytearray(struct.pack("<IIHhI", 1, 1, lam, omg, count))
    payload.extend(denominator.to_bytes(16, "little"))
    for numerator in (numerator_l, numerator_o):
        payload.extend(struct.pack("<q", (numerator > 0) - (numerator < 0)))
        payload.extend(abs(numerator).to_bytes(16, "little"))
    detail = {"rows": count, "D": str(denominator), "N_lambda": str(numerator_l),
              "N_omega": str(numerator_o), "coefficients": [lam, omg],
              "D_bits": denominator.bit_length(),
              "N_bits": max(abs(numerator_l).bit_length(), abs(numerator_o).bit_length())}
    return 80, bytes(payload), detail


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result-root", type=Path, required=True)
    parser.add_argument("--result-pin", required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--reference-pin", required=True)
    parser.add_argument("--build-result-pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.result_root.resolve(), args.output.resolve()
    require(not output.is_relative_to(root) and not root.is_relative_to(output), "output must be separate")
    output.mkdir(parents=True, exist_ok=False)
    reads = {}
    def read(name, expected=None):
        data = (root / name).read_bytes()
        pin = hashlib.sha256(data).hexdigest()
        require(expected is None or pin == expected, "pinned input differs: " + name)
        reads[name] = {"sha256": pin, "bytes": len(data)}
        return data
    result = json.loads(read("RESULT.json", args.result_pin))
    require(result["status"] == "PASS", "qualification must be retained PASS")
    require(result["source_pin"] == args.source_pin and result["reference_pin"] == args.reference_pin
            and result["build_result_pin"] == args.build_result_pin, "external pin chain")
    for prefix, name, pin in (("SOURCE_SNAPSHOT", "SOURCE_MANIFEST.json", args.source_pin),
                              ("REFERENCE_SNAPSHOT", "REFERENCE_MANIFEST.json", args.reference_pin)):
        manifest = json.loads(read(name, pin))
        for filename, entry in manifest["files"].items():
            data = read(prefix + "/" + filename, entry["sha256"])
            require(len(data) == entry["bytes"], "snapshot byte count")
    build = json.loads(read("BUILD_RESULT.json", args.build_result_pin))
    require(build["status"] == "PASS" and build["library_sha256"] == result["library_sha256"], "native build binding")
    events = [json.loads(line) for line in read("NATIVE_TRACE.jsonl").splitlines() if line]
    valid = [json.loads(line) for line in read("VALID_CASES.jsonl").splitlines() if line]
    rejected = [json.loads(line) for line in read("REJECTION_CASES.jsonl").splitlines() if line]
    require(len(events) == 76 and len(valid) == 15 and len(rejected) == 23, "closed counts")
    cases, counts, elapsed = [], Counter(), 0
    for offset in range(0, len(events), 2):
        before, after = events[offset:offset + 2]
        call = offset // 2 + 1
        require(before["event"] == "before" and after["event"] == "after", "event order")
        require(before["call"] == after["call"] == call and before["label"] == after["label"], "call binding")
        require(before["guards_hex"] == after["guards_hex"], "raw adjacent guards")
        inputs = [bytes.fromhex(value) for value in before["buffers_hex"]]
        outputs = [bytes.fromhex(value) for value in after["buffers_hex"]]
        require(len(inputs) == len(outputs) == 3, "three buffers")
        require(inputs[0] == outputs[0] and inputs[2] == outputs[2], "read-only inputs")
        expected_status, expected_output, detail = independent_frame(inputs[0], inputs[1], inputs[2])
        require(after["status"] == expected_status and outputs[1] == expected_output, "independent raw-byte oracle")
        if expected_status in (0, 0xFFFFFFFF):
            require(inputs == outputs, "zero-write HOLD/reject")
        counts[str(expected_status)] += 1
        require(isinstance(after["native_ns"], int) and after["native_ns"] >= 0, "native elapsed time")
        elapsed += after["native_ns"]
        cases.append({"call": call, "name": before["label"], "status": expected_status, "statistics": detail})
    require(counts == {"80": 12, "0": 3, str(0xFFFFFFFF): 23}, "all decisions retained")
    require(result["native_calls"] == 38 and result["native_elapsed_ns"] == elapsed, "actual cost reconciliation")
    for item, case in zip(valid + rejected, cases, strict=True):
        require(item["call"] == case["call"] and item["name"] == case["name"] and item["passed"], "case record order")
    names = {row["name"]: row for row in cases}
    require(names["max_D_512"]["statistics"]["D"] == str(2**81), "exact denominator boundary")
    require(names["mixed"]["statistics"] == names["mixed_reversed"]["statistics"], "order independence")
    cancellation = names["signed_cancellation_512"]["statistics"]
    require(cancellation["N_lambda"] == cancellation["N_omega"] == "0", "signed cancellation")
    for name, record in reads.items():
        require(hashlib.sha256((root / name).read_bytes()).hexdigest() == record["sha256"], "input changed")
    report = {"status": "PASS_OFFLINE_INDEPENDENT_REVIEW", "utc": datetime.now(UTC).isoformat(),
              "source_pin": args.source_pin, "reference_pin": args.reference_pin,
              "result_pin": args.result_pin, "build_result_pin": args.build_result_pin,
              "reviewer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "calls": cases, "native_original_calls": 38, "native_original_elapsed_ns": elapsed,
              "candidate_folds": sum(c["statistics"]["rows"] for c in cases if c["status"] == 80),
              "review_native_calls": 0, "review_new_labels": 0, "original_inputs_unchanged": True,
              "read_manifest": reads, "limits": ["exact retained arithmetic evidence, not quality/adoption",
              "trace hashes are bound by this review; root external evidence seal remains separate",
              "this review never imports production code or loads a native library"]}
    with (output / "INDEPENDENT_REVIEW.json").open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True); stream.write("\n")
    print(json.dumps({"status": report["status"], "native_calls_added": 0,
                      "result_sha256": hashlib.sha256((output / "INDEPENDENT_REVIEW.json").read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
