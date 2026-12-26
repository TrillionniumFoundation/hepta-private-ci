"""Isolated arithmetic qualification; no production owner or model mutation.

Two hosts compute disjoint raw integer products. Existing CellHead/encoder
digest encodings and frozen native score oracles are reused. The JSON receipts
are experiment artifacts, not a new production admission protocol.
"""

import argparse
import copy
import hashlib
import json
from pathlib import Path
import platform
import struct
import time
import urllib.request


COMMIT = "b8cc0561807c4c3e4e98cadd1871edd2a89d6843"
REQUEST = "pft-q24-crosshost-20261214-b8cc-r1"
Q = 1 << 24
LIMIT = 8 * Q
NAMES = ["gate", "start", "next0", "next1", "start_alt"]
FILES = {
    "gate": "b9b009eea5bed8c444a2ef064ac2455d16b7e3f051319d96be0d2f36f58c2eda",
    "start": "b5d5287d22e4bdf02fe6edaa90209f66caef3d171cdb0960cd619c4c13594c2d",
    "next0": "e2acffb1cbed06efb3981cabfa795eb651f509d8b7dd586fefe28d4802c199ea",
    "next1": "bc83f5485c5209ef490c1ba1edb6e38f382d5cc430d5088f56cb87397ec0272a",
    "start_alt": "2882dab10eb91a3167e3bffd04da7e3dd5490a5f7de2164824297c165c84861c",
}
ASSIGNMENTS = {"left": ("rog", 0, 256), "right": ("ai395", 256, 512)}
BASE = ("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
        + COMMIT + "/qualification/pft-anchored-head-20261210/continuation/hepta-parity/")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def u64(n):
    return struct.pack(">Q", n)


def ivec(values):
    return u64(len(values)) + b"".join(struct.pack(">q", x) for x in values)


def seal(body):
    return {"body": body, "sha256": sha(canonical(body))}


def require(ok, code):
    if not ok:
        raise ValueError(code)


def save_new(path, obj):
    data = canonical(obj) + b"\n"
    if path.exists():
        require(path.read_bytes() == data, "EXISTING_ARTIFACT_DIFFERS")
    else:
        with path.open("xb") as f:
            f.write(data)
    return {"name": path.name, "bytes": len(data), "sha256": sha(data)}


def fixtures(root):
    directory = root / "fixtures"
    directory.mkdir(parents=True, exist_ok=True)
    data, downloads = {}, []
    for name in NAMES:
        path = directory / (name + ".json")
        started = time.perf_counter_ns()
        cached = path.exists()
        if cached:
            raw = path.read_bytes()
        else:
            with urllib.request.urlopen(BASE + name + ".json", timeout=25) as response:
                raw = response.read(1000000)
            require(sha(raw) == FILES[name], "FIXTURE_DOWNLOAD_HASH")
            with path.open("xb") as f:
                f.write(raw)
        require(sha(raw) == FILES[name], "FIXTURE_BYTES_HASH")
        d = json.loads(raw)
        n, rows = d["cols"], d["actions"] + 2
        require(n == 512 and len(d["weights"]) == rows * (n + 1), "FIXTURE_SHAPE")
        require(all(type(x) is int and abs(x) <= LIMIT for x in d["weights"]), "WEIGHT_RANGE")
        require(sha(b"".join(struct.pack(">q", x) for x in d["weights"])) == d["sha"],
                "FROZEN_PARAMETER_PAYLOAD_HASH")
        for case in d["cases"]:
            require(len(case["features"]) == n and
                    all(type(x) is int and abs(x) <= LIMIT for x in case["features"]),
                    "FEATURE_RANGE")
        data[name] = d
        downloads.append({"fixture": name, "sha256": sha(raw), "bytes": len(raw),
                          "was_cached": cached, "read_or_download_ns": time.perf_counter_ns() - started})
    return data, downloads


def context(name, d, case_index):
    """Exact native encoding copied from fixed b8cc Rust source, not a new identity."""
    index = NAMES.index(name)
    n, actions = d["cols"], d["actions"]
    weights = d["weights"][:(actions + 2) * n]
    bias = d["weights"][(actions + 2) * n:]
    cell = ("cell:" + str(index)).encode()
    encoder = hashlib.sha256(("isolated-head-" + str(index)).encode()).digest()
    head_bytes = (b"hepta.neuron.cell-head.v1" + u64(len(cell)) + cell + u64(1) + encoder
                  + u64(n) + u64(actions) + struct.pack(">q", 0) + ivec(weights) + ivec(bias))
    x = d["cases"][case_index]["features"]
    native_request = "execution:" + str(index) + "-" + str(case_index)
    result = {"fixture": name, "case_index": case_index,
              "fixture_sha256": FILES[name], "source_commit": COMMIT,
              "work_request_id": REQUEST, "native_request_id": native_request,
              "cell_id": cell.decode(), "generation": 1, "encoder_digest": encoder.hex(),
              "head_digest": sha(head_bytes), "parameter_payload_sha256": d["sha"],
              "input_digest": sha(b"hepta.neuron.shared-encoder.input.q24.v1" + ivec(x)),
              "feature_digest": sha(b"hepta.neuron.shared-encoder.feature.q24.v1" + ivec(x)),
              "bias_sha256": sha(ivec(bias)), "input_width": n, "row_count": actions + 2,
              "action_width": actions}
    result["request_binding_sha256"] = sha(canonical(result))
    return result


