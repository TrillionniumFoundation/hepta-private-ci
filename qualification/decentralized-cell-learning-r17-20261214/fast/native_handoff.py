"""Export one fixed, originally quantized Q24 snapshot for the Rust bridge."""
import argparse
import hashlib
import json
import os
from pathlib import Path

for key in ("BLIS_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
import numpy as np

from references import DATA_SHA, PINNED, digest, load_references

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=HERE / "inputs/cases.npz")
    parser.add_argument("--r16", type=Path, default=HERE / "inherited")
    parser.add_argument("--r15", type=Path, default=HERE / "inherited/r15_replay.py")
    parser.add_argument("--output", type=Path, default=HERE / "native_handoff.json")
    args = parser.parse_args()
    guard, _, xi, labels, baseline, provenance = load_references(args.r16, args.data, args.r15)
    gram = 16 * np.eye(62, dtype=np.int64) + xi.T @ xi
    rhs = xi.T @ np.eye(27, dtype=np.int64)[labels]
    weights = baseline["solve"](gram.astype(np.float64), rhs.astype(np.float64))
    numerators, denominator = guard.transcribe_weights(weights, "q24_exact")
    q = numerators.astype(np.int64)
    query_ids = np.random.default_rng(17015).choice(len(xi), 254, replace=False)
    queries = np.vstack((xi[query_ids, :61], np.zeros((1, 61), dtype=np.int64),
                         np.ones((1, 61), dtype=np.int64)))
    logits = np.column_stack((queries, np.ones(len(queries), dtype=np.int64))) @ q
    low = q[-1] + np.minimum(q[:-1], 0).sum(axis=0)
    high = q[-1] + np.maximum(q[:-1], 0).sum(axis=0)
    cap = 8 * denominator
    admissible = np.all(np.abs(logits) <= cap, axis=1)
    array_sha = lambda array: hashlib.sha256(np.asarray(array, dtype="<i8").tobytes()).hexdigest()
    payload = dict(
        schema="hepta-r17-pinned-q24-native-handoff-v1",
        source_commit="4740b5d39213ee9e807586de92b5119c446a5e18", data_sha256=DATA_SHA,
        ridge=16, profile="q24_exact", denominator=denominator,
        training=dict(count=len(xi), sorted_id_range=[0, len(xi) - 1],
                      sample_id_encoding="uint64 little endian, sorted ascending",
                      sample_ids_sha256=hashlib.sha256(np.arange(len(xi), dtype="<u8").tobytes()).hexdigest(),
                      gram_i64le_sha256=array_sha(gram), rhs_i64le_sha256=array_sha(rhs)),
        feature_order=list(range(61)), bias="last coefficient row; implicit input 1",
        action_order=list(range(27)), proposed_action_blocks=[list(range(16)), list(range(16, 27))],
        weights_shape=list(q.shape), weights_q24=q.tolist(),
        query_selection="254 distinct source rows, NumPy PCG64 seed17015; then zero and one corners",
        source_row_ids=query_ids.tolist() + [None, None], queries_binary=queries.tolist(),
        expected_logits_q24=logits.tolist(), expected_first_argmax=logits.argmax(axis=1).tolist(),
        native_output_cap=cap, native_output_admissible=admissible.tolist(),
        observed_max_abs_logit=int(np.abs(logits).max()),
        all_binary_box_low=low.tolist(), all_binary_box_high=high.tolist(),
        entire_binary_box_within_native_cap=bool(np.all(low >= -cap) and np.all(high <= cap)),
        original_quantizer_sha256=PINNED["residual_guard.py"], source_restoration=provenance,
        producer_sha256=digest(__file__), scope="fixed readout equivalence; no model quality claim")
    args.output.write_text(json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n")
    print(json.dumps(dict(output=str(args.output), sha256=digest(args.output), queries=len(queries),
                          max_abs_weight=int(np.abs(q).max()), max_abs_logit=payload["observed_max_abs_logit"],
                          native_rejections=int((~admissible).sum()),
                          entire_binary_box_within_native_cap=payload["entire_binary_box_within_native_cap"])))


if __name__ == "__main__":
    main()
