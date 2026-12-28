"""Exact fixed-snapshot counts for shared residual norms; no network timing."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

for key in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

HERE = Path(__file__).resolve().parent
FAST_MANIFEST = "aef4124d487bc436b051826ed039d9c39418b7401e8bf15a278b6e78363e1145"
HANDOFF_SHA = "5914f4f4d11c019ca14b2c063eed4b3274371bfd0e13b57e97f346ffe9a3dbac"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def pair_flags(gap, h, ua, ub, difference_sq, first, other, ridge):
    z = gap * gap * ridge * ridge
    total = h * (ua + ub)
    k = z - total
    rhs = 4 * h * h * ua * ub
    if gap == 0:
        exact = h * difference_sq == 0 and first < other
        coarse = total == 0 and first < other
        triangle = coarse
    elif gap < 0:
        exact = coarse = triangle = False
    else:
        exact = z > h * difference_sq
        coarse = z > 2 * total
        triangle = k > 0 and k * k > rhs
    flags = dict(exact=exact, two_norm=coarse, triangle=triangle)
    if coarse and not triangle or triangle and not exact:
        raise AssertionError("bound inclusion violated")
    equalities = dict(exact_strict=gap > 0 and z == h * difference_sq,
                      two_norm_strict=gap > 0 and z == 2 * total,
                      triangle_k_zero=gap > 0 and k == 0,
                      triangle_squared=gap > 0 and k > 0 and k * k == rhs)
    bits = dict(gap_squared_ridge_squared=z.bit_length(), two_norm_rhs=(2 * total).bit_length(),
                triangle_positive_k=k.bit_length() if k > 0 else 0,
                triangle_squared_lhs=(k * k).bit_length() if k > 0 else 0,
                triangle_squared_rhs=rhs.bit_length())
    return flags, equalities, bits


def boundary_probes(guard, np):
    fixtures = [
        ("strict_equality", 2, 1, [1], [-1], 0, 1, dict(exact=False, two_norm=False, triangle=False)),
        ("strictly_above", 3, 1, [1], [-1], 0, 1, dict(exact=True, two_norm=True, triangle=True)),
        ("triangle_improves", 4, 1, [3], [0], 0, 1, dict(exact=True, two_norm=False, triangle=True)),
        ("direction_information_matters", 3, 1, [3], [1], 0, 1, dict(exact=True, two_norm=False, triangle=False)),
        ("triangle_equal_refuses", 4, 1, [3], [1], 0, 1, dict(exact=True, two_norm=False, triangle=False)),
        ("equal_nonzero_residual_first", 0, 1, [5], [5], 0, 1, dict(exact=True, two_norm=False, triangle=False)),
        ("equal_nonzero_residual_later", 0, 1, [5], [5], 1, 0, dict(exact=False, two_norm=False, triangle=False)),
        ("zero_query_first", 0, 0, [5], [2], 0, 1, dict(exact=True, two_norm=True, triangle=True)),
        ("negative_gap_refuses", -1, 1, [0], [0], 0, 1, dict(exact=False, two_norm=False, triangle=False)),
    ]
    results = []
    for name, gap, h, ra, rb, first, other, expected in fixtures:
        ua, ub = sum(v * v for v in ra), sum(v * v for v in rb)
        difference = sum((a - b) ** 2 for a, b in zip(ra, rb))
        flags, equalities, _ = pair_flags(gap, h, ua, ub, difference, first, other, 1)
        if flags != expected:
            raise AssertionError((name, flags, expected))
        results.append(dict(name=name, result=flags, equalities=equalities))
    empty = guard.IntegerRidgeState(1, 2, 1)
    zero = empty.witness(np.asarray([[0., 1.]]), "q24_exact").decide(np.asarray([[1]], dtype=np.uint8))[0]
    if zero.action != 0 or zero.proposed != 1 or empty.moments()[1].any():
        raise AssertionError("verified zero-RHS override changed")
    results.append(dict(name="verified_zero_rhs", exact_action=zero.action, proposed=zero.proposed,
                        norm_routes_action=0, reason="all routes override only from verified zero RHS"))
    return results


def main():
    if not __debug__:
        raise RuntimeError("verification must not run under Python -O")
    sibling = HERE.parent / "fast"
    if not sibling.exists():
        sibling = HERE.parent / "r17_fast"
    parser = argparse.ArgumentParser()
    parser.add_argument("--fast", type=Path, default=sibling)
    parser.add_argument("--handoff", type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "results")
    args = parser.parse_args()
    args.handoff = args.handoff or args.fast / "native_handoff.json"
    args.output.mkdir(parents=True, exist_ok=True)
    if sha((args.fast / "FROZEN_IMPLEMENTATION.json").read_bytes()) != FAST_MANIFEST:
        raise ValueError("frozen fast manifest differs")
    manifest = json.loads((args.fast / "FROZEN_IMPLEMENTATION.json").read_text())["files"]
    for name in ["PROTOCOL.md", "BACKEND_CLARIFICATION.md", "fast_guard.py", "fast_blas.py",
                 "test_fast.py", "references.py", "run.py"]:
        if sha((args.fast / name).read_bytes()) != manifest[name]:
            raise ValueError("frozen source differs: " + name)
    raw_handoff = args.handoff.read_bytes()
    if sha(raw_handoff) != HANDOFF_SHA:
        raise ValueError("fixed native handoff differs")
    handoff = json.loads(raw_handoff)
    sys.path.insert(0, str(args.fast))
    from references import import_checked, load_references
    old_runner = import_checked("r17_norm_frozen_runner", args.fast / "run.py")
    data, inherited, canonical_source, _ = old_runner.defaults()
    guard, _, xi, labels, _, restoration = load_references(inherited, data, canonical_source)
    import numpy as np
    profiles = boundary_probes(guard, np)
    q = np.asarray(handoff["weights_q24"], dtype=np.int64)
    if (q.shape != (62, 27) or handoff["ridge"] != 16 or handoff["denominator"] != 2**24
            or handoff["feature_order"] != list(range(61)) or handoff["action_order"] != list(range(27))
            or handoff["proposed_action_blocks"] != [list(range(16)), list(range(16, 27))]):
        raise ValueError("unexpected native profile")
    D, ridge = 2**24, 16
    state = guard.IntegerRidgeState(62, 27, ridge)
    state.add(range(len(xi)), xi, labels)
    gram, rhs = state.moments()
    i64bytes = lambda array: np.asarray(array, dtype="<i8").tobytes(order="C")
    hashes = dict(gram=sha(i64bytes(gram)), rhs=sha(i64bytes(rhs)), q=sha(i64bytes(q)))
    ids_hash = sha(np.arange(len(xi), dtype="<u8").tobytes())
    if (hashes["gram"] != handoff["training"]["gram_i64le_sha256"]
            or hashes["rhs"] != handoff["training"]["rhs_i64le_sha256"]
            or ids_hash != handoff["training"]["sample_ids_sha256"]
            or handoff["training"]["count"] != len(xi)):
        raise ValueError("training state binding differs")
    # This power-of-two conversion exactly re-expresses the fixed Q24 candidate;
    # no model fit or approximate solve is performed by this program.
    witness = state.witness(q.astype(np.float64) / D, "q24_exact")
    if witness.numerators.tolist() != q.tolist():
        raise AssertionError("fixed Q24 candidate changed")
    residual = witness.residual.tolist()
    norms = [sum(int(row[j]) ** 2 for row in residual) for j in range(27)]
    if any(not 0 <= value < 2**117 for value in norms):
        raise AssertionError("norm outside proved admitted profile")
    differences = [[sum((int(row[a]) - int(row[b])) ** 2 for row in residual)
                    for b in range(27)] for a in range(27)]
    query_features = np.asarray(handoff["queries_binary"], dtype=np.int64)
    if query_features.shape != (256, 61) or not np.all((query_features == 0) | (query_features == 1)):
        raise ValueError("fixed query profile differs")
    queries = np.column_stack((query_features, np.ones(256, dtype=np.int64)))
    scores = witness.scores(queries).tolist()
    if scores != handoff["expected_logits_q24"]:
        raise AssertionError("native integer logits differ")
    original = witness.decide(queries)
    schema = dict(feature_order=handoff["feature_order"], implicit_last_bias=1,
                  candidate_layout="input-plus-bias rows, global-action columns", query_values="unscaled binary units",
                  action_order=handoff["action_order"])
    binding = dict(dataset_sha256=handoff["data_sha256"], training_sample_ids_sha256=ids_hash,
                   gram_i64le_sha256=hashes["gram"], rhs_i64le_sha256=hashes["rhs"],
                   q_i64le_sha256=hashes["q"], feature_schema_sha256=sha(canonical(schema)),
                   ridge=ridge, denominator=D, shape=[62, 27], source_handoff_sha256=HANDOFF_SHA)
    snapshot = sha(canonical(binding))
    norm_bytes = b"".join(value.to_bytes(16, "little", signed=False) for value in norms)
    (args.output / "norms_u128le.bin").write_bytes(norm_bytes)
    heads = []
    for offset, actions in [(0, list(range(16))), (16, list(range(16, 27)))]:
        block = norm_bytes[16 * offset:16 * (offset + len(actions))]
        heads.append(dict(actions=actions, snapshot_sha256=snapshot,
                          gram_i64le_sha256=hashes["gram"], rhs_block_i64le_sha256=sha(i64bytes(rhs[:, actions])),
                          q_block_i64le_sha256=sha(i64bytes(q[:, actions])),
                          feature_schema_sha256=binding["feature_schema_sha256"], ridge=ridge, denominator=D,
                          norm_codec="uint128-le, 16 bytes per action", norm_offset=16 * offset,
                          norm_bytes=len(block), norm_sha256=sha(block),
                          verification="locally recomputed from all pinned samples; not an untrusted worker claim"))
    per_query = []
    equality_counts = dict(exact_strict=0, two_norm_strict=0, triangle_k_zero=0, triangle_squared=0)
    max_bits = {}
    zero_rhs = not rhs.any()
    for index, (x, values) in enumerate(zip(queries, scores)):
        first = max(range(27), key=lambda action: int(values[action]))
        if first != handoff["expected_first_argmax"][index] or first != original[index].proposed:
            raise AssertionError("first-index argmax differs")
        h = int(x.sum())
        blockers = dict(exact=[], two_norm=[], triangle=[])
        row_equalities = {key: [] for key in equality_counts}
        for other in range(27):
            if other == first:
                continue
            gap = int(values[first]) - int(values[other])
            flags, equalities, bits = pair_flags(gap, h, norms[first], norms[other],
                                                 differences[first][other], first, other, ridge)
            for name, accepted in flags.items():
                if not accepted:
                    blockers[name].append(other)
            for key, equal in equalities.items():
                if equal:
                    equality_counts[key] += 1
                    row_equalities[key].append(other)
            for key, value in bits.items():
                max_bits[key] = max(max_bits.get(key, 0), value)
        accepted = {key: bool(zero_rhs) or not blocked for key, blocked in blockers.items()}
        action = (0 if zero_rhs else first) if accepted["exact"] else None
        if action != original[index].action:
            raise AssertionError("reconstructed exact certificate differs")
        input_hash = sha(i64bytes(x))
        per_query.append(dict(index=index, source_row=handoff["source_row_ids"][index], proposed=first,
                              exact_action=action, accepted=accepted, blockers=blockers,
                              strict_equalities=row_equalities, squared_query_norm=h,
                              input_i64le_sha256=input_hash,
                              query_binding_sha256=sha(canonical(dict(snapshot=snapshot, input=input_hash, index=index)))))
    accepted_indices = {name: [row["index"] for row in per_query if row["accepted"][name]]
                        for name in ["exact", "two_norm", "triangle"]}
    for row in per_query:
        flags = row["accepted"]
        if flags["two_norm"] and not flags["triangle"] or flags["triangle"] and not flags["exact"]:
            raise AssertionError("complete-query inclusion violated")
    summary = dict(queries=256, competitors_per_query=26, exact_accept=len(accepted_indices["exact"]),
                   two_norm_accept=len(accepted_indices["two_norm"]), triangle_accept=len(accepted_indices["triangle"]),
                   exact_refusals=256 - len(accepted_indices["exact"]),
                   triangle_additions_over_two_norm=len(accepted_indices["triangle"]) - len(accepted_indices["two_norm"]),
                   exact_fallback_after_triangle=len(accepted_indices["exact"]) - len(accepted_indices["triangle"]),
                   hybrid_accept=len(accepted_indices["exact"]), native_logit_disagreements=0,
                   original_exact_decision_disagreements=0, zero_rhs_queries=256 if zero_rhs else 0,
                   zero_squared_query_norms=sum(row["squared_query_norm"] == 0 for row in per_query),
                   strict_equality_counts=equality_counts, maximum_intermediate_bit_lengths=max_bits,
                   raw_residual_i64_bytes=62 * 27 * 8, raw_norm_u128_bytes=len(norm_bytes),
                   raw_payload_ratio=(62 * 27 * 8) / len(norm_bytes))
    output = dict(schema="hepta-r17-fixed-norm-bridge-v1", protocol_sha256=sha((HERE / "PROTOCOL.md").read_bytes()),
                  producer_sha256=sha(Path(__file__).read_bytes()), python=platform.python_version(),
                  source_restoration=restoration, snapshot_binding=binding, snapshot_sha256=snapshot,
                  feature_schema=schema, heads=heads, norms_decimal=[str(value) for value in norms],
                  norm_difference_squared_decimal=[[str(value) for value in row] for row in differences],
                  residual_i64le_sha256=sha(i64bytes(np.asarray(residual, dtype=np.int64))),
                  norm_payload_sha256=sha(norm_bytes), summary=summary, accepted_query_indices=accepted_indices,
                  boundary_probes=profiles, queries=per_query,
                  scope="fixed in-sample/native snapshot count; no network timing or untrusted cross-cell proof",
                  untrusted_cross_cell_verification_closed=False)
    (args.output / "results.json").write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps(dict(snapshot_sha256=snapshot, summary=summary), sort_keys=True))


if __name__ == "__main__":
    main()
