"""Complete native media/target/interval readback; no neural recomputation."""

from fractions import Fraction as F
import gzip
import json

import numpy as np

from common import read, require, sha, verify_inventory
from plan import case_from_primitives, hypotheses, original_models


def observation(directory, frozen, table):
    from proper_joint_data_v1.contract import array_key, array_sha
    from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
    from proper_joint_data_v1.kernel_intervals import pair_record
    from proper_kernel import Interval, proper_student_term
    inventory_sha = verify_inventory(directory)
    issued, result = read(directory / "ISSUED.json"), read(directory / "OBSERVATION.json")
    require(issued == case_from_primitives(issued["freeze_sha256"], issued["block_index"], issued["mask"],
                issued["input_seed"], issued["target_seeds"], issued["particles"]), "The original issued case changed")
    require(result["status"] == "complete_twenty_path_native_risk_block"
            and result["case_id"] == issued["case_id"] and result["block_index"] == issued["block_index"]
            and result["source_pins"] == frozen["source_pins"]
            and result["population_sha256"] == frozen["population_sha256"]
            and result["objective_sha256"] == frozen["objective_sha256"]
            and result["model_sha256"] == {n: v["model_sha256"] for n, v in frozen["models"].items()},
            "A complete native observation belongs to another model, population or objective")
    public, provenance = table.public(issued["mask"], issued["input_seed"])
    with np.load(directory / "PUBLIC.npz", allow_pickle=False) as archive:
        saved_public = {name: archive[name] for name in archive.files}
    require(array_key(public) == array_key(saved_public) and array_sha(public) == result["public_sha256"]
            and read(directory / "INPUT.json") == provenance, "The original sampled public law or bytes changed")
    terms = read(directory / "MODEL_STUDENT_TERMS.json")
    require(sha(directory / "MODEL_STUDENT_TERMS.json") == result["student_terms_sha256"]
            and set(terms) == {row["endpoint"] for row in original_models()["models"]},
            "The complete five model student terms changed")
    students, objects, names = {}, {}, {}
    for original in original_models()["models"]:
        name = original["endpoint"]
        term = terms[name]
        require(term["model_sha256"] == original["model_sha256"] and len(term["paths"]) == 4,
                "The original model or independent particle population changed")
        students[name] = []
        for i, path_receipt in enumerate(term["paths"]):
            path_root = directory / name / f"particle-{i:02d}"
            path = read(path_root / "PATH.json")
            require(path_receipt["particle"] == i and path_receipt["status"] == path["status"] == "delivered"
                    and path["particle"] == issued["particles"][i]
                    and sha(path_root / "PATH.json") == path_receipt["path_sha256"]
                    and len(path["core_transitions"]) == 3
                    and path["service_account"]["phase"] == "delivered"
                    and path["service_account"]["spent_service_credits"] == path_receipt["service_credits"] == 185
                    and path["service_account"]["remaining_service_credits"] == 5,
                    "The original complete physical path, innovation or hard service budget changed")
            observed, media_sha = read_observation(path_root / "media")
            digest = array_sha(observed)
            require(media_sha == path["media_sha256"] == path_receipt["media_sha256"]
                    and digest == path["observation_sha256"] == path_receipt["observation_sha256"],
                    "Actual native media bytes or decoded arrays differ")
            students[name].append(observed)
            objects[digest] = observed
            names.setdefault(digest, []).append(f"{name}/particle-{i:02d}")
    targets, weights, _, target_receipt = table.full_targets(public, issued["mask"], issued["target_seeds"], terms["ancestor"]["paths"])
    require(read(directory / "TARGETS.json") == target_receipt
            and sha(directory / "TARGETS.json") == result["target_receipt_sha256"],
            "The exact full original conditional rational Q changed")
    for i, value in enumerate(targets):
        digest = array_sha(value)
        objects[digest] = value
        names.setdefault(digest, []).append(f"target-{i:02d}")
    require(sha(directory / "NATIVE_KERNEL_INTERVALS.json.gz") == result["kernel_intervals_sha256"],
            "The original outward kernel interval record changed")
    with gzip.open(directory / "NATIVE_KERNEL_INTERVALS.json.gz", "rt") as handle:
        native = json.load(handle)
    require(native["observation_origins"] == names, "Kernel record origins do not bind the actual decoded media")
    cache = {}
    for row in native["records"]:
        key = tuple(row["pair_key"])
        require(len(key) == 2 and key == tuple(sorted(key)) and key not in cache
                and all(value in objects for value in key), "Unknown, duplicate or reordered native kernel pair")
        # Re-derive the entire original rational/Taylor enclosure directly from
        # decoded retained media, including its binary64 discrepancy check.
        actual = pair_record(objects[key[0]], objects[key[1]], ("image", "audio", "video", "text"))
        require(actual == row["record"], "A native kernel interval does not equal its original byte-derived arithmetic")
        cache[key] = Interval(F(*map(int, actual["lower"])), F(*map(int, actual["upper"])))
    used = set()

    def kernel(left, right):
        key = tuple(sorted((array_sha(left), array_sha(right))))
        require(key in cache, "Missing required native PP/full-Q interval")
        used.add(key)
        return cache[key]

    recomputed = {}
    for name, values in students.items():
        interval, calls = proper_student_term(tuple(values), tuple(targets), tuple(weights), kernel)
        require(interval.json() == terms[name]["student_term"] and calls == terms[name]["logical_native_kernel_calls"]
                == 6 + 4 * len(weights), "Original native proper-risk aggregation differs")
        recomputed[name] = interval
    require(used == set(cache) and len(cache) == result["native_kernel_unique_evaluations"]
            and result["native_kernel_logical_evaluations"] == 5 * (6 + 4 * len(weights)),
            "Native interval computation population changed")
    paired = {}
    for h in hypotheses():
        difference = (recomputed[h["candidate"]] - recomputed[h["reference"]]).intersect(-3, 3)
        paired[h["hypothesis_id"]] = {"candidate": h["candidate"], "reference": h["reference"],
                                      "difference": difference.json(), "common_QQ_cancels": True}
    require(paired == result["hypotheses"] and result["complete_student_paths"] == 20
            and result["media_files"] == 80 and result["core_transitions"] == 60
            and result["actual_service_credits"] == 3700 and result["independent_statistical_blocks"] == 1
            and result["optimizer_updates"] == result["autograd_calls"] == 0
            and result["all_five_models_buffers_Adam_unchanged"], "A complete paired block denominator or difference changed")
    require(sha(directory / "OPERATIONS.jsonl") == result["operation_log_sha256"], "Original operation log changed")
    return result, {"inventory_sha256": inventory_sha, "native_media_readbacks": 80,
                    "native_interval_pairs_rederived": len(cache), "neural_paths_regenerated": 0}
