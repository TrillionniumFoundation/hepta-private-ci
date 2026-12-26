"""Frozen two-host research protocol; exact values, explicit message bindings.

Hash checks bind bytes, not worker truthfulness or identity. No raw data from
the other role are needed for make_packet/solve_packets. See PROTOCOL.zh-CN.md.
"""
import argparse
import copy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

from affine_transport import (AffineShard, CanonicalMoments, Contract, add,
                              global_solve, identity, matrix, multiply,
                              scale, transpose)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def encode(a):
    return [[f"{x.numerator}/{x.denominator}" for x in row] for row in a]


def decode(value, rows, cols):
    if (not isinstance(value, list) or len(value) != rows
            or any(not isinstance(row, list) or len(row) != cols for row in value)):
        raise ValueError("matrix shape")
    result = []
    for row in value:
        new = []
        for x in row:
            if not isinstance(x, str) or len(x) > 160:
                raise ValueError("rational encoding")
            y = F(x)
            if x != f"{y.numerator}/{y.denominator}":
                raise ValueError("noncanonical rational")
            new.append(y)
        result.append(new)
    return matrix(result)


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def local_sources():
    root = Path(__file__).resolve().parent
    return {name: file_sha(root / name) for name in ("peer_round.py", "affine_transport.py")}


def check_common(common):
    if (common.get("version") != 1 or common.get("feature_width") != 8
            or common.get("actions") != ["call", "put", "continue"]
            or type(common.get("generation")) is not int
            or set(common.get("roles", {})) != {"rog", "colab"}
            or common.get("lambda") != "1/16"
            or common.get("source_sha256") != local_sources()):
        raise ValueError("common contract or local source mismatch")
    for role, record in common["roles"].items():
        if (record["count"] != 384 or record["offset"] != (0 if role == "rog" else 384)
                or not isinstance(record["config_sha256"], str)
                or len(record["config_sha256"]) != 64):
            raise ValueError("role allocation")
        decode(record["local_from_canonical"], 9, 9)
    decode(common["prior"], 9, 3)


def ids_for(common, role):
    record = common["roles"][role]
    return [digest({"epoch": common["epoch"], "index": record["offset"] + i})
            for i in range(record["count"])]


def generated_rows(common, config):
    """Only the supplied role's seed is read. SHA is a deterministic data law."""
    role = config["role"]
    count = common["roles"][role]["count"]
    rows, targets = [], []
    seed = config["seed"]
    for i in range(count):
        block = hashlib.sha256(f"{seed}:{i}".encode()).digest()
        x = [F(block[j] % 9 - 4, 4) for j in range(8)] + [F(1)]
        y = []
        for action in range(3):
            linear = sum((F(((action + 2) * (j + 1)) % 7 - 3, 8) * x[j]
                          for j in range(8)), F(0))
            # Fixed nonlinear component/noise prevents a planted exact readout.
            y.append(linear + F(action - 1, 8) + x[0] * x[1] / 8
                     + F(block[8 + action] % 5 - 2, 32))
        rows.append(x)
        targets.append(y)
    return matrix(rows), matrix(targets)


def contract_for(common):
    return Contract(parent=common["parent"], canonical_features=common["features"],
                    target_units=common["target_units"],
                    action_ids=tuple(common["actions"]), feature_width=8)


