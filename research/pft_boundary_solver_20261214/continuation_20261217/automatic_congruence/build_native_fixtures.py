"""Build reproducible native row-oracle inputs from archived Pythia activations.

This replays existing numerical arrays. It performs no new model forward pass,
does not measure task quality or decentralized speed, and does not authenticate
the original model or rows. The native executable independently checks each
integer PSD witness and compares its complete solution with row-built moments.
"""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct

import numpy as np

from automatic_congruence import construct, native_exact_witness, verify_congruence

Q = 1 << 24
ARCHIVE_SHA256 = "7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82"
PROFILE = "hepta.head-exact-psd.row-oracle.research.v1"


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def digest(value):
    return sha256(encoded(value)).hexdigest()


def save_new(path, value):
    raw = encoded(value)
    with path.open("xb") as file:
        file.write(raw)
    return sha256(raw).hexdigest()


def u64(value):
    return struct.pack(">Q", value)


def i64(value):
    return struct.pack(">q", value)


def name(value):
    raw = value.encode()
    return u64(len(raw)) + raw


def vector(values):
    return u64(len(values)) + b"".join(i64(x) for x in values)


def head_digest(head):
    raw = (b"hepta.neuron.cell-head.v1" + name(head["cell_id"])
           + u64(head["generation"]) + bytes.fromhex(head["encoder_digest"])
           + u64(head["input_width"]) + u64(head["action_width"])
           + i64(head["abstain_threshold_q24"])
           + vector(head["weights_q24"]) + vector(head["bias_q24"]))
    return sha256(raw).hexdigest()


def bindings(contract, prior, regularization):
    width = contract["feature_width"]
    actions = contract["action_ids"]
    objective = sha256(b"hepta.head-ridge.mean-square.proximal.bias-regularized.v1\0"
                       + struct.pack(">I", regularization)).hexdigest()
    raw = (b"hepta.head-ridge.prior.q24.v1\0" + name(prior["cell_id"])
           + bytes.fromhex(contract["encoder_digest"]) + u64(contract["generation"])
           + u64(width) + u64(len(actions)))
    for index, action in sorted(enumerate(actions), key=lambda item: item[1]):
        raw += name(action)
        raw += b"".join(i64(x) for x in prior["weights_q24"][index * width:(index + 1) * width])
        raw += i64(prior["bias_q24"][index])
    raw += b"".join(i64(x) for x in prior["weights_q24"][len(actions) * width:])
    raw += b"".join(i64(x) for x in prior["bias_q24"][len(actions):])
    raw += i64(prior["abstain_threshold_q24"])
    prior_digest = sha256(raw).hexdigest()
    pins = [contract[k] for k in ("encoder_digest", "feature_schema_digest",
                                  "normalization_digest", "target_units_digest")]
    pins += [objective, prior_digest]
    raw = b"hepta.head-learning.q24.unit-weight.bias-one.v1\0"
    raw += b"".join(bytes.fromhex(pin) for pin in pins)
    raw += u64(contract["generation"]) + u64(width) + u64(len(actions))
    raw += b"".join(name(action) for action in actions)
    return sha256(raw).hexdigest(), objective, prior_digest


