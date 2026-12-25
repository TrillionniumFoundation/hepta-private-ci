import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import argparse
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import signal
import sys
import time
import numpy as np
from alphabet import domain_alphabet, covering_threshold, finite_checks, require


ROOT = Path(__file__).resolve().parent


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(path, expected):
    raw = path.read_bytes()
    require(identity(raw) == {key: expected[key] for key in ("bytes", "sha256")}, "INPUT_IDENTITY")
    return raw


def save(path, value):
    with path.open("xb") as stream:
        stream.write(wire(value))


def module(path, name):
    definition = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(definition)
    definition.loader.exec_module(result)
    return result


def load_and_plan(options, protocol, output):
    checkpoint, phases = time.process_time(), {}
    base = ROOT.parent
    checked(base / "plan.py", protocol["v1_plan"])
    checked(base / "reference.py", protocol["v1_reference"])
    previous = json.loads(checked(base / "run1/RESULT.public.json", protocol["v1_result"]))
    generator = json.loads(checked(options.generator_protocol, protocol["generator_protocol"]))
    support = json.loads(checked(options.support_result, protocol["support_result"]))
    v2_freeze = json.loads((base / "v2/run1/SOURCE_FREEZE.json").read_bytes())
    numerics_pin = v2_freeze["source_pins"]["numerics.py"]
    checked(base / "v2/numerics.py", numerics_pin)
    sys.path.insert(0, str(base))
    old = module(base / "plan.py", "source_alphabet_frozen_v1")
    numerics = module(base / "v2/numerics.py", "source_alphabet_frozen_v2")
    alphabets = {cohort: domain_alphabet(generator[key]) for cohort, key in (("iid", "train_domain"), ("ood", "ood_domain"))}
    envelope, penalty = Fraction(protocol["loss_envelope"]), Fraction(protocol["grid_penalty"])
    pooled_losses = sorted(set(alphabets["iid"]["nominal_losses"]) | set(alphabets["ood"]["nominal_losses"]))
    alphabets["pooled"] = dict(nominal_losses=pooled_losses, thresholds=[loss + envelope for loss in pooled_losses], envelope=envelope, grid_penalty=penalty)
    require([len(alphabets[name]["thresholds"]) for name in protocol["cohorts"]] == [729, 480, 300], "ALPHABET_SIZES")
    family = 8 * sum(len(alphabet["thresholds"]) + 2 for alphabet in alphabets.values())
    require(family == protocol["family_size"] and Fraction(protocol["family_alpha"]) / family == Fraction(protocol["per_coordinate_failure"]), "FAMILY_SIZE")
    logarithm = Fraction(protocol["log_upper"])
    term, total = Fraction(1), Fraction(1)
    for index in range(1, 201):
        term *= logarithm / index
        total += term
    require(total > 2 / Fraction(protocol["per_coordinate_failure"]), "LOG_UPPER_EXACT")
    tests = finite_checks(alphabets)
    upper = {name: Fraction(support["domains"][name]["loss_upper"]) for name in ("iid", "ood")}
    upper["pooled"] = max(upper.values())
    lower_version_protocol = json.loads((base / "PROTOCOL.json").read_bytes())
    saved = options.saved_evaluation.resolve()
    manifest = old.read(saved / "ALL_PMFS.json", lower_version_protocol["saved_manifest"])
    statistics = old.read(saved / "STATISTICS_RESULT.json", lower_version_protocol["saved_statistics"])
    family_record = old.read(saved / "FAMILY_BEFORE_ENTROPY.json", lower_version_protocol["saved_family"])
    require(manifest["complete"] and len(manifest["records"]) == 512, "PILOT_MANIFEST")
    labels, laws, parents, cohorts = (protocol[name] for name in ("candidate_labels", "laws", "parents", "cohorts"))
    require(labels == list(old.LABELS) and laws == list(old.LAWS) and parents == list(old.PARENTS) and cohorts == list(old.COHORTS), "UNMODIFIED_FAMILY")
    for label, expected in zip(labels, lower_version_protocol["candidate_sha256"], strict=True):
        entry = family_record["parameters"][label]
        require(entry["sha256"] == expected, "CANDIDATE_WORDS")
        checked(saved / entry["file"], entry)
    parsed = {(law, label): [] for law in laws for label in (*labels, *parents)}
    splits, atoms = [], 0
    for entry in manifest["records"]:
        source = (saved / entry["file"]).resolve()
        require(source.is_relative_to(saved), "MEMBER_SCOPE")
        record = old.read(source, entry)
        split = record["split"]
        splits.append(split)
        for law, label in parsed:
            source_record = record["laws"][law][label]
            pmf = tuple(sorted((-Fraction(payoff), Fraction(mass)) for payoff, mass in source_record["payoff"]))
            require(sum((mass for loss, mass in pmf), Fraction()) == 1, "PMF_MASS")
            for loss, mass in pmf:
                require(mass >= 0 and -1 <= loss <= upper[split], "PMF_BOUND")
                covering_threshold(loss, alphabets[split])
                covering_threshold(loss, alphabets["pooled"])
            average, calls = Fraction(source_record["mean"]), Fraction(source_record["calls"])
            require(average == -sum((loss * mass for loss, mass in pmf), Fraction()) and 1 <= calls <= 7, "PMF_MEAN_CALLS")
            parsed[law, label].append(dict(pmf=pmf, mean=average, calls=calls))
            atoms += len(pmf)
    require(splits.count("iid") == splits.count("ood") == 256, "COHORT_COUNTS")
    indices = {cohort: [index for index, split in enumerate(splits) if cohort == "pooled" or split == cohort] for cohort in cohorts}
    thresholds = {(entry["cohort"], entry["law"], entry["label"]): Fraction(entry["eta"]) for entry in previous["thresholds"]}
    phases["source_alphabet_and_saved_PMF_binding"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    groups, arrays = [], {}
    for cohort in cohorts:
        grid = alphabets[cohort]["thresholds"]
        grid_float = np.asarray(list(map(float, grid)))
        members = indices[cohort]
        source_metrics = statistics["metrics"] if cohort == "pooled" else statistics["domain_metrics"][cohort]
        for law in laws:
            parent_values = {parent: np.asarray([old.vector_functional(parsed[law, parent][index]["pmf"], grid_float) for index in members]) for parent in parents}
            for label in labels:
                threshold = thresholds[cohort, law, label]
                values = np.asarray([old.vector_functional(parsed[law, label][index]["pmf"], np.asarray([float(threshold)]))[0] for index in members])
                widths = np.asarray([numerics.upper_float(20 * (max(upper[cohort] - value, 0) + max(upper[cohort] - threshold, 0))) for value in grid])
                for parent in parents:
                    differences = parent_values[parent] - values[:, None]
                    mean_values = np.asarray([float(parsed[law, label][index]["mean"] - parsed[law, parent][index]["mean"]) for index in members])
                    call_values = np.asarray([float(parsed[law, parent][index]["calls"] - parsed[law, label][index]["calls"]) for index in members])
                    group = dict(cohort=cohort, law=law, label=label, parent=parent, threshold=threshold,
                                 risk_mean=differences.mean(axis=0), risk_variance=differences.var(axis=0, ddof=1), width=widths,
                                 mean_mean=float(mean_values.mean()), mean_variance=float(mean_values.var(ddof=1)),
                                 calls_mean=float(call_values.mean()), calls_variance=float(call_values.var(ddof=1)),
                                 pilot_CVaR_difference=source_metrics[law][parent]["pooled_CVaR95"]["display"] - source_metrics[law][label]["pooled_CVaR95"]["display"])
                    group_index = len(groups)
                    groups.append(group)
                    for name in ("risk_mean", "risk_variance", "width"):
                        arrays[str(group_index) + "_" + name] = group[name]
    phases["finite_alphabet_pilot_moments"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    plans, exact_checks = [], []
    for group_index, group in enumerate(groups):
        grid = alphabets[group["cohort"]]["thresholds"]
        for effect in (1.0, 0.5, 0.25):
            margin = group["risk_mean"] - (1 - effect) * group["pilot_CVaR_difference"] - float(penalty)
            risk_count, reason = numerics.planning_count(group["cohort"], margin, group["risk_variance"], group["width"], float(logarithm), protocol["sample_count_search_cap"])
            component_counts = {metric: numerics.planning_count(group["cohort"], effect * group[metric + "_mean"], group[metric + "_variance"], numerics.upper_float(width), float(logarithm), protocol["sample_count_search_cap"])[0] for metric, width in (("mean", 2 * (upper[group["cohort"]] + 1)), ("calls", Fraction(12)))}
            total_count = max(risk_count, *component_counts.values()) if risk_count is not None and all(value is not None for value in component_counts.values()) else None
            bottleneck = int(np.argmin(margin))
            if risk_count is not None:
                count = risk_count if group["cohort"] == "pooled" else risk_count // 2
                remaining = margin - np.sqrt(2 * group["risk_variance"] * float(logarithm) / count) - 7 * group["width"] * float(logarithm) / (3 * (count - 1))
                bottleneck = int(np.argmin(remaining))
            plans.append(dict(group_index=group_index, **{key: group[key] for key in ("cohort", "law", "label", "parent")}, effect_fraction=effect,
                              grid_size=len(grid), grid_penalty=str(penalty), risk_total_N=risk_count, mean_total_N=component_counts["mean"], calls_total_N=component_counts["calls"], joint_total_N=total_count,
                              risk_bottleneck_index=bottleneck, risk_bottleneck_eta=str(grid[bottleneck]), pilot_coordinate_margin=float(np.min(group["risk_mean"])),
                              pilot_CVaR_difference=group["pilot_CVaR_difference"], cannot_qualify_reason=reason))
        selected = next(row for row in plans if row["group_index"] == group_index and row["effect_fraction"] == 1.0)
        position = selected["risk_bottleneck_index"]
        exact_values = [old.functional(parsed[group["law"], group["parent"]][index]["pmf"], grid[position]) - old.functional(parsed[group["law"], group["label"]][index]["pmf"], group["threshold"]) for index in indices[group["cohort"]]]
        exact_mean, exact_variance = old.moments(exact_values)
        mean_error = abs(float(exact_mean) - group["risk_mean"][position])
        variance_error = abs(float(exact_variance) - group["risk_variance"][position])
        require(mean_error <= 2e-10 and variance_error <= 2e-10, "EXACT_BOTTLENECK_MOMENTS")
        exact_checks.append(dict(group_index=group_index, grid_index=position, eta=str(grid[position]), sample_size=len(exact_values), mean=old.scalar(exact_mean), variance=old.scalar(exact_variance), mean_absolute_error=mean_error, variance_absolute_error=variance_error))
    phases["integer_planning_and_exact_checks"] = time.process_time() - checkpoint
    scenarios = []
    for effect in (1.0, 0.5, 0.25):
        rows = [row for row in plans if row["effect_fraction"] == effect]
        total = max(row["joint_total_N"] for row in rows) if all(row["joint_total_N"] is not None for row in rows) else None
        scenarios.append(dict(effect_fraction=effect, future_total_N=total, future_per_stratum_N=None if total is None else total // 2,
                              full_family_mean_calls_only_N=max(max(row["mean_total_N"], row["calls_total_N"]) for row in rows),
                              limiting_group_indices=[row["group_index"] for row in rows if row["joint_total_N"] == total],
                              old_15_label_pipeline_linear_CPU_hours=None if total is None else previous["old_pipeline_CPU_seconds"] * total / 512 / 3600))
    np.savez_compressed(output / "PILOT_MOMENTS.public.npz", **arrays)
    grid_record = {cohort: dict(thresholds=[str(value) for value in alphabet["thresholds"]], nominal_losses=[str(value) for value in alphabet["nominal_losses"]], grid_penalty=str(penalty)) for cohort, alphabet in alphabets.items()}
    save(output / "SOURCE_GRIDS.public.json", grid_record)
    bounds = {cohort: dict(fee_count=len(alphabets[cohort]["fees"]), loss_count=len(alphabets[cohort]["nominal_losses"]), maximum_nominal_fee=str(max(alphabets[cohort]["fees"])), input_error=str(alphabets[cohort]["input_error"]), operation_error=str(alphabets[cohort]["operation_error"]), envelope=str(envelope), loss_upper=str(upper[cohort])) for cohort in ("iid", "ood")}
    return dict(completed=True, planning_only=True, family_size=family, family_alpha=protocol["family_alpha"], per_coordinate_failure=protocol["per_coordinate_failure"], log_upper=str(logarithm),
                bounds=bounds, grid_sizes={cohort: len(alphabets[cohort]["thresholds"]) for cohort in cohorts}, grid_penalty=str(penalty), finite_tests=tests,
                input_pins={"v1_protocol": identity((base / "PROTOCOL.json").read_bytes()), "v2_numerics": numerics_pin, "v2_freeze": identity((base / "v2/run1/SOURCE_FREEZE.json").read_bytes()), "pilot_manifest": lower_version_protocol["saved_manifest"], "pilot_family": lower_version_protocol["saved_family"]},
                thresholds=previous["thresholds"], group_order=[{key: group[key] for key in ("cohort", "law", "label", "parent")} for group in groups], plans=plans, scenarios=scenarios,
                exact_moment_checks=exact_checks, parsed_saved_PMFs=4096, parsed_saved_atoms=atoms, pilot_worlds=512, phase_CPU_seconds=phases,
                aggregate_moments=identity((output / "PILOT_MOMENTS.public.npz").read_bytes()), source_grids=identity((output / "SOURCE_GRIDS.public.json").read_bytes()),
                current_population_qualification=False, future_success_probability_claim=False, primary_family_96_unchanged=True,
                new_worlds=0, new_Actor_calls=0, new_policy_PMFS=0, new_entropy=0, new_training_steps=0,
                cost_projection_scope="Historical15-label pipeline only; no measured future4-policy throughput or cloud price")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--saved-evaluation", type=Path, required=True)
    parser.add_argument("--generator-protocol", type=Path, required=True)
    parser.add_argument("--support-result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    output = options.output.resolve()
    require(output.is_relative_to(ROOT), "OUTPUT_SCOPE")
    output.mkdir(exist_ok=False)
    started, cpu_started = time.monotonic(), time.process_time()
    protocol = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    source_paths = {name: ROOT / name for name in ("plan.py", "alphabet.py", "PROTOCOL.json", "DESIGN.zh.md")}
    source_paths.update({"v1/plan.py": ROOT.parent / "plan.py", "v1/reference.py": ROOT.parent / "reference.py", "v1/PROTOCOL.json": ROOT.parent / "PROTOCOL.json", "v2/numerics.py": ROOT.parent / "v2/numerics.py"})
    sources = {name: path.read_bytes() for name, path in source_paths.items()}
    save(output / "SOURCE_FREEZE.json", dict(source_pins={name: identity(raw) for name, raw in sources.items()}, before_saved_PMF_access=True, input_protocol=identity(options.generator_protocol.read_bytes()), support_result=identity(options.support_result.read_bytes())))
    with (output / "SOURCE_SNAPSHOT.json.gz").open("xb") as stream:
        stream.write(gzip.compress(wire({name: raw.decode() for name, raw in sources.items()}), mtime=0))
    def exceeded(signum, frame):
        raise RuntimeError("RESOURCE_LIMIT")
    signal.signal(signal.SIGALRM, exceeded)
    signal.signal(signal.SIGXCPU, exceeded)
    signal.alarm(protocol["wall_limit_seconds"])
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["CPU_limit_seconds"], protocol["CPU_limit_seconds"] + 2))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    result = dict(completed=False)
    try:
        result = load_and_plan(options, protocol, output)
        require(all(path.read_bytes() == sources[name] for name, path in source_paths.items()), "SOURCE_CHANGED")
    except Exception as error:
        result.update(error_type=type(error).__name__, error_code=str(error), completed=False)
    finally:
        signal.alarm(0)
        result.update(CPU_seconds=time.process_time() - cpu_started, wall_seconds=time.monotonic() - started, source_freeze=identity((output / "SOURCE_FREEZE.json").read_bytes()), command_exit=0 if result["completed"] else 1)
        save(output / "RESULT.public.json", result)
        with (ROOT / "ATTEMPTS.public.jsonl").open("ab") as stream:
            stream.write(wire(dict(run=output.name, completed=result["completed"], CPU_seconds=result["CPU_seconds"], wall_seconds=result["wall_seconds"], error=result.get("error_code"), source_freeze=result["source_freeze"])))
    print(json.dumps({key: result.get(key) for key in ("completed", "error_code", "CPU_seconds", "wall_seconds", "scenarios")}, sort_keys=True))
    return result["command_exit"]


if __name__ == "__main__":
    raise SystemExit(main())