def make_packet(common, config):
    check_common(common)
    role = config.get("role")
    if role not in common["roles"] or digest(config) != common["roles"][role]["config_sha256"]:
        raise ValueError("role config mismatch")
    begin, cpu = time.perf_counter(), time.process_time()
    rows, targets = generated_rows(common, config)
    transform = decode(common["roles"][role]["local_from_canonical"], 9, 9)
    local_rows = multiply(rows, transpose(transform))
    shard = AffineShard.from_rows(contract_for(common), ids_for(common, role),
                                 local_rows, targets, transform)
    body = {
        "version": 1, "role": role, "common_sha256": digest(common),
        "generation": common["generation"], "epoch": common["epoch"],
        "source_sha256": local_sources(), "config_sha256": digest(config),
        "sample_ids": ids_for(common, role),
        "local_from_canonical": encode(transform),
        "gram": encode(shard.gram), "rhs": encode(shard.rhs),
    }
    packet = {"body": body, "body_sha256": digest(body)}
    raw_local_bytes = canonical({"rows": encode(local_rows), "targets": encode(targets)})
    raw_canonical_bytes = canonical({"rows": encode(rows), "targets": encode(targets)})
    return packet, {
        "role": role, "rows": len(rows), "generation_and_statistics_wall_s": time.perf_counter() - begin,
        "generation_and_statistics_cpu_s": time.process_time() - cpu,
        "statistics_packet_bytes": len(canonical(packet)),
        "raw_local_rows_json_bytes": len(raw_local_bytes),
        "raw_canonical_rows_json_bytes": len(raw_canonical_bytes),
        "raw_local_rows_sha256": hashlib.sha256(raw_local_bytes).hexdigest(),
        "raw_canonical_rows_sha256": hashlib.sha256(raw_canonical_bytes).hexdigest(),
        "raw_rows_transmitted": False,
        "raw_json_includes_sample_ids": False,
        "sample_ids_json_bytes": len(canonical(body["sample_ids"])),
        "timing_scope": "local row generation, exact moments, packet construction and size accounting",
    }


def validate_packet(common, packet):
    if (not isinstance(packet, dict) or set(packet) != {"body", "body_sha256"}
            or digest(packet["body"]) != packet["body_sha256"]):
        raise ValueError("content digest")
    body = packet["body"]
    if not isinstance(body, dict):
        raise ValueError("packet body")
    role = body.get("role")
    if role not in common["roles"]:
        raise ValueError("unknown role")
    record = common["roles"][role]
    if body.get("common_sha256") != digest(common):
        raise ValueError("common digest")
    if body.get("generation") != common["generation"] or body.get("epoch") != common["epoch"]:
        raise ValueError("stale generation or epoch")
    if body.get("version") != 1 or body.get("source_sha256") != common["source_sha256"]:
        raise ValueError("version or source")
    if body.get("config_sha256") != record["config_sha256"]:
        raise ValueError("config digest")
    if body.get("sample_ids") != ids_for(common, role):
        raise ValueError("allocated sample identities")
    if body.get("local_from_canonical") != record["local_from_canonical"]:
        raise ValueError("affine map")
    gram, rhs = decode(body.get("gram"), 9, 9), decode(body.get("rhs"), 9, 3)
    if gram != transpose(gram):
        raise ValueError("Gram symmetry")
    return role, AffineShard(contract_for(common), frozenset(body["sample_ids"]),
                             decode(record["local_from_canonical"], 9, 9), gram, rhs).canonical()


def solve_packets(common, packets):
    check_common(common)
    if len(packets) != len(common["roles"]):
        raise ValueError("missing or extra participant")
    begin, cpu = time.perf_counter(), time.process_time()
    seen, merged = set(), None
    for packet in packets:
        role, moments = validate_packet(common, packet)
        if role in seen:
            raise ValueError("duplicate role")
        seen.add(role)
        merged = moments if merged is None else merged.merge(moments)
    if seen != set(common["roles"]):
        raise ValueError("missing participant")
    n = len(merged.sample_ids)
    precision = scale(identity(9), n * F(common["lambda"]))
    prior = decode(common["prior"], 9, 3)
    w = global_solve(merged, precision, prior)
    lhs = multiply(add(merged.gram, precision), w)
    rhs = add(merged.rhs, multiply(precision, prior))
    if lhs != rhs:
        raise ArithmeticError("nonzero exact normal residual")
    candidate = {"common_sha256": digest(common), "generation": common["generation"],
                 "sample_ids_sha256": digest(sorted(merged.sample_ids)), "n": n,
                 "weights": encode(w), "canonical_gram": encode(merged.gram),
                 "canonical_rhs": encode(merged.rhs), "precision": encode(precision)}
    return {"candidate": candidate, "candidate_sha256": digest(candidate),
            "exact_normal_residual": "0/1", "solve_wall_s": time.perf_counter() - begin,
            "solve_cpu_s": time.process_time() - cpu, "received_roles_order": [p["body"]["role"] for p in packets]}