def slice_binding(d, case_index, start, stop):
    n, rows = d["cols"], d["actions"] + 2
    weights = [d["weights"][r*n+j] for r in range(rows) for j in range(start, stop)]
    x = d["cases"][case_index]["features"][start:stop]
    return {"columns": [start, stop], "column_ids_sha256": sha(canonical(list(range(start, stop)))),
            "weight_slice_sha256": sha(ivec(weights)), "feature_slice_sha256": sha(ivec(x)),
            "worker_bias_contribution": "none"}


def worker(root, side):
    start_wall = time.time_ns()
    started = time.perf_counter_ns()
    d, reads = fixtures(root)
    host, begin, end = ASSIGNMENTS[side]
    compute_start = time.perf_counter_ns()
    cases = []
    total_multiply_adds = 0
    for name in NAMES:
        f = d[name]
        n, rows = f["cols"], f["actions"] + 2
        for case_index, case in enumerate(f["cases"]):
            x = case["features"]
            # The expected score oracle is deliberately unused in this worker.
            raw = [sum(f["weights"][row*n+j] * x[j] for j in range(begin, end))
                   for row in range(rows)]
            require(all(-(1 << 127) <= value < (1 << 127) for value in raw), "I128_PRODUCT_RANGE")
            cases.append({"context": context(name, f, case_index),
                          "slice": slice_binding(f, case_index, begin, end),
                          "raw_sums": [str(value) for value in raw]})
            total_multiply_adds += rows * (end - begin)
    compute_ns = time.perf_counter_ns() - compute_start
    machine = Path("/etc/machine-id").read_bytes().strip()
    body = {"artifact_kind": "isolated-q24-partial-receipt", "source_commit": COMMIT,
            "work_request_id": REQUEST, "side": side, "configured_host": host,
            "machine_id_sha256": sha(machine), "hostname_sha256": sha(platform.node().encode()),
            "machine_arch": platform.machine(), "python": platform.python_version(),
            "worker_source_sha256": sha(Path(__file__).read_bytes()),
            "generation": 1, "columns": [begin, end], "cases": cases,
            "multiply_adds": total_multiply_adds, "compute_and_binding_ns": compute_ns,
            "reads": reads, "started_unix_ns": start_wall,
            "finished_unix_ns": time.time_ns(), "total_worker_ns": time.perf_counter_ns() - started,
            "native_rust_rerun": False, "new_model_forward": False, "production_owner_invoked": False}
    result = save_new(root / ("receipt_" + side + ".json"), seal(body))
    print(json.dumps({"phase": "worker_complete", "side": side, "host": host,
                      "cases": len(cases), "multiply_adds": total_multiply_adds,
                      "compute_and_binding_ns": compute_ns, "artifact": result}), flush=True)


def toward_zero(n):
    return n // Q if n >= 0 else -((-n) // Q)


def aggregate_values(receipts, data, source_sha):
    require(len(receipts) == 2, "PARTITION_COUNT")
    bodies = []
    for receipt in receipts:
        b = receipt["body"]
        require(receipt["sha256"] == sha(canonical(b)), "RECEIPT_HASH")
        require(b["source_commit"] == COMMIT, "SOURCE_VERSION")
        require(b["work_request_id"] == REQUEST, "WORK_REQUEST")
        require(b["worker_source_sha256"] == source_sha, "WORKER_SOURCE")
        require(b["generation"] == 1, "GENERATION")
        require(b["side"] in ASSIGNMENTS, "SIDE")
        host, begin, end = ASSIGNMENTS[b["side"]]
        require(b["configured_host"] == host and b["columns"] == [begin, end], "HOST_PARTITION")
        require(len(b["cases"]) == 20, "CASE_COUNT")
        bodies.append(b)
    require({b["side"] for b in bodies} == {"left", "right"}, "PARTITION_COVERAGE")
    require(len({b["machine_id_sha256"] for b in bodies}) == 2, "HOSTS_NOT_DISTINCT")
    bodies.sort(key=lambda x: x["columns"][0])
    require(bodies[0]["columns"][1] == bodies[1]["columns"][0] and
            bodies[0]["columns"][0] == 0 and bodies[1]["columns"][1] == 512, "COLUMN_COVERAGE")
    rows, score_count, max_raw = [], 0, 0
    position = 0
    for name in NAMES:
        f = data[name]
        n, nr = f["cols"], f["actions"] + 2
        bias = f["weights"][nr*n:]
        for ci, case in enumerate(f["cases"]):
            total = [0] * nr
            for body in bodies:
                part = body["cases"][position]
                require(part["context"] == context(name, f, ci), "CASE_BINDING")
                begin, end = body["columns"]
                require(part["slice"] == slice_binding(f, ci, begin, end), "SLICE_OR_BIAS_BINDING")
                require(len(part["raw_sums"]) == nr, "RAW_ROW_COUNT")
                for k, value in enumerate(part["raw_sums"]):
                    require(type(value) is str and str(int(value)) == value, "EXACT_DECIMAL_INTEGER")
                    total[k] += int(value)
            # Central bias once, one division; never add rounded partial scores.
            full = [total[k] + bias[k] * Q for k in range(nr)]
            require(all(-(1 << 127) <= v < (1 << 127) for v in full), "I128_ACCUMULATOR")
            scores = [toward_zero(v) for v in full]
            require(all(abs(v) <= LIMIT for v in scores), "NATIVE_OUTPUT_RANGE")
            require(scores[:f["actions"]] == case["expected"], "FROZEN_NATIVE_ORACLE_MISMATCH")
            require(scores[-2:] == [0, 0], "NATIVE_AUXILIARY_MISMATCH")
            rows.append({"fixture": name, "case_index": ci, "raw_total_with_bias": [str(v) for v in full],
                         "scores": scores, "native_request_id": context(name, f, ci)["native_request_id"]})
            max_raw = max(max_raw, *map(abs, full))
            score_count += f["actions"]
            position += 1
    return {"cases": position, "action_scores": score_count, "auxiliary_scores": 2 * position,
            "max_abs_raw_accumulator": str(max_raw), "bias_applications_per_score": 1,
            "division_applications_per_score": 1, "records": rows}


