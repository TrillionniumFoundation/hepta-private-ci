"""Independently bind the ridge certificate to native all-action receipts."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check(handoff_path, data_path):
    h = json.loads(handoff_path.read_bytes())
    require(sha(data_path) == h["data_sha256"], "data identity")
    require(h["denominator"] == 2**24 and h["ridge"] == 16, "profile")
    with np.load(data_path, allow_pickle=False) as data:
        raw_x, raw_z = data["X"], data["Z"]
        require(raw_x.shape == (15607, 61) and raw_z.shape == (15607, 5), "data shape")
        require(np.issubdtype(raw_x.dtype, np.integer)
                and np.issubdtype(raw_z.dtype, np.integer), "integer source dtype")
        require(np.all((raw_x == 0) | (raw_x == 1)), "unconverted binary data")
        require(np.all((raw_z[:, 0] >= 0) & (raw_z[:, 0] < 27)), "label domain")
        x = raw_x.astype(np.int64)
        labels = raw_z[:, 0].astype(np.int64)
    require(x.shape == (15607, 61) and np.all((x == 0) | (x == 1)), "binary data")
    x = np.column_stack((x, np.ones(len(x), dtype=np.int64)))
    require(h["training"]["count"] == len(x)
            and h["training"]["sorted_id_range"] == [0, len(x) - 1], "membership")
    ids = np.arange(len(x), dtype="<u8")
    require(hashlib.sha256(ids.tobytes()).hexdigest()
            == h["training"]["sample_ids_sha256"], "training IDs digest")
    gram = x.T @ x + 16 * np.eye(62, dtype=np.int64)
    target = x.T @ np.eye(27, dtype=np.int64)[labels]
    for matrix, key in ((gram, "gram_i64le_sha256"), (target, "rhs_i64le_sha256")):
        require(hashlib.sha256(matrix.astype("<i8").tobytes()).hexdigest()
                == h["training"][key], key)
    q = h["weights_q24"]
    require(len(q) == 62 and all(len(row) == 27 for row in q), "coefficient shape")
    require(all(type(v) is int and abs(v) <= 8 * 2**24 for row in q for v in row),
            "coefficient domain")
    require(h["feature_order"] == list(range(61))
            and h["action_order"] == list(range(27)), "feature/action order")
    # G/T entries are bounded by 15623. All subsequent arithmetic uses Python ints.
    residual = [[sum(int(gram[i, j]) * q[j][a] for j in range(62))
                 - 2**24 * int(target[i, a]) for a in range(27)] for i in range(62)]
    queries = h["queries_binary"]
    require(len(queries) == len(h["source_row_ids"]) == 256, "query count")
    decisions, logits = [], []
    for index, (row, source_id) in enumerate(zip(queries, h["source_row_ids"])):
        require(len(row) == 61 and all(type(v) is int and v in (0, 1) for v in row), "query")
        if source_id is not None:
            require(type(source_id) is int and 0 <= source_id < len(x), "row ID")
            require(row == x[source_id, :61].tolist(), "source query")
        z = row + [1]
        scores = [sum(z[j] * q[j][a] for j in range(62)) for a in range(27)]
        require(scores == h["expected_logits_q24"][index], "integer score mismatch")
        winner = max(range(27), key=lambda a: scores[a])
        require(winner == h["expected_first_argmax"][index], "first-index mismatch")
        failures = []
        for other in range(27):
            if other == winner:
                continue
            gap = scores[winner] - scores[other]
            bound = sum(z) * sum((r[winner] - r[other])**2 for r in residual)
            valid = (bound == 0 and winner < other) if gap == 0 else gap**2 * 16**2 > bound
            if not valid:
                failures.append(other)
        decisions.append(dict(query_index=index, winner=winner, ridge_certified=not failures,
                              unresolved_competitors=failures))
        logits.append(scores)
    lo = [q[-1][a] + sum(min(0, r[a]) for r in q[:-1]) for a in range(27)]
    hi = [q[-1][a] + sum(max(0, r[a]) for r in q[:-1]) for a in range(27)]
    require(lo == h["all_binary_box_low"] and hi == h["all_binary_box_high"], "box extrema")
    require(min(lo) >= -8 * 2**24 and max(hi) <= 8 * 2**24, "native range")
    result = dict(handoff_sha256=sha(handoff_path), data_sha256=sha(data_path),
                  queries=256, integer_logits=256*27, decisions=decisions,
                  ridge_certified=sum(d["ridge_certified"] for d in decisions),
                  all_binary_inputs_within_native_range=True, native_receipts_checked=False,
                  scope="fixed full-training readout; no generalization or useful-work claim")
    return h, logits, result


def native_check(handoff, logits, profile_path, receipts_path):
    profile = json.loads(profile_path.read_bytes())
    receipts = [json.loads(line) for line in receipts_path.read_text().splitlines()]
    q = handoff["weights_q24"]
    require(profile["weights_q24"] == [list(col) for col in zip(*q[:-1])]
            and profile["bias_q24"] == q[-1], "native coefficient binding")
    require(profile["action_ids"] == [f"class-{a}" for a in handoff["action_order"]],
            "native ordered action identities")
    require(len(profile["cases"]) == len(receipts) == len(logits), "native query count")
    head_digests = None
    for row, scores, case, receipt in zip(handoff["queries_binary"], logits, profile["cases"], receipts):
        require(case["features_q24"] == [v * 2**24 for v in row], "native feature binding")
        require(receipt["request_id"] == case["request_id"] and receipt["status"] == "exact",
                "native receipt identity/status")
        require(receipt["global_logits_q24"] == scores, "native integer score identity")
        blocks = receipt["blocks"]
        require([len(b["logits_q24"]) for b in blocks] == [16, 11]
                and [v for b in blocks for v in b["logits_q24"]] == scores, "block partition")
        digests = [b["head_digest"] for b in blocks]
        if head_digests is None:
            head_digests = digests
        require(digests == head_digests and all(not b["abstain"] for b in blocks),
                "fixed head identity/abstention")
        winner = max(range(27), key=lambda a: scores[a])
        require(receipt["global_winner_index"] == winner
                and receipt["global_winner_id"] == profile["action_ids"][winner], "global winner")
    return dict(native_receipts_checked=True, native_profile_sha256=sha(profile_path),
                native_receipts_sha256=sha(receipts_path), head_digests=head_digests)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--native-profile", type=Path)
    parser.add_argument("--native-receipts", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    handoff, logits, result = check(args.handoff, args.data)
    require((args.native_profile is None) == (args.native_receipts is None),
            "both native artifacts required")
    if args.native_profile is not None:
        result.update(native_check(handoff, logits, args.native_profile, args.native_receipts))
    result["verifier_sha256"] = sha(Path(__file__))
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "decisions"}))


if __name__ == "__main__":
    main()
