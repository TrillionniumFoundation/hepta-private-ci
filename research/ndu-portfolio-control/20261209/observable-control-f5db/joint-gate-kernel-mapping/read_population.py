"""Zero-neural readback of complete fixed-grid and fresh-input provenance."""

import ast
from collections import Counter, defaultdict
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
from pathlib import Path
import random
import sys
import tarfile


TASKS = Path("/home/qq/HeptaRuntimeTasks")
SOURCE = TASKS / "ndu-media-cv-b388-ai395-cross-profile-v1/admitted/v5/source"
STUDY = TASKS / "ndu-rr-constrained-training-b388-ai395-v2"
RR = TASKS / "ndu-neural-positive-rr-b388-ai395-v1/candidate"
MAIN = TASKS / "ndu-joint-gate-main-f5db-ai395-v1"
OUTPUT = TASKS / "ndu-kernel-population-readback-f5db-v1"
ENDPOINT = "cv_fixed_risk-seed202612091801"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    OUTPUT.mkdir(exist_ok=False)
    (OUTPUT / "raw").mkdir()
    executed_source = globals().get("_EXECUTED_SOURCE")
    if executed_source is None:
        executed_source = Path(__file__).read_text()
    (OUTPUT / "READBACK_SOURCE.py").write_text(executed_source)
    records = []

    def original(path):
        raw = path.read_bytes()
        name = path.relative_to(TASKS).as_posix()
        target = OUTPUT / "raw" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            require(target.read_bytes() == raw, "An original changed during readback")
        else:
            target.write_bytes(raw)
            records.append({"path": str(path), "snapshot": "raw/" + name, "bytes": len(raw), "sha256": sha(raw)})
        return raw

    def read(path):
        return json.loads(original(path))

    ns = dict(Fraction=F, hashlib=hashlib, itertools=itertools, json=json,
              math=math, random=random, require=require)
    extracts = [(SOURCE / "proper_joint_data_v1/plan.py", {"rational", "configurations"}),
                (RR / "plan.py", {"identity", "seed"}),
                (STUDY / "candidate/study_plan.py", {"case"}),
                (SOURCE / "proper_joint_training_v1/data.py", {"weighted_index"})]
    for path, names in extracts:
        tree = ast.parse(original(path))
        keep = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
        require(len(keep) == len(names), "Missing exact pure source function")
        exec(compile(ast.Module(body=keep, type_ignores=[]), str(path), "exec"), ns)
    for name in ("proper_joint_rb_v1/loss.py", "proper_joint_data_v1/kernel_intervals.py",
                 "proper_joint_data_v1/frozen/joint_kernel_v4.py", "proper_joint_data_v1/frozen/observable_codec_v3.py"):
        original(SOURCE / name)
    for name in ("proper_kernel.py", "risk.py"):
        original(MAIN / "candidate/qualified_source/frozen_math" / name)
    original(MAIN / "candidate/qualified_source/frozen_gate/gate_streams.py")
    protocol = read(STUDY / "candidate/PROTOCOL.json")
    configurations = ns["configurations"]()
    weights = [F(*map(int, row["prior"])) for row in configurations]
    rows = {"old_fixed_120": [], "fresh_gate_541": []}

    def input_row(receipt, mask, seed):
        config, draw = ns["weighted_index"](weights, seed)
        require(draw == receipt["input_draw"] and config == receipt["private_config_id_for_audit_only"],
                "Original owned renderer draw differs from exact source replay")
        require(receipt["public_path"] == f"public/mask-{mask:02d}/config-{config:03d}.npz"
                and receipt["private_config_or_posterior_passed_to_model"] is False,
                "Original public path or information boundary changed")
        cfg = configurations[config]
        return {"mask": mask, "seed_decimal": str(seed), "config": config, "shape": cfg["shape"],
                "tone": cfg["tone"], "position": cfg["position"], "phase": cfg["phase"],
                "integer_draw": draw["integer_draw"], "public_sha256": receipt["public_sha256"]}

    for shard in range(2):
        directory = STUDY / "blocks/CONFIRMATION" / ENDPOINT / str(shard)
        result = read(directory / "RESULTS.json")
        require(len(result["cases"]) == 60, "Incomplete original fixed-grid shard")
        by_index = {item["index"]: item for item in result["cases"]}
        case_directories = sorted(directory.glob("case-*"))
        require(len(case_directories) == 60, "Incomplete original case directories")
        for case_directory in case_directories:
            case = read(case_directory / "CASE.json")
            index = case["index"]
            require(case == ns["case"](protocol, "CONFIRMATION", 0, index), "Original fixed registration mismatch")
            summary = by_index[index]
            require(summary["case_id"] == case["case_id"], "Case identity mismatch")
            receipt = read(case_directory / "INPUT.json")
            ancestor = STUDY / "blocks/CONFIRMATION/ancestor" / str(shard) / case_directory.name / "INPUT.json"
            require(receipt == read(ancestor), "Paired ancestor/candidate public provenance changed")
            row = input_row(receipt, case["mask"], case["input_seed"])
            risk = F.from_float(summary["joint_sampled_text"])
            rows["old_fixed_120"].append({**row, "index": index, "risk_reference": str(risk),
                "risk_reference_kind": "original_native_CPU_binary64", "risk_interval_width": "0"})
    rows["old_fixed_120"].sort(key=lambda row: row["index"])
    require([r["index"] for r in rows["old_fixed_120"]] == list(range(120)), "Old registration coverage changed")
    for index in range(1, 542):
        directory = MAIN / "output/gate" / f"block-{index:07d}"
        case = read(directory / "ISSUED.json")
        receipt = read(directory / "INPUT.json")
        observed = read(directory / "OBSERVATION.json")
        require(case["block_index"] == index and case["draw_mode"] == "fresh_os_exact_independent"
                and sha(original(directory / "ISSUED.json")) == observed["issued_file_sha256"], "Original fresh issue changed")
        row = input_row(receipt, case["mask"], case["public_seed"])
        require(row["public_sha256"] == observed["arithmetic"]["same_public_sha256"], "Observed public bytes identity mismatch")
        risk = observed["arithmetic"]["candidate_proper_risk"]
        lower, upper = F(risk["lower"]), F(risk["upper"])
        require(lower <= upper, "Reversed native interval")
        rows["fresh_gate_541"].append({**row, "index": index, "risk_reference": str((lower + upper) / 2),
            "risk_reference_kind": "midpoint_of_original_outward_interval", "risk_interval_width": str(upper - lower)})

    def groups(population, keys):
        result = defaultdict(list)
        for row in population:
            result["|".join(str(row[key]) for key in keys)].append(F(row["risk_reference"]))
        return {key: {"n": len(values), "weight": str(F(len(values), len(population))),
                      "mean": str(sum(values, F()) / len(values))} for key, values in sorted(result.items())}

    partition_keys = {"mask": ("mask",), "shape": ("shape",), "tone": ("tone",), "config": ("config",),
                      "mask_shape": ("mask", "shape"), "public": ("mask", "public_sha256")}
    partitions = {name: {population: groups(values, keys) for population, values in rows.items()}
                  for name, keys in partition_keys.items()}
    diagnostics = {}
    for name, parts in partitions.items():
        old, new = parts["old_fixed_120"], parts["fresh_gate_541"]
        common, union = set(old) & set(new), set(old) | set(new)
        tv = sum((abs(F(old[k]["weight"]) if k in old else F()) if k not in new else
                  abs((F(old[k]["weight"]) if k in old else F()) - F(new[k]["weight"])) for k in union), F()) / 2
        item = {"old_groups": len(old), "new_groups": len(new), "common_groups": len(common),
                "empirical_weight_TV": str(tv),
                "old_mass_on_common_support": str(sum((F(old[k]["weight"]) for k in common), F())),
                "new_mass_on_common_support": str(sum((F(new[k]["weight"]) for k in common), F()))}
        if set(old) == set(new):
            composition = sum(((F(new[k]["weight"]) - F(old[k]["weight"])) * F(old[k]["mean"]) for k in common), F())
            within = sum((F(new[k]["weight"]) * (F(new[k]["mean"]) - F(old[k]["mean"])) for k in common), F())
            item.update(old_mean_reweighted_to_new_empirical_weights=str(composition + sum((F(old[k]["weight"]) * F(old[k]["mean"]) for k in common), F())),
                        composition_using_old_group_means=str(composition), within_groups_using_new_weights=str(within),
                        difference_identity=str(composition + within))
        diagnostics[name] = item
    result = {"schema": "hepta.f5db.original-public-population-readback.v1", "python": sys.version,
              "new_neural_calls": 0, "new_OS_issues": 0, "optimizer_updates": 0, "alpha_reservations": 0,
              "old_actual_ancestor_candidate_input_pairs_equal": 120,
              "owned_CPythons_source_draw_replays_equal": 661,
              "risk_summary_kind": "descriptive_original_CPU_vs_native_interval_midpoint; no new test or causal attribution",
              "nu_seed_equals_analytic_prior_claimed": False,
              "means": {key: str(sum((F(r["risk_reference"]) for r in values), F()) / len(values)) for key, values in rows.items()},
              "maximum_main_kernel_risk_interval_width": str(max(F(r["risk_interval_width"]) for r in rows["fresh_gate_541"])),
              "partitions": partitions, "diagnostics": diagnostics, "rows": rows, "originals": records}
    (OUTPUT / "RESULT.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    with tarfile.open(OUTPUT / "RAW_READBACK.tar.xz", "w:xz") as archive:
        for path in sorted((OUTPUT / "raw").rglob("*")):
            if path.is_file():
                archive.add(path, arcname=path.relative_to(OUTPUT).as_posix(), recursive=False)
        archive.add(OUTPUT / "RESULT.json", arcname="RESULT.json")
        archive.add(OUTPUT / "READBACK_SOURCE.py", arcname="READBACK_SOURCE.py")
    print(json.dumps({"output": str(OUTPUT), "original_files": len(records),
          "artifact": {name: {"bytes": (OUTPUT / name).stat().st_size, "sha256": sha((OUTPUT / name).read_bytes())}
                       for name in ("RESULT.json", "RAW_READBACK.tar.xz")},
          "means": {key: float(F(value)) for key, value in result["means"].items()},
          "diagnostics": diagnostics}, sort_keys=True))


if __name__ == "__main__":
    main()