def fault_controls(common, packets):
    def changed(field, value, rehash=True):
        mutated = copy.deepcopy(packets[0])
        mutated["body"][field] = value
        if rehash:
            mutated["body_sha256"] = digest(mutated["body"])
        return [mutated, packets[1]]

    cases = {
        "content_sha_mismatch": changed("generation", -1, False),
        "wrong_common_rehashed": changed("common_sha256", "0" * 64),
        "stale_generation_rehashed": changed("generation", common["generation"] - 1),
        "duplicate_role": [packets[0], packets[0]],
        "out_of_allocation_sample": changed("sample_ids", ["f" * 64] + packets[0]["body"]["sample_ids"][1:]),
        "matrix_shape": changed("gram", packets[0]["body"]["gram"][:-1]),
        "missing_participant": [packets[0]],
    }
    out = {}
    for name, values in cases.items():
        try:
            solve_packets(common, values)
        except (ValueError, ArithmeticError) as error:
            out[name] = {"rejected": True, "reason": str(error)}
        else:
            raise AssertionError(f"control unexpectedly accepted: {name}")
    forged_gram = copy.deepcopy(packets[0]["body"]["gram"])
    value = F(forged_gram[0][0]) + 1
    forged_gram[0][0] = f"{value.numerator}/{value.denominator}"
    forged = solve_packets(common, changed("gram", forged_gram))
    baseline = solve_packets(common, packets)
    if forged["candidate"]["weights"] == baseline["candidate"]["weights"]:
        raise AssertionError("forged moment did not alter frozen fixture")
    return {"rejection_controls": out, "rejections": len(out),
            "semantic_forgery": {"structurally_accepted": True, "weights_changed": True,
                                 "candidate_sha256": forged["candidate_sha256"],
                                 "meaning": "content binding is not proof that moments came from declared rows"}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("local", "replica"))
    parser.add_argument("--common", required=True)
    parser.add_argument("--config")
    parser.add_argument("--own-packet")
    parser.add_argument("--peer-packet")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    common = json.loads(Path(args.common).read_text())
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("fresh output directory required")
    started, cpu = time.perf_counter(), time.process_time()
    if args.mode == "local":
        if not args.config or args.own_packet:
            raise ValueError("local role requires only own config")
        own, measured = make_packet(common, json.loads(Path(args.config).read_text()))
        (out / "own_packet.json").write_bytes(canonical(own))
        result = {"local": measured}
    else:
        if not args.own_packet or args.config:
            raise ValueError("replica merge consumes packets without regenerating rows")
        own = json.loads(Path(args.own_packet).read_text())
        result = {}
    if args.peer_packet:
        peer = json.loads(Path(args.peer_packet).read_text())
        result["replica"] = solve_packets(common, [own, peer])
        result["controls"] = fault_controls(common, [own, peer])
    elif args.mode == "replica":
        raise ValueError("replica requires peer packet")
    result["execution"] = {"python": platform.python_version(), "system": platform.system(),
                           "machine": platform.machine(), "source_sha256": local_sources(),
                           "wall_s": time.perf_counter() - started, "cpu_s": time.process_time() - cpu,
                           "mode": args.mode, "role": own["body"]["role"],
                           "own_raw_rows_present": args.mode == "local", "peer_raw_rows_present": False}
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"role": own["body"]["role"], "mode": args.mode,
                      "candidate_sha256": result.get("replica", {}).get("candidate_sha256"),
                      "controls": result.get("controls", {}).get("rejections")}))


if __name__ == "__main__":
    main()