def aggregate(root):
    started = time.perf_counter_ns()
    data, reads = fixtures(root)
    left = json.loads((root / "receipt_left.json").read_bytes())
    right = json.loads((root / "receipt_right.json").read_bytes())
    source_sha = sha(Path(__file__).read_bytes())
    compute_start = time.perf_counter_ns()
    result = aggregate_values([left, right], data, source_sha)
    compute_ns = time.perf_counter_ns() - compute_start
    controls = []

    def rejected(name, rs, expected):
        try:
            aggregate_values(rs, data, source_sha)
        except ValueError as exc:
            require(str(exc) == expected, "UNEXPECTED_REJECTION:" + name + ":" + str(exc))
            controls.append({"case": name, "rejected": True, "reason": str(exc),
                             "execution_scope": "logical corrupted-receipt replay on aggregator"})
        else:
            raise AssertionError("Negative control admitted: " + name)

    wrong = copy.deepcopy(right["body"])
    wrong["source_commit"] = "0" * 40
    rejected("wrong_version_with_resealed_receipt", [left, seal(wrong)], "SOURCE_VERSION")
    rejected("duplicate_partition", [left, left], "PARTITION_COVERAGE")
    rejected("missing_partition", [left], "PARTITION_COUNT")
    wrong = copy.deepcopy(right["body"])
    wrong["cases"][0]["slice"]["worker_bias_contribution"] = "applied"
    rejected("wrong_bias_owner_with_resealed_receipt", [left, seal(wrong)], "SLICE_OR_BIAS_BINDING")
    wrong = copy.deepcopy(right["body"])
    wrong["cases"][0]["raw_sums"][0] = str(int(wrong["cases"][0]["raw_sums"][0]) + 3*Q)
    rejected("hidden_extra_bias_raw_with_resealed_receipt", [left, seal(wrong)],
             "FROZEN_NATIVE_ORACLE_MISMATCH")
    report = {"artifact_kind": "isolated-q24-two-host-aggregation", "source_commit": COMMIT,
              "work_request_id": REQUEST, "worker_source_sha256": source_sha,
              "configured_hosts": [left["body"]["configured_host"], right["body"]["configured_host"]],
              "machine_id_sha256": [left["body"]["machine_id_sha256"], right["body"]["machine_id_sha256"]],
              "receipt_body_sha256": [left["sha256"], right["sha256"]],
              "receipt_file_sha256": {n: sha((root / n).read_bytes())
                                      for n in ["receipt_left.json", "receipt_right.json"]},
              "arithmetic": result, "negative_controls": controls,
              "aggregation_and_validation_ns": compute_ns,
              "total_aggregation_including_controls_ns": time.perf_counter_ns() - started,
              "reads": reads, "finished_unix_ns": time.time_ns(),
              "native_rust_rerun": False, "model_forward": False, "independent_operators": False,
              "production_owner_invoked": False, "byzantine_proof": False,
              "raw_tamper_detection_uses_known_fixture_oracle": True}
    artifact = save_new(root / "aggregate.json", report)
    print(json.dumps({"phase": "aggregate_complete", "cases": result["cases"],
                      "action_scores": result["action_scores"], "negative_controls": len(controls),
                      "aggregation_and_validation_ns": compute_ns, "artifact": artifact}), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["worker", "aggregate"])
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--side", choices=list(ASSIGNMENTS))
    args = parser.parse_args()
    args.root.mkdir(parents=True, exist_ok=True)
    if args.mode == "worker":
        require(args.side is not None, "WORKER_SIDE_REQUIRED")
        worker(args.root, args.side)
    else:
        aggregate(args.root)


if __name__ == "__main__":
    main()
