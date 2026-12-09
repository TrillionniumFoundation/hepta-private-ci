"""Independent arithmetic replay and same-process effect bounds for one real gate.

No Torch, checkpoint loading, model sampling, or new statistical allocation.
The retained archive is the complete observation/terminal subset, not a copy of
the 5.8 GB native media population. That full population has its separate
original inventory and independently recorded remote readback.
"""

import argparse
import csv
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BASE = HERE.parent
FROZEN_MATH = BASE.parent / "joint-gate-qualification-f5db" / "frozen_math"
PINS = {
    "ARCHIVE_MANIFEST.json": "7258921c8af9da465e4b10c813a770efc5eeb84792097d56bc926b6192b9eeee",
    "OBSERVATIONS_AND_TERMINAL.tar.xz": "9c1630ab4f5c74cfe62e577b5f50df89e02de607fbf76524340fd9c6fc2ca0e9",
    "ORIGINAL_INVENTORY.tar.xz": "883995876aa80075e80855aaf6e421348d076dfce4f77f7633d7e8f2593f979e",
}
RESULT_SHA = "1a4a055d3f80d60f656aeabe1aa5f8a6f59720a408f7aab700329d7a6e63ea74"
MARKER_SHA = "82f30e636b2fe9d2bc95b6c1f745ce8e1e1f175240fa0f69324d89d1b7772298"
INVENTORY_SHA = "1185f007aefc7c0b17cbcbca1ecddb0317b41739dcae28323a3761930db8bbb7"
SOURCE_SHA = "c8824ff7e835d29f862ab7f482ce562467866b98081dcae7182cb7029d06bbbe"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(path):
    members = {}
    with tarfile.open(path, "r:xz") as archive:
        for member in archive:
            parts = PurePosixPath(member.name)
            require(member.isfile() and not parts.is_absolute() and ".." not in parts.parts
                    and member.name not in members, "Unsafe or repeated archive path")
            members[member.name] = archive.extractfile(member).read()
    return members