def proposed_candidate(contract, prior, gram, rhs, sample_count):
    """Independent binary64 proposal; native exact residual is the acceptance gate."""
    width = contract["feature_width"]
    ridge = sample_count * Q * Q
    hessian = [[int(x) + (ridge if i == j else 0) for j, x in enumerate(row)]
               for i, row in enumerate(gram)]
    result = np.linalg.solve(np.asarray(hessian, dtype=np.float64),
                             np.asarray([Q * int(x) for x in rhs], dtype=np.float64))
    words = [int(np.floor(x + .5) if x >= 0 else np.ceil(x - .5)) for x in result]
    candidate = {"cell_id": prior["cell_id"], "generation": contract["generation"],
                 "encoder_digest": contract["encoder_digest"], "input_width": width,
                 "action_width": 1, "weights_q24": words[:width] + [0] * (2 * width),
                 "bias_q24": [words[-1], 0, Q // 4],
                 "abstain_threshold_q24": prior["abstain_threshold_q24"]}
    candidate["head_digest"] = head_digest(candidate)
    return candidate


def build(npz_path, frozen_directory, output, reconstruct_diagnostics=False):
    archive_hash = sha256(npz_path.read_bytes()).hexdigest()
    if archive_hash != ARCHIVE_SHA256:
        raise ValueError("unexpected archived activation bytes")
    output.mkdir(parents=True, exist_ok=False)
    with np.load(npz_path, allow_pickle=False) as archive:
        hidden = archive["hidden"]
        gaps = archive["gaps"]
        if hidden.shape != (244, 512) or hidden.dtype != np.float32:
            raise ValueError("unexpected archived hidden array")
        targets = np.rint(gaps * (1 << 19)).astype(np.int64)
        observations = []
        width_one = None
        for width in (1, 4, 16, 32, 64):
            frozen_path = frozen_directory / f"width_{width}.json"
            frozen_bytes = None if reconstruct_diagnostics else frozen_path.read_bytes()
            frozen = None if frozen_bytes is None else json.loads(frozen_bytes)
            features = np.rint(hidden[:, :width].astype(np.float64) * (1 << 17)).astype(np.int64)
            augmented = np.column_stack((features, np.full(244, Q))).astype(object)
            gram = (augmented.T @ augmented).tolist()
            rhs = (augmented.T @ targets.astype(object)).tolist()
            if frozen is None:
                frozen = {"feature_width": width, "gram_q48": gram, "rhs_q48": rhs,
                          "sample_count": 244, "witness": construct(gram)}
                frozen_bytes = encoded(frozen)
                save_new(output / f"pythia_width_{width}.reconstructed_diagnosis.json", frozen)
            if gram != frozen["gram_q48"] or rhs != frozen["rhs_q48"] or frozen["sample_count"] != 244:
                raise ValueError("archived rows disagree with the frozen exact moments")
            witness = frozen["witness"]
            if verify_congruence(gram, witness["transform"]) != witness["transformed_diagonal"]:
                raise ValueError("frozen congruence mismatch")
            semantics = {
                "source_npz_sha256": archive_hash,
                "encoder": "frozen archived numerical feature reader; no model-checkpoint authentication claim",
                "selected_hidden_columns": list(range(width)),
                "feature_quantization": "float32 hidden promoted to float64; multiply 2^17; ties-to-even integer Q24",
                "target_quantization": "archived float64 gaps multiply 2^19; ties-to-even integer Q24",
                "sample_count": 244,
                "new_model_forward": False,
                "task_quality_measured": False,
                "physical_decentralization_measured": False,
                "diagnosis_sha256": sha256(frozen_bytes).hexdigest(),
                "diagnosis_reconstructed_from_archive": reconstruct_diagnostics,
            }
            contract = {
                "encoder_digest": digest({"archive": archive_hash, "reader": "frozen-array-v1"}),
                "feature_schema_digest": digest({"hidden_columns": list(range(width)), "bias": "Q24-one"}),
                "normalization_digest": digest({"features": semantics["feature_quantization"]}),
                "target_units_digest": digest({"targets": semantics["target_quantization"]}),
                "generation": 1, "feature_width": width, "action_ids": ["gap-readout"],
            }
            head = {"cell_id": "pythia-archive-gap-readout", "generation": 1,
                    "encoder_digest": contract["encoder_digest"], "input_width": width,
                    "action_width": 1, "weights_q24": [0] * (3 * width),
                    "bias_q24": [0, 0, Q // 4], "abstain_threshold_q24": Q // 2}
            prior = {key: head[key] for key in ("cell_id", "weights_q24", "bias_q24", "abstain_threshold_q24")}
            prior["head_digest"] = head_digest(head)
            contract_pin, objective_pin, prior_pin = bindings(contract, prior, Q)
            rows = [{"sample_id": digest({"archive": archive_hash, "row": i}),
                     "features_q24": [int(x) for x in features[i]], "targets_q24": [int(targets[i])]}
                    for i in range(244)]
            shard = {"sample_ids": [row["sample_id"] for row in rows],
                     "gram_q48_decimal": [str(x) for row in gram for x in row],
                     "rhs_q48_decimal": [str(x) for x in rhs],
                     "contract_digest": contract_pin, "source_head_digest": prior["head_digest"],
                     "exact_psd": native_exact_witness(witness)}
            stem = f"pythia_width_{width}"
            proposal = proposed_candidate(contract, prior, gram, rhs, 244)
            candidate_sha = save_new(output / f"{stem}.expected_candidate.json", proposal)
            common_sha = save_new(output / f"{stem}.provenance.json", semantics)
            packet_sha = save_new(output / f"{stem}.shard.json", shard)
            request = {"profile": PROFILE,
                       "provenance": {"common_sha256": common_sha, "packet_sha256": [packet_sha],
                                      "canonical_candidate_sha256": candidate_sha},
                       "contract": contract, "prior": prior,
                       "config": {"regularization_q24": Q,
                                  "maximum_delta_squared_q48_decimal": str((1 << 128) - 1),
                                  "maximum_per_action_error_q24": 4096},
                       "shards": [shard], "central_rows": rows}
            input_sha = save_new(output / f"{stem}.json", request)
            all_words = shard["exact_psd"]["transform"] + shard["exact_psd"]["diagonal"]
            witness_bytes = sum(5 + 4 * len(word["words_le"]) for word in all_words)
            moment_bytes = 16 * ((width + 1) ** 2 + width + 1)
            row_bytes = 244 * 8 * (width + 1)
            costs = {
                "raw_rows_i64_numeric_bytes": row_bytes,
                "moments_i128_numeric_bytes": moment_bytes,
                "canonical_witness_bytes": witness_bytes,
                "sample_id_digest_bytes_each_path": 244 * 32,
                "stats_plus_witness_numeric_ratio_to_rows": (moment_bytes + witness_bytes) / row_bytes,
                "numeric_break_even_sample_count": (moment_bytes + witness_bytes + 8 * (width + 1) - 1) // (8 * (width + 1)),
                "shard_json_wire_bytes": len(encoded(shard)),
                "central_rows_json_bytes": len(encoded(rows)),
                "complete_row_oracle_request_json_bytes": len(encoded(request)),
                "counting_scope": "canonical signed-word representation is one sign byte, u32 word count, 4 bytes per limb; numeric moments use i128 and rows i64; shared schema/framing excluded; sample IDs common to both paths; no network timing measured",
            }
            observations.append({"file": f"{stem}.json", "sha256": input_sha, "expected_exit": 0,
                                 "expected_candidate": f"{stem}.expected_candidate.json",
                                 "expected_candidate_sha256": candidate_sha,
                                 "contract_digest": contract_pin, "objective_digest": objective_pin,
                                 "prior_digest": prior_pin, "communication_costs": costs,
                                 "maximum_transform_bits": max(abs(x).bit_length() for row in witness["transform"] for x in row),
                                 "maximum_diagonal_bits": max(x.bit_length() for x in witness["transformed_diagonal"])})
            if width == 1:
                width_one = request
        mutations = [
            ("tampered_diagonal", lambda r: r["shards"][0]["exact_psd"]["diagonal"][0]["words_le"].__setitem__(0,
                r["shards"][0]["exact_psd"]["diagonal"][0]["words_le"][0] ^ 1)),
            ("stale_source_head", lambda r: r["shards"][0].__setitem__("source_head_digest", "01" * 32)),
            ("duplicate_sample", lambda r: r["shards"][0]["sample_ids"].__setitem__(1, r["shards"][0]["sample_ids"][0])),
            ("different_row_oracle", lambda r: r["central_rows"][0]["features_q24"].__setitem__(0,
                r["central_rows"][0]["features_q24"][0] + 1)),
            ("legacy_profile_new_witness", lambda r: r.__setitem__("profile", "hepta.head-psd-sum.row-oracle.research.v1")),
            ("noncanonical_integer", lambda r: r["shards"][0]["exact_psd"]["transform"][0]["words_le"].append(0)),
        ]
        for label, mutate in mutations:
            request = deepcopy(width_one)
            mutate(request)
            filename = f"reject_{label}.json"
            observations.append({"file": filename, "sha256": save_new(output / filename, request),
                                 "expected_exit": 1, "purpose": label})
    manifest = {"schema": "hepta.pft.exact-psd-native-inputs.v2", "source_npz_sha256": archive_hash,
                "builder_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
                "new_model_forward": False, "native_execution_observed": False,
                "diagnoses_reconstructed_from_archive": reconstruct_diagnostics,
                "inputs": observations}
    manifest_sha = save_new(output / "INPUT_MANIFEST.json", manifest)
    print(json.dumps({"directory": str(output), "input_count": len(observations), "manifest_sha256": manifest_sha}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("npz", type=Path)
    parser.add_argument("frozen_directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reconstruct-diagnostics", action="store_true",
                        help="reconstruct witnesses directly from the pinned archive; frozen_directory is ignored")
    arguments = parser.parse_args()
    build(arguments.npz, arguments.frozen_directory, arguments.output, arguments.reconstruct_diagnostics)
