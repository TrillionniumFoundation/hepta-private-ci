"""Exact raw-row oracle for the fixed two-role experiment.

The oracle sees both role configurations on the review host only. Remote
workers use role-specific packages and do not receive these reference rows.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import time

import peer_round as p


def raw_normal_equation(rows, targets, prior, lam):
    n, d, q = len(rows), len(rows[0]), len(targets[0])
    gram = [[sum((row[i] * row[j] for row in rows), F(0)) for j in range(d)] for i in range(d)]
    rhs = [[sum((row[i] * target[j] for row, target in zip(rows, targets)), F(0)) for j in range(q)] for i in range(d)]
    h = [[gram[i][j] + (n * lam if i == j else 0) for j in range(d)] for i in range(d)]
    b = [[rhs[i][j] + n * lam * prior[i][j] for j in range(q)] for i in range(d)]
    augmented = [h[i] + b[i] for i in range(d)]
    for k in range(d):
        pivot = next(i for i in range(k, d) if augmented[i][k])
        augmented[k], augmented[pivot] = augmented[pivot], augmented[k]
        divisor = augmented[k][k]
        augmented[k] = [v / divisor for v in augmented[k]]
        for i in range(d):
            if i != k:
                multiplier = augmented[i][k]
                augmented[i] = [v - multiplier * w for v, w in zip(augmented[i], augmented[k])]
    return tuple(tuple(row[d:]) for row in augmented), tuple(map(tuple, gram)), tuple(map(tuple, rhs))


def qualify(root, output, actual_packets=None):
    started, cpu = time.perf_counter(), time.process_time()
    common = json.loads((root / "frozen_inputs/common.json").read_text())
    configs = {role: json.loads((root / f"frozen_inputs/{role}_config.json").read_text()) for role in ("rog", "colab")}
    rows, targets, packets, measurements = [], [], [], []
    for role in ("rog", "colab"):
        x, y = p.generated_rows(common, configs[role])
        rows.extend(x)
        targets.extend(y)
        if actual_packets is None:
            packet, measured = p.make_packet(common, configs[role])
            packets.append(packet)
            measurements.append(measured)
        else:
            packets.append(json.loads(Path(actual_packets[role]).read_text()))
    forward = p.solve_packets(common, packets)
    reverse = p.solve_packets(common, list(reversed(packets)))
    prior = p.decode(common["prior"], 9, 3)
    weights, gram, rhs = raw_normal_equation(rows, targets, prior, F(common["lambda"]))
    candidate = forward["candidate"]
    checks = {
        "two_order_candidate_bytes_equal": p.canonical(candidate) == p.canonical(reverse["candidate"]),
        "independent_raw_row_weights_exact": p.encode(weights) == candidate["weights"],
        "independent_raw_row_gram_exact": p.encode(gram) == candidate["canonical_gram"],
        "independent_raw_row_rhs_exact": p.encode(rhs) == candidate["canonical_rhs"],
        "rows_count": len(rows) == 768,
    }
    controls = p.fault_controls(common, packets)
    result = {"passed": all(checks.values()), "checks": checks, "controls": controls,
              "candidate_sha256": forward["candidate_sha256"], "candidate": candidate,
              "local_measurements": measurements, "actual_packets_used": actual_packets is not None,
              "packet_sha256": {packet["body"]["role"]: p.digest(packet) for packet in packets},
              "common_sha256": p.digest(common), "source_sha256": p.local_sources(),
              "qualification_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "execution": {"wall_s": time.perf_counter() - started, "cpu_s": time.process_time() - cpu},
              "scope": "one fixed synthetic objective; two orders; no hidden model validation"}
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"passed": result["passed"], "candidate_sha256": result["candidate_sha256"],
                      "controls_rejected": controls["rejections"], "execution": result["execution"]}))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 4):
        raise SystemExit("qualify_peer_round.py OUTPUT [ROG_PACKET COLAB_PACKET]")
    actual = None if len(sys.argv) == 2 else {"rog": sys.argv[2], "colab": sys.argv[3]}
    qualify(Path(__file__).resolve().parent, sys.argv[1], actual)