def imported(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def analyze(directory):
    for name, expected in PINS.items():
        require(sha((directory / name).read_bytes()) == expected, "Transport archive changed: " + name)
    manifest = json.loads((directory / "ARCHIVE_MANIFEST.json").read_bytes())
    archives = {}
    for item in manifest["archives"]:
        members = unpack(directory / item["archive"])
        expected = {row["path"]: {"bytes": row["bytes"], "sha256": row["sha256"]} for row in item["members"]}
        actual = {name: {"bytes": len(data), "sha256": sha(data)} for name, data in members.items()}
        require(actual == expected, "Complete archive membership changed")
        archives[item["archive"]] = members
    raw = archives["OBSERVATIONS_AND_TERMINAL.tar.xz"]
    inventory_members = archives["ORIGINAL_INVENTORY.tar.xz"]
    require(set(inventory_members) == {"output/ALL_FILES.json"}, "Original inventory transport scope changed")
    inventory_bytes = inventory_members["output/ALL_FILES.json"]
    require(sha(inventory_bytes) == INVENTORY_SHA
            and sha(raw["output/RESULTS.json"]) == RESULT_SHA
            and sha(raw["output/PUBLISHABLE_RESULT.json"]) == MARKER_SHA, "Root-pinned original terminal identity")
    inventory = json.loads(inventory_bytes)
    result = json.loads(raw["output/RESULTS.json"])
    marker = json.loads(raw["output/PUBLISHABLE_RESULT.json"])
    platform = json.loads(raw["platform/NATIVE_TERMINAL.json"])
    independent = json.loads(raw["readback/INDEPENDENT_READBACK.json"])
    require(platform["state"] == "succeeded" and platform["exit_code"] == 0
            and platform["output_complete"] and platform["output_durable"]
            and not platform["timed_out"] and platform["job_id"] == "1a25bc863d9-e37d-23e8c",
            "Original authoritative successful platform exit is missing")
    require(marker["result_sha256"] == RESULT_SHA and marker["inventory_sha256"] == INVENTORY_SHA
            and marker["source_manifest_sha256"] == result["source_manifest_sha256"] == SOURCE_SHA
            and marker["outer_native_readback_and_final_checks_completed"]
            and result["status"] == "complete_outer_verified_primary_gate", "Outer scientific completion mismatch")
    require(independent["status"] == "passed" and independent["no_failed_prefix_present"]
            and independent["complete_raw_files_independently_rehashed"] == inventory["file_count"] == 205451,
            "Independent original full raw readback missing")
    observed_scientific = 0
    for name, data in raw.items():
        if name.startswith("output/") and name != "output/PUBLISHABLE_RESULT.json":
            require(inventory["files"][name[len("output/"):]] == {"bytes": len(data), "sha256": sha(data)},
                    "Retained scientific file differs from original full inventory")
            observed_scientific += 1
    require(not any(name.endswith("/FAILURE.json") or name == "FAILED.json" for name in inventory["files"]),
            "Failure evidence is incompatible with a complete accepted run")
    for name, expected in result["alpha_ledger_sha256"].items():
        require(sha(raw["alpha-ledger/" + name]) == expected, "Original nonrefundable alpha ledger changed")
    freeze = json.loads(raw["output/gate/FREEZE.json"])
    decision = json.loads(raw["output/gate/DECISION.json"])
    require(decision == result["decision"] and decision["accepted"] is True and marker["accepted"] is True
            and decision["completed_input_blocks"] == decision["issued_input_blocks"] == 541,
            "Complete scientific population or decision mismatch")
    require(result["parameters_mutated_or_deployed"] is False and result["optimizer_updates"] == 0,
            "A new model mutation is outside this arithmetic replay")

    original_path = FROZEN_MATH / "joint_gate.py"
    require(sha(original_path.read_bytes()) == "cd3d2b0b4db3d3814e72887763179c052326532c7c6d8f569189e619b8137fac",
            "Original mathematical capital changed")
    sys.path.insert(0, str(FROZEN_MATH))
    gate = imported("effect_readback_original_joint_gate", original_path)
    bounds_path = BASE / "gate-confidence-bounds" / "bounds.py"
    require(sha(bounds_path.read_bytes()) == "b03f705dff5a7f4376ff77e07e02c556e38404067115ce44c5a220061f7416fa",
            "Peer-reviewed effect arithmetic changed")
    bounds = imported("effect_readback_fixed_bounds", bounds_path)
    plan = gate.JointPlan(F(1, 20), F(1, 2), F(0), F(13, 20), F(1), 2048)
    require(plan.json() == freeze["plan"] and freeze["alpha_candidate_ndu_risk"] == ["1/40", "1/80", "1/80"],
            "The registered statistics or spending were changed")
    count = decision["completed_input_blocks"]
    paths = [f"gate/block-{i:07d}/OBSERVATION.json" for i in range(1, count + 1)]
    require({p for p in inventory["files"] if p.endswith("/OBSERVATION.json")} == set(paths),
            "A complete original observation was omitted or duplicated")
    ndu = gate.Capital(gate.DIFFERENCE_WIDTH + gate.CAP_BIAS, plan.bet_fractions, plan.mixture_weights, 64)
    risk = gate.Capital(2 - plan.risk_cap, plan.bet_fractions, plan.mixture_weights, 64)
    crossings = {"ndu": None, "risk": None}
    differences, risks, rows = [], [], []
    dlo = dhi = rlo = rhi = F(0)
    for index, path in enumerate(paths, 1):
        observation = json.loads(raw["output/" + path])
        arithmetic = observation["arithmetic"]
        d = tuple(F(arithmetic["difference"][side]) for side in ("lower", "upper"))
        r = tuple(F(arithmetic["candidate_proper_risk"][side]) for side in ("lower", "upper"))
        require(-gate.DIFFERENCE_WIDTH <= d[0] <= d[1] <= gate.DIFFERENCE_WIDTH
                and F(-1, 4) <= r[0] <= r[1] <= 2, "A complete observation escaped original deterministic bounds")
        if crossings["ndu"] is None:
            ndu.advance(d[1] + gate.CAP_BIAS)
            if ndu.crossed(F(1, 80)):
                crossings["ndu"] = index
        if crossings["risk"] is None:
            risk.advance(r[1] - plan.risk_cap)
            if risk.crossed(F(1, 80)):
                crossings["risk"] = index
        require(ndu.json() == observation["ndu_capital"] and risk.json() == observation["risk_capital"]
                and observation["ndu_crossed"] == (crossings["ndu"] is not None)
                and observation["risk_crossed"] == (crossings["risk"] is not None),
                "Original latched capital or first crossing was not independently reproduced")
        differences.append(d[1]); risks.append(r[1])
        dlo += d[0]; dhi += d[1]; rlo += r[0]; rhi += r[1]
        rows.append({"block": index, "ndu_latched_capital": float(ndu.value()),
                     "risk_latched_capital": float(risk.value()),
                     "inverse_difference_lower": str(d[0]), "inverse_difference_upper": str(d[1]),
                     "risk_lower": str(r[0]), "risk_upper": str(r[1]),
                     "running_mean_inverse_difference_midpoint": float((dlo + dhi) / (2 * index)),
                     "running_mean_risk_midpoint": float((rlo + rhi) / (2 * index)),
                     "observation_sha256": inventory["files"][path]["sha256"]})
    require(crossings == {"ndu": 541, "risk": 307} and ndu.json() == decision["ndu_capital"]
            and risk.json() == decision["risk_capital"], "Terminal latched process identity")
    effects = bounds.joint_effect_bounds(differences, risks, alpha_ndu=F(1, 80), alpha_risk=F(1, 80),
                                        cap_bias=gate.CAP_BIAS, root_upper=gate.ROOT_UPPER,
                                        query_steps=48, observation_bits=48)
    require(F(effects["true_inverse_difference_upper"]) < 0
            and F(effects["absolute_risk"]["upper_confidence_endpoint"]) < F(13, 20),
            "Expected conservative effect endpoints did not retain the original strict result")
    report = {"schema": "hepta.primary-joint-gate.independent-effect-readback.v1", "passed": True,
              "original_job": platform["job_id"], "pinned_transport": PINS,
              "original_source_manifest_sha256": SOURCE_SHA, "original_result_sha256": RESULT_SHA,
              "original_marker_sha256": MARKER_SHA, "original_inventory_sha256": INVENTORY_SHA,
              "complete_observations_replayed": count, "original_latched_capital_prefixes_compared": 2 * count,
              "retained_scientific_files_checked_against_original_inventory": observed_scientific,
              "complete_raw_files_independently_rehashed_on_original_host": inventory["file_count"],
              "complete_raw_media_population_rehashed_locally": False,
              "first_crossings": crossings, "actual_counts": result["actual_counts"],
              "stopped_sample_mean_is_descriptive_not_an_unbiased_fixed_sample_estimator": True,
              "descriptive_mean_inverse_difference_interval": list(map(str, (dlo / count, dhi / count))),
              "descriptive_mean_risk_interval": list(map(str, (rlo / count, rhi / count))),
              "effect_bounds": effects, "same_process_one_sided_alpha_each": "1/80",
              "joint_current_candidate_allocation": "1/40", "known_prior_plus_current_reserved_union_bound": "3/40",
              "not_a_projectwide_point05_claim": True,
              "conditional_on_original_total_law_independent_OS_sources_and_valid_kernel_enclosures": True,
              "new_neural_forwards": 0, "new_scientific_draws": 0, "new_alpha_reserved": False,
              "no_frozen_gate_or_parameter_changes": True}
    return report, rows


def save(report, rows, output):
    output.mkdir(parents=True, exist_ok=False)
    (output / "RESULT.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    with (output / "ORIGINAL_OBSERVATION_REPLAY.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)
    plot(report, rows, output)


def plot(report, rows, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(11, 5.4), layout="constrained")
    x = [r["block"] for r in rows]
    ax.plot(x, [r["ndu_latched_capital"] for r in rows], color="#2166ac", lw=2.2, label="NDU improvement")
    ax.plot(x, [r["risk_latched_capital"] for r in rows], color="#00876c", lw=2.2, label="Absolute joint risk < 0.65")
    ax.axhline(80, color="#a44a1e", ls="--", lw=1.4, label="Frozen crossing threshold: 80")
    for key, color in (("risk", "#00876c"), ("ndu", "#2166ac")):
        n = report["first_crossings"][key]
        ax.axvline(n, color=color, ls=":", alpha=.6)
        ax.annotate(f"{key.upper()} first crossing: {n}", (n, 80),
                    xytext=(n - 12 if key == "ndu" else n + 15, 28 if key == "ndu" else 45),
                    ha="right" if key == "ndu" else "left", color=color, fontsize=10,
                    bbox={"facecolor": "white", "alpha": .9, "edgecolor": "none", "pad": 2},
                    arrowprops={"arrowstyle": "-", "color": color, "alpha": .6})
    ax.set_yscale("log")
    ax.set(xlabel="Complete independent input blocks", ylabel="Registered Q64 mixture capital (log scale)",
           title="One frozen candidate passed both original sequential criteria")
    ax.grid(axis="y", alpha=.2)
    ax.legend(loc="lower right", frameon=True, facecolor="white", framealpha=.95, edgecolor="none", fontsize=10)
    fig.text(.015, -.055, "541 blocks; 4,328 RR roots; 5,188 complete outputs. Each process latches at its own first crossing.\n"
             "Actual original observations, no new model calls. Statistical interpretation retains the frozen numerical-law and sampling assumptions.",
             fontsize=9, color="#444444")
    fig.savefig(output / "PRIMARY_JOINT_GATE_CAPITAL.png", dpi=180, bbox_inches="tight")
    fig.savefig(output / "PRIMARY_JOINT_GATE_CAPITAL.svg", bbox_inches="tight")
    plt.close(fig)
    svg = output / "PRIMARY_JOINT_GATE_CAPITAL.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, default=HERE / "primary-joint-gate-v1")
    parser.add_argument("--output", type=Path, default=HERE / "primary-joint-effects")
    args = parser.parse_args()
    report, rows = analyze(args.directory)
    save(report, rows, args.output)
    bounds = report["effect_bounds"]
    print(json.dumps({"passed": report["passed"], "first_crossings": report["first_crossings"],
                      "mean_D": float(F(report["descriptive_mean_inverse_difference_interval"][1])),
                      "mean_risk": float(F(report["descriptive_mean_risk_interval"][1])),
                      "true_inverse_difference_upper": float(F(bounds["true_inverse_difference_upper"])),
                      "true_risk_upper": float(F(bounds["absolute_risk"]["upper_confidence_endpoint"])),
                      "global_harmonic_utility_gain_lower": float(F(bounds["positive_global_harmonic_utility_gain_lower"])),
                      "output": str(args.output)}, sort_keys=True))
