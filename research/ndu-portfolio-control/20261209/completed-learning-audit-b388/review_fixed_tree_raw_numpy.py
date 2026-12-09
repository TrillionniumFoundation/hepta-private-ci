"""Independent retained fixed-tree artifacts and72 complete gradients, no Torch."""

import argparse
from fractions import Fraction as F
import gzip
import hashlib
import itertools
import json
import math
from pathlib import Path
import re
import sys

import numpy as np


EXPECTED = "1aa8e565a4623e5865712cc423d1c2f89c7150f67ee359cdfb6a887b8778d179"
LABELS = ("raw", "subtree_baseline", "whole_tree_gaussian_cv")
PAIRS = ((0, 1), (0, 2), (1, 2))
MEDIA = {"image": "image.png", "audio": "audio.wav", "video": "video.apng", "text": "text.txt"}
TOTAL_FIELDS = ("raw_covariance_trace", "cv_covariance_trace", "paired_difference_covariance_trace",
                "raw_mean_squared_norm", "cv_mean_squared_norm", "paired_mean_difference_squared_norm")


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def seed(namespace, mask, purpose, address):
    encoded = json.dumps([namespace, mask, purpose, list(address)], separators=(",", ":")).encode()
    return int.from_bytes(hashlib.sha256(encoded).digest()[:8], "big") % 2**63


def array_digest(values):
    h = hashlib.sha256()
    for name, a in values.items():
        h.update(name.encode()); h.update(str(a.shape).encode()); h.update(a.tobytes(order="C"))
    return h.hexdigest()


def tree_value(tree, address=(), replacement=None):
    if replacement is not None and address == replacement[0]:
        return replacement[1]
    if len(address) == 3:
        return float(sum(map(F, tree["inverse_interval"])) / 2)
    z = sum(tree_value(child, (*address, i), replacement) for i, child in enumerate(tree["children"])) / len(tree["children"])
    return z / (1 + z/16)


def exact_root_interval(tree):
    if tree["depth"] == 3:
        return tuple(map(F, tree["inverse_interval"]))
    entries = [exact_root_interval(child) for child in tree["children"]]
    mean = tuple(sum(row[k] for row in entries) / len(entries) for k in (0, 1))
    return tuple(z / (1 + z/16) for z in mean)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, destination = args.original.resolve(), args.output.resolve()
    require(not destination.is_relative_to(root) and not root.is_relative_to(destination), "Review output overlaps immutable original")
    require(sha(root / "RESULTS.json") == EXPECTED, "Wrong original complete result")
    result, admission, plan = (read(root / name) for name in ("RESULTS.json", "ADMISSION.json", "PLAN.json"))
    require(result["source_pins"] == admission["source_pins"] and len(plan["cases"]) == len(result["completed"]) == 27,
            "Incomplete original case/source population")
    manifest = read(root / "ALL_FILES.json")
    physical = list(root.rglob("*"))
    require(not any(p.is_symlink() for p in physical)
            and {p.relative_to(root).as_posix() for p in physical if p.is_file()} == set(manifest["files"]) | {"ALL_FILES.json"},
            "Missing/extra/aliased original evidence")
    for name, row in manifest["files"].items():
        path = root / name
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "Changed original artifact: " + name)
    names = admission["parameter_order"]
    require(len(names) == len(set(names)) == 55 and result["optimizer_updates"] == result["clipping_calls"] == 0,
            "Wrong complete generator population or update state")
    original_files, by_mask = {}, {m: [] for m in (1, 8, 15)}
    scalar_comparisons = array_comparisons = gradient_count = scalar_count = text_count = media_count = core_count = 0
    maxima = {"scaled_array_difference": 0.0, "scaled_scalar_difference": 0.0,
              "recorded_direct_text_error": 0.0, "actual_centered_cv_text_error": 0.0,
              "actual_centered_raw_coefficient_identity_error": 0.0}
    case_reports, all_coordinates = [], []
    edges = [address for depth in range(1, 4) for address in itertools.product(*(range(n) for n in (8, 4, 4)[:depth]))]
    leaf_addresses = [a for a in edges if len(a) == 3]
    expected_factors = {"core/" + "/".join(map(str, a)): ("core_H", a) for a in edges}
    for a in leaf_addresses:
        expected_factors["media/" + "/".join(map(str, a))] = ("raw_media", a)
        expected_factors["text/" + "/".join(map(str, a))] = ("text", a)
    low, high = [F(0)]*3 + [F(1, 2)], [F(0)]*3 + [F(1)]
    for d in (2, 1, 0): low[d], high[d] = low[d+1]/(1+low[d+1]/16), high[d+1]/(1+high[d+1]/16)

    def bind(path):
        original_files[path.relative_to(root).as_posix()] = sha(path)

    def close(a, b, label):
        nonlocal scalar_comparisons, array_comparisons
        x, y = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
        require(x.shape == y.shape and np.isfinite(x).all() and np.isfinite(y).all(), "Invalid numeric comparison: " + label)
        error = float(np.max(np.abs(x-y) / np.maximum(1.0, np.maximum(np.abs(x), np.abs(y))))) if x.size else 0.0
        kind = "array" if x.ndim else "scalar"
        maxima["scaled_"+kind+"_difference"] = max(maxima["scaled_"+kind+"_difference"], error)
        require(error <= 2e-11, "Independent retained arithmetic mismatch: " + label)
        if x.ndim: array_comparisons += 1
        else: scalar_comparisons += 1

    for declared, row in zip(plan["cases"], result["completed"], strict=True):
        require(declared["case_id"] == row["case_id"] and identity({k:v for k,v in declared.items() if k != "case_id"}) == row["case_id"], "Wrong issued case identity/order")
        folder = root / (row["role"].lower() + f"-mask-{row['mask']:02d}-rep-{row['replicate']:02d}")
        require(read(folder / "CASE.json") == declared and read(folder / "RESULTS.json") == row, "Original per-case result differs")
        require(declared["core"] == [{"address": list(a), "seed": seed(declared["namespace"], row["mask"], "core", a)} for a in edges]
                and declared["emission"] == [{"address": list(a), "seed": seed(declared["namespace"], row["mask"], "emission", a)} for a in leaf_addresses],
                "Complete fixed-tree innovation address population differs")
        all_coordinates.extend([*[x["seed"] for x in declared["core"]], *[x["seed"] for x in declared["emission"]], *declared["target_seeds"]])
        prefixes, deliveries, tokens = {}, {}, {}
        for depth in range(3):
            for address in itertools.product(*(range(n) for n in (8, 4, 4)[:depth])):
                directory = folder / "tree"
                for part in address: directory /= f"child-{part:02d}"
                prefix = read(directory / "PREFIX.json")
                require(prefix["depth"] == depth and prefix["children"] == (8, 4, 4)[depth]
                        and prefix["service_account"]["spent_service_credits"] == 10+40*depth
                        and prefix["all_parent_clones_verified"], "Complete parent prefix or service account differs")
                prefixes[address] = prefix
        for address in edges:
            directory = folder / "tree"
            for part in address: directory /= f"child-{part:02d}"
            edge = read(directory / "EDGE.json")
            require(edge["address"] == list(address) and edge["seed"] == seed(declared["namespace"], row["mask"], "core", address)
                    and edge["before_state_sha256"] == prefixes[address[:-1]]["state_sha256"]
                    and edge["raw_packet_sha256"] == sha(directory / "CORE.pt"), "Actual core is detached from its complete parent or innovation")
            if len(address) < 3:
                require(edge["after_state_sha256"] == prefixes[address]["state_sha256"], "Live child state differs from actual core result")
            else:
                delivery = read(directory / "DELIVERY.json")
                require(delivery["status"] == "delivered" and delivery["address"] == list(address)
                        and delivery["emission_seed"] == seed(declared["namespace"], row["mask"], "emission", address)
                        and delivery["service_account"]["spent_service_credits"] == 185
                        and delivery["service_account"]["remaining_service_credits"] == 5
                        and set(delivery["media_sha256"]) == set(MEDIA), "Incomplete actual native terminal or hard budget")
                for name, filename in MEDIA.items():
                    require(sha(directory / "media" / filename) == delivery["media_sha256"][name], "Actual native media changed")
                    media_count += 1
                match = re.fullmatch(r"action=(\d+);sound=(\d+)\n", (directory / "media" / "text.txt").read_text())
                require(match is not None, "Actual sampled terminal text differs from canonical form")
                tokens[address] = tuple(map(int, match.groups()))
                deliveries[address] = (directory, delivery)
            core_count += 1
        require(row["new_complete_outputs"] == len(deliveries) == 128 and row["new_core_transitions"] == 168, "Incomplete native fixed-tree population")
        if row["role"] == "LIVE_PARITY":
            parity = read(folder / "PARITY.json")
            require(sha(folder / "PARITY.json") == row["parity_sha256"] and parity["status"] == "passed"
                    and parity["comparison_counts"] == row["comparison_counts"]
                    == {"tensor_packets": 721, "media_files": 512, "complete_leaf_deliveries": 128, "core_edges": 168}
                    and row["autograd_calls"] == 0, "Original whole-tree parity/control exclusion differs")
            bind(folder / "PARITY.json")
        else:
            require(row["role"] == "GRADIENT" and row["autograd_calls"] == 3, "Wrong original derivative population")
            tree, target, objective, receipt = (read(folder / name) for name in ("TREE.json", "TARGETS.json", "OBJECTIVE.json", "GRADIENTS.json"))
            require(sha(folder / "TREE.json") == row["tree_sha256"]
                    and sha(folder / "OBJECTIVE.json") == row["objective_sha256"]
                    and sha(folder / "GRADIENTS.json") == row["gradient_sha256"], "Original native tree/objective/gradient receipt changed")
            guard = [{"particle": i, "status": "delivered", "path_sha256": sha(deliveries[(i,0,0)][0] / "DELIVERY.json"),
                      "observation_sha256": deliveries[(i,0,0)][1]["observation_sha256"]} for i in range(4)]
            require(target["student_deliveries_complete_before_target_access"] == guard, "Four distinct first-cluster target guards changed")
            target_weights = [F(*map(int, x["weight"])) for x in target["full_support"]]
            require(sum(target_weights) == 1 and all(w > 0 for w in target_weights), "Complete conditional target mass changed")
            def verify_node(node, address=()):
                require(node["depth"] == len(address), "Native tree depth differs")
                if len(address) < 3:
                    require(node["state_sha256"] == prefixes[address]["state_sha256"]
                            and len(node["children"]) == (8,4,4)[len(address)], "Actual native tree prefix differs")
                    for i, child in enumerate(node["children"]):
                        require(child["parent_state_sha256"] == node["state_sha256"], "Recursive value node lost its parent")
                        verify_node(child, address+(i,))
                    return
                directory, delivery = deliveries[address]
                value = read(directory / "VALUE.json")
                kernel_path = directory / "TARGET_KERNELS.json.gz"
                require(sha(kernel_path) == value["kernel_records_sha256"] and node["complete_media_sha256"] == delivery["media_sha256"], "Native leaf payoff record changed")
                with gzip.open(kernel_path, "rt") as handle: records = json.load(handle)
                require(len(records) == len(target_weights), "A complete Q atom was omitted")
                lo = hi = F()
                for i, (record, weight) in enumerate(zip(records, target_weights, strict=True)):
                    require(record["target_index"] == i and F(record["weight"]) == weight, "Original Q order/mass changed")
                    a, b = (F(*map(int, record["joint_kernel"][k])) for k in ("lower", "upper"))
                    require(0 <= a <= b <= 1, "Native interval left its declared range")
                    lo += weight/(1+b); hi += weight/(1+a)
                scale = 1 << 64
                bounds = F((lo*scale).numerator//(lo*scale).denominator, scale), F(-((-hi*scale).numerator//(-hi*scale).denominator), scale)
                require(tuple(map(F, node["inverse_interval"])) == tuple(map(F, value["inverse_interval"])) == bounds,
                        "Independent original full-Q reciprocal interval differs")
            verify_node(tree)
            exact_interval = exact_root_interval(tree)
            require(tuple(map(F, objective["native_nested_outward_interval"])) == exact_interval, "Independent complete nested root enclosure differs")
            primal = tree_value(tree)
            close(primal, row["root_inverse"], "finite tree root primal")
            close(primal, float.fromhex(objective["root_inverse_hex"]), "saved finite tree primal")
            require(max(abs(F.from_float(primal)-x) for x in exact_interval) <= F(1,10**12), "Native outward primal gate differs")
            factor_rows = objective["factor_coefficients"]
            require({r["edge_id"]: (r["family"], tuple(r["subtree"])) for r in factor_rows} == expected_factors
                    and len(factor_rows) == objective["whole_tree_score_factor_count"] == 424
                    and objective["unique_core_event_factors"] == 168 and objective["unique_media_factors"] == objective["unique_text_factors"] == 128,
                    "Unique complete-factor score population differs")
            baselines = {}
            for factor in factor_rows:
                address = tuple(factor["subtree"])
                baseline = baselines.setdefault(address, tree_value(tree, replacement=(address, float((low[len(address)]+high[len(address)])/2))))
                close(factor["raw"], primal, "whole root factor coefficient")
                close(factor["subtree_baseline"], baseline, "whole affected-subtree replacement")
                close(factor["centered"], primal-baseline, "centered factor coefficient")
                expected_cv = primal-float.fromhex(objective["proxy_root_inverse_hex"]) if factor["family"] == "raw_media" else primal-baseline
                close(factor["cv"], expected_cv, "full nonlinear Gaussian proxy coefficient")
            require(receipt["parameter_order"] == names and receipt["scalar_parameters"] == 589968
                    and receipt["actual_autograd_calls"] == 3 and receipt["optimizer_updates"] == receipt["gradient_clipping_calls"] == 0,
                    "Complete55-block derivative population changed")
            maxima["recorded_direct_text_error"] = max(maxima["recorded_direct_text_error"], *receipt["direct_text_logit_max_abs_errors"].values())
            require(max(receipt["direct_text_logit_max_abs_errors"].values()) < 1e-10 and receipt["centered_cv_direct_text_max_abs_difference"] < 1e-10,
                    "Original full text-partial qualification failed")
            payloads = []
            for label in LABELS:
                archive = folder / ("GRADIENT_"+label+".npz")
                require(sha(archive) == receipt["estimators"][label]["full_vector_archive_sha256"], "Original full generator gradient archive changed")
                with np.load(archive, allow_pickle=False) as data:
                    keys = [f"p{i:02d}" for i in range(55)]
                    text = [f"text_head_{i:03d}" for i in range(256)]
                    require(set(data.files) == set(keys+text), "Full generator/head derivative was dropped")
                    payload = {k: data[k].copy() for k in keys+text}
                require(all(a.dtype == np.float64 and np.isfinite(a).all() for a in payload.values())
                        and sum(payload[k].size for k in keys) == 589968, "Wrong complete original gradient shape/dtype")
                for key, name, block in zip(keys, names, receipt["estimators"][label]["blocks"], strict=True):
                    a = payload[key]
                    require(block["parameter"] == name and block["shape"] == list(a.shape) and block["scalars"] == a.size
                            and block["exactly_zero"] == bool((a == 0).all()), "Original block shape/zero identity changed")
                    close(np.sum(a*a), block["squared_norm"], "full generator raw squared norm")
                require(sum(payload[k].size for k in text) == receipt["direct_text_partial_coordinates_per_estimator"], "Complete text-head denominator differs")
                gradient_count += 1; scalar_count += 589968; text_count += sum(payload[k].size for k in text)
                payloads.append(payload); bind(archive)
            for leaf_index, address in enumerate(leaf_addresses):
                coefficient = (primal-baselines[address])/primal
                for head in (0, 1):
                    key = f"text_head_{2*leaf_index+head:03d}"
                    a,b,c = [x[key] for x in payloads]
                    require(a.shape == b.shape == c.shape and a.ndim == 2 and a.shape[0] == 1, "Changed complete categorical head")
                    error = float(np.max(np.abs(b-c)))
                    maxima["actual_centered_cv_text_error"] = max(maxima["actual_centered_cv_text_error"], error)
                    require(error < 1e-10, "Actual Gaussian correction changed a centered text partial")
                    error = float(np.max(np.abs(b-a*coefficient)))
                    maxima["actual_centered_raw_coefficient_identity_error"] = max(maxima["actual_centered_raw_coefficient_identity_error"], error)
                    require(error < 1e-10, "Actual text score does not use complete subtree coefficient")
                    token = tokens[address][head]
                    require(0 <= token < a.shape[1], "Actual native token outside complete head")
                    probability = -a[0]/primal; probability[token] += 1
                    require(np.min(probability) >= -2e-12 and np.max(probability) <= 1+2e-12, "Original raw text derivative is not a categorical score")
                    close(probability.sum(), 1.0, "actual full categorical probability mass")
            increments = read(folder / "PAIRED_MOMENTS_INCREMENT.json")
            for left,right in PAIRS:
                inc = increments[LABELS[left]+"__"+LABELS[right]]
                one = {name:payloads[left][f"p{i:02d}"] for i,name in enumerate(names)}
                two = {name:payloads[right][f"p{i:02d}"] for i,name in enumerate(names)}
                require(array_digest(one) == inc["raw_vector_sha256"] and array_digest(two) == inc["cv_vector_sha256"], "Original moments were not computed from retained arrays")
            by_mask[row["mask"]].append((row["case_id"], payloads))
            for name in ("TREE.json","TARGETS.json","OBJECTIVE.json","GRADIENTS.json","PAIRED_MOMENTS_INCREMENT.json"): bind(folder/name)
        case_reports.append({"case_id":row["case_id"],"role":row["role"],"mask":row["mask"],"replicate":row["replicate"],
                             "complete_core_edges":168,"complete_native_outputs":128,"full_generator_gradient_vectors":row["autograd_calls"]})
        bind(folder/"CASE.json");bind(folder/"RESULTS.json")
    require(len(all_coordinates) == len(set(all_coordinates)) == 8040 and gradient_count == 72 and core_count == 4536
            and media_count == 13824 and len(case_reports) == 27, "Complete original population denominator or innovation uniqueness differs")
    expected_operations = {"encode":27,"shared":4536,"stop":3456,"decoder":3456,"emission":3456,"delivery":3456,
                           "target_readback":24,"autograd":72,"optimizer_step":0}
    require(all(result["actual_operations"].get(k+"_attempt",0) == result["actual_operations"].get(k+"_returned",0) == n
                for k,n in expected_operations.items()), "Original actual operations do not match all retained trees")
    summaries = []
    for mask in (1,8,15):
        population = by_mask.pop(mask)
        require(len(population) == len({r[0] for r in population}) == 8, "Missing or duplicated original tree replicate")
        for left,right in PAIRS:
            old = next(r["statistics"] for r in result["summaries"] if (r["mask"],r["left"],r["right"]) == (mask,LABELS[left],LABELS[right]))
            require(old["independent_replicates"] == 8 and old["parameter_order"] == names, "Summary used a control or incomplete population")
            filename = root/f"summary-mask-{mask:02d}"/(LABELS[left]+"__"+LABELS[right]+".npz")
            aggregate,rising = [],[]
            with np.load(filename,allow_pickle=False) as data:
                require(len(data.files) == 275, "A full covariance/mean array is missing")
                for i,(name,old_block) in enumerate(zip(names,old["blocks"],strict=True)):
                    key=f"p{i:02d}";x=np.stack([r[1][left][key] for r in population]);y=np.stack([r[1][right][key] for r in population])
                    mx,my=x.mean(axis=0),y.mean(axis=0)
                    # Independent centered two-pass covariance, not original Welford.
                    vx,vy=((x-mx)**2).sum(axis=0),((y-my)**2).sum(axis=0)
                    delta=y-x;vd=((delta-delta.mean(axis=0))**2).sum(axis=0)
                    for suffix,value in zip(("raw_mean","cv_mean","raw_m2","cv_m2","delta_m2"),(mx,my,vx,vy,vd),strict=True):
                        close(value,data[key+"_"+suffix],name+" "+suffix)
                    fresh={"raw_covariance_trace":float(vx.sum())/7,"cv_covariance_trace":float(vy.sum())/7,
                           "paired_difference_covariance_trace":float(vd.sum())/7,
                           "raw_mean_squared_norm":float(np.sum(mx*mx)),"cv_mean_squared_norm":float(np.sum(my*my)),
                           "paired_mean_difference_squared_norm":float(np.sum((my-mx)**2))}
                    for field in TOTAL_FIELDS:close(fresh[field],old_block[field],name+" "+field)
                    ratio=fresh["cv_covariance_trace"]/fresh["raw_covariance_trace"] if fresh["raw_covariance_trace"] else None
                    require((ratio is None)==(old_block["cv_to_raw_variance_ratio"] is None),"Zero variance denominator changed")
                    if ratio is not None:
                        close(ratio,old_block["cv_to_raw_variance_ratio"],name+" variance ratio")
                        if ratio>1:rising.append({"parameter":name,"ratio":ratio})
                    aggregate.append(fresh)
            total={field:math.fsum(row[field] for row in aggregate) for field in TOTAL_FIELDS}
            total["cv_to_raw_variance_ratio"]=total["cv_covariance_trace"]/total["raw_covariance_trace"]
            total["paired_mean_discrepancy_over_trace_MCSE"]=math.sqrt(8*total["paired_mean_difference_squared_norm"]/total["paired_difference_covariance_trace"])
            for field,value in total.items():close(value,old["whole_generator"][field],"whole generator "+field)
            summaries.append({"mask":mask,"left":LABELS[left],"right":LABELS[right],"independent_paired_trees":8,
                              "complete_generator_blocks":55,"whole_generator":total,"variance_increase_blocks_retained":rising})
            bind(filename)
    require(len(summaries)==9,"An unfavorable original estimator pair was dropped")
    for name in ("RESULTS.json","ADMISSION.json","PLAN.json","ALL_FILES.json"):bind(root/name)
    receipt={"status":"passed_complete_retained_fixed_tree_72_gradients_native_population_independent_numpy_review",
             "review_source_sha256":sha(Path(__file__).resolve()),"original_result_sha256":EXPECTED,"original_root":str(root),
             "source_pins":result["source_pins"],"complete_original_inventory_files_checked":len(manifest["files"]),
             "complete_original_inventory_bytes_checked":sum(r["bytes"] for r in manifest["files"].values()),
             "all27_original_tree_cases":case_reports,"complete_8040_registered_innovations_unique":True,
             "independently_counted_actual_operations":expected_operations,"all_original_native_media_files_checked":media_count,
             "full_Q_native_reciprocal_and_tree_value_cases":24,"complete_generator_gradient_archives_read":gradient_count,
             "generator_scalar_coordinates_read":scalar_count,"text_partial_scalar_coordinates_read":text_count,
             "summary_npz_archives_read":9,"all9_gradient_variance_comparisons":summaries,
             "independent_array_comparisons":array_comparisons,"independent_scalar_comparisons":scalar_comparisons,
             "numerical_differences":maxima,"hash_bound_original_files":original_files,
             "numpy_version":np.__version__,"python_version":sys.version,
             "new_neural_forward":0,"new_autograd":0,"new_scientific_draws":0,"optimizer_updates":0,
             "scope":"Read-only original complete inventory, every registered native core/terminal address, full-Q outward value arithmetic,424 unique factor coefficients, all72 full55-block vectors and categorical partials, independent two-pass covariance for all9 groups. Native kernel enclosures and original whole-tree Torch parity are retained evidence; no neural derivative reexecution. Statistical EB certificate is independently reviewed separately, not rederived here. Eight fixed-input vectors and finite J_(8,4,4) do not establish population gradients or training benefit."}
    destination.parent.mkdir(parents=True,exist_ok=True)
    with destination.open("x") as handle:
        json.dump(receipt,handle,indent=2,sort_keys=True,allow_nan=False);handle.write("\n")
    print(json.dumps({"status":receipt["status"],"receipt_sha256":sha(destination),"complete_generator_vectors":gradient_count}))


if __name__=="__main__":main()
