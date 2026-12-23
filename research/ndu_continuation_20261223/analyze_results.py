"""Independently audit retained continuation results and regenerate their figure.

Example (the input bundle is the hash-checked original joint-digits archive):
  python analyze_results.py --input-bundle /path/hepta-ndu-joint-20261220

Reads experiment source only through git show at --source-ref, never by importing
mutable working-tree experiment modules. Does not fit, tune, or rerun generators.
"""
import argparse
import ast
import csv
import hashlib
import io
import json
import subprocess
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np

SOURCE_REF = "9b0495cb42b13068b5ff451d719f952c32cf27d3"
PREFIX = "research/ndu_continuation_20261223"
BASE, TEXT, IMAGE, BUDGET = 5792, 3200, 4928, 18000
FEE = 0.05 / 10000
ROUTES = ("", "T", "TI", "I", "IT")
METRICS = ("utility", "quality", "accuracy", "pixel_error", "macs")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def close(actual, expected, atol=1e-12):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=atol)


def load_npz(data):
    with np.load(io.BytesIO(data), allow_pickle=False) as source:
        return {key: source[key].copy() for key in source.files}


def frozen_source(repo, ref, name):
    return subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{PREFIX}/{name}"],
                          check=True, capture_output=True).stdout


def audit_rollouts(records, mode, policy, static_route, ids, arrays, seed, target, label):
    """Check selected actions, arithmetic, budget, samples and realized metrics."""
    if [row["id"] for row in records] != ids.tolist():
        raise AssertionError("Rollout input identity/order mismatch")
    width, margin = int(policy["width"]), float(policy["margin"])
    costs, route_counts, controller_total = [], Counter(), 0
    for record in records:
        spent, route = BASE, ""
        static_steps = list(static_route)
        previous_action = None
        previous_token = None
        for trace_index, entry in enumerate(record["trace"]):
            if len(route) >= 2 or previous_action == "":
                raise AssertionError("Unexpected trace after a terminal decision")
            if entry["spent_before"] != spent or not 0 <= entry["token"] < 10:
                raise AssertionError("Trace state or token mismatch")
            if previous_action == "I" and entry["token"] != previous_token:
                raise AssertionError("Image refinement changed the token")
            controller = width * (2 if not route else 1) if mode == "dynamic" else 0
            if entry["controller_macs"] != controller:
                raise AssertionError("Controller MAC charge mismatch")
            spent += controller
            controller_total += controller
            if mode == "dynamic":
                scores = np.asarray(entry["scores"], dtype=float)
                available = ("T", "I") if not route else (("I",) if route == "T" else ("T",))
                if scores.shape != (len(available),) or not np.isfinite(scores).all():
                    raise AssertionError("Invalid observed continuation scores")
                choice = int(np.argmax(scores))
                action = available[choice] if scores[choice] > margin else ""
            else:
                if entry["scores"] is not None:
                    raise AssertionError("Static schedule unexpectedly used a controller")
                action = static_steps.pop(0) if static_steps else ""
            if entry["action"] != (action or "STOP"):
                raise AssertionError("Observed action differs from deterministic score rule")
            action_cost = {"": 0, "T": TEXT, "I": IMAGE}[action]
            reserve = width if mode == "dynamic" and action and not route else 0
            if spent + action_cost + reserve > BUDGET:
                raise AssertionError("Reserved hard budget exceeded")
            spent += action_cost
            route += action
            previous_action, previous_token = action, entry["token"]
        if route not in ROUTES or record["route"] != route or record["macs"] != spent:
            raise AssertionError("Final route or cost differs from its trace")
        if not record["trace"] or (previous_action not in ("", None) and len(route) < 2):
            raise AssertionError("Incomplete selected path")
        if record["forced_stop"] != (len(route) == 2):
            raise AssertionError("Terminal route-depth flag mismatch")
        if previous_action != "T" and record["token"] != previous_token:
            raise AssertionError("Final non-text action changed token")
        if not 0 <= record["token"] < 10 or not 0 <= spent <= BUDGET:
            raise AssertionError("Invalid final token/budget")
        costs.append(spent)
        route_counts[route or "STOP"] += 1
    images = np.asarray([row["image"] for row in records], dtype=np.float32)
    tokens = np.asarray([row["token"] for row in records])
    costs = np.asarray(costs)
    if images.shape != (len(ids), 64) or not np.isfinite(images).all():
        raise AssertionError("Invalid output image")
    if ((images < 0) | (images > 1)).any():
        raise AssertionError("Output pixels outside unit interval")
    for suffix, value in (("image", images), ("token", tokens), ("macs", costs)):
        np.testing.assert_array_equal(value, arrays[f"seed{seed}_{mode}_sample_{suffix}"])
    pixel_weight = 1 + 3 * target
    error = (((images - target) ** 2) * pixel_weight).sum(-1) / pixel_weight.sum(-1)
    accuracy = tokens == label
    quality = accuracy * (1 - error)
    means = {"utility": float((quality - FEE * costs).mean()),
             "quality": float(quality.mean()), "accuracy": float(accuracy.mean()),
             "pixel_error": float(error.mean()), "macs": float(costs.mean())}
    return means, {"count": len(records), "min_macs": int(costs.min()),
                   "max_macs": int(costs.max()), "mean_macs": float(costs.mean()),
                   "controller_macs_total": controller_total,
                   "route_counts": dict(sorted(route_counts.items())),
                   "hard_budget": BUDGET, "all_traces_verified": True}


def figure(rows, result, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "svg.fonttype": "none"})
    seeds = list(result["seeds"])
    lookup = {(str(r["seed"]), r["method"]): r for r in rows}
    fig, axes = plt.subplots(2, 3, figsize=(15, 8.6), constrained_layout=True)
    x = np.arange(len(seeds))
    methods = (("static", "Validation-selected static", "#395775"),
               ("dynamic100", "Dynamic / 100 features", "#cf6445"),
               ("dynamic90", "Dynamic / 90 features", "#7a9e67"))
    for ax, metric, title in ((axes[0, 0], "utility", "Expected joint utility"),
                              (axes[1, 0], "accuracy", "Expected text accuracy"),
                              (axes[1, 1], "pixel_error", "Foreground-weighted pixel MSE"),
                              (axes[1, 2], "macs", "Expected linear-layer MACs")):
        for j, (method, label, color) in enumerate(methods):
            ax.bar(x + (j-1)*0.25, [lookup[s, method][metric] for s in seeds],
                   width=0.23, color=color, label=label)
        ax.set_xticks(x, seeds)
        ax.set_xlabel("Frozen generator seed")
        ax.set_title(title, loc="left", fontweight="bold")
        ax.grid(axis="y", alpha=0.2)
        ax.set_axisbelow(True)
    for ax, metric in ((axes[0, 0], "utility"), (axes[1, 0], "accuracy"),
                       (axes[1, 1], "pixel_error"), (axes[1, 2], "macs")):
        values = [lookup[s, method][metric] for s in seeds for method, _, _ in methods]
        pad = max((max(values)-min(values))*0.15, abs(np.mean(values))*0.01, 1e-8)
        ax.set_ylim(min(values)-pad, max(values)+pad)
    gap = np.array(result["primary_per_seed_gap"]) * 1000
    ax = axes[0, 1]
    ax.axhline(0, color="#666666", lw=0.8)
    ax.scatter(x, gap, color="#cf6445", s=55)
    mean = result["primary_mean_gap"] * 1000
    lo, hi = np.array(result["paired_image_bootstrap_95"]) * 1000
    ax.errorbar(3.3, mean, yerr=[[mean-lo], [hi-mean]], fmt="D", capsize=5,
                color="#202020", label="Image-paired bootstrap 95%")
    ax.set_xticks([0, 1, 2, 3.3], seeds + ["Mean"])
    ax.set_ylabel("Dynamic 100 − static (10⁻³ utility units)")
    direction = "all gaps negative" if (gap < 0).all() else "all gaps positive" if (gap > 0).all() else "mixed gaps"
    ax.set_title("Primary comparison: " + direction, loc="left", fontweight="bold")
    ax.grid(axis="y", alpha=0.2)
    ax = axes[0, 2]
    components = (("selection", 1, "Selection S", "#6b9c8e"),
                  ("mixture_loss", -1, "− mixture loss M", "#dda954"),
                  ("control_fee", -1, "− controller fee", "#a77599"))
    for j, (name, sign, label, color) in enumerate(components):
        vals = [sign*result["seeds"][s]["dynamic"]["100"]["decomposition"][name]*1000 for s in seeds]
        ax.bar(x+(j-1)*0.25, vals, width=0.23, color=color, label=label)
    ax.axhline(0, color="#666666", lw=0.8)
    ax.set_xticks(x, seeds)
    ax.set_ylabel("Contribution (10⁻³ utility units)")
    ax.set_title("Gap = S − M − controller fee", loc="left", fontweight="bold")
    ax.legend(fontsize=8, loc="lower left")
    ax.grid(axis="y", alpha=0.2)
    family = result.get("head_family", "additive")
    name = "V1 additive" if family == "additive" else "V2 token-conditioned"
    outcome = "retained negative result" if result["primary_mean_gap"] < 0 else "same-corpus result"
    fig.suptitle(name + " continuation heads | " + outcome, fontsize=16, fontweight="bold")
    dynamic_fallbacks = sum(int(value["fallback_dynamic"]) for value in result["seeds"].values())
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncol=3,
               title=f"360 reused test images, 3 frozen checkpoints. Validation fallback selects dynamic for {dynamic_fallbacks}/3.")
    fig.savefig(output/"utility_comparison.png", dpi=180)
    fig.savefig(output/"utility_comparison.svg")
    svg = output/"utility_comparison.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


def analyze(args):
    repo = Path(__file__).resolve().parents[2]
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    receipt = json.loads(args.receipt.read_bytes())
    raw = args.archive.read_bytes()
    entry = next(x for x in receipt["artifacts"] if x["name"] == args.archive.name)
    if len(raw) != entry["bytes"] or sha(raw) != entry["sha256"]:
        raise AssertionError("Cloud artifact identity mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None or len(set(archive.namelist())) != len(archive.namelist()):
            raise AssertionError("Invalid or duplicate ZIP member")
        data = {n: archive.read(n) for n in archive.namelist()}
    read = lambda name: json.loads(data["study_outputs/"+name])
    env, result, policies = read("environment.json"), read("results.json"), read("policies.json")
    source_checks = {}
    for name, expected in env["source_sha256"].items():
        actual = sha(frozen_source(repo, args.source_ref, name))
        if actual != expected:
            raise AssertionError(f"Executed source differs from frozen commit: {name}")
        source_checks[name] = actual
    if sha(frozen_source(repo, args.source_ref, "cloud_entry.py")) != receipt["source_sha256"]:
        raise AssertionError("Frozen cloud entry differs from executed payload")
    runner_ast = ast.parse(frozen_source(repo, args.source_ref, "runner.py"))
    run_function = next(n for n in runner_ast.body if isinstance(n, ast.FunctionDef) and n.name == "run")
    phase_calls = [(n.lineno, n.func.id) for n in ast.walk(run_function)
                   if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                   and n.func.id in ("train_and_select", "score_after_seal")]
    if [name for line, name in sorted(phase_calls)] != ["train_and_select", "score_after_seal"]:
        raise AssertionError("Frozen source does not select before scoring")
    seal, split = read("SELECTION_FIXED_BEFORE_TEST.json"), read("training_split.json")
    for name, field in (("policies.json", "policies_sha256"), ("training_split.json", "training_split_sha256")):
        if sha(data["study_outputs/"+name]) != seal[field]:
            raise AssertionError("Selection seal digest mismatch")
    if seal["test_data_read"] or not seal["selection_complete"] or split["test_read"]:
        raise AssertionError("Invalid selection-before-scoring metadata")
    if result["selection_sha256"] != seal["policies_sha256"]:
        raise AssertionError("Result does not bind selected policy")
    input_hashes = read("selection_inputs.json") | read("scoring_inputs.json")
    for name, digest in input_hashes.items():
        if sha((args.input_bundle/"data"/name).read_bytes()) != digest:
            raise AssertionError(f"Input bundle mismatch: {name}")
    train = load_npz((args.input_bundle/"data/train.npz").read_bytes())
    truth = load_npz((args.input_bundle/"data/test_targets.npz").read_bytes())
    validation = load_npz((args.input_bundle/"data/validation_inputs.npz").read_bytes())
    arrays = load_npz(data["study_outputs/per_input.npz"])
    ids = arrays["id"]
    np.testing.assert_array_equal(ids, truth["id"])
    if len(ids) != 360 or len(set(ids.tolist())) != 360:
        raise AssertionError("Test population mismatch")
    child, root = np.array(split["child_ids"]), np.array(split["root_ids"])
    order = np.random.default_rng(20261223).permutation(np.argsort(train["id"]))
    np.testing.assert_array_equal(child, train["id"][order[:539]])
    np.testing.assert_array_equal(root, train["id"][order[539:]])
    if len(child) != 539 or len(root) != 539 or set(child)&set(root):
        raise AssertionError("Child/root training split is not disjoint")
    if set(train["id"])&set(ids) or set(validation["id"])&set(ids) or set(train["id"])&set(validation["id"]):
        raise AssertionError("Training, validation and test identities overlap")
    rows, deltas, rollouts, selection_checks = [], [], {}, {}
    for seed in sorted(result["seeds"]):
        selected, reported = policies[seed], result["seeds"][seed]
        if selected != read(f"selection_{seed}.json") or reported != read(f"result_{seed}.json"):
            raise AssertionError("Per-seed records differ from aggregate records")
        checkpoint = args.input_bundle/f"run/training/seed_{seed}/joint.npz"
        if sha(checkpoint.read_bytes()) != selected["checkpoint_sha256"]:
            raise AssertionError("Frozen generator checkpoint mismatch")
        static_route = max(ROUTES, key=lambda r: selected["static"][r]["utility"])
        if static_route != selected["static_route"] or static_route != reported["static_route"]:
            raise AssertionError("Static schedule was not validation-selected")
        family = selected.get("head_family", "additive")
        if family not in ("additive", "token-conditioned") or family != result.get("head_family", "additive"):
            raise AssertionError("Policy head family mismatch")
        selection_checks[seed] = {"static_route": static_route, "head_family": family, "widths": {}}
        for width in ("100", "90"):
            grid = selected["validation"][width]
            best = max(range(len(grid["candidates"])), key=lambda k: grid["candidates"][k]["utility"])
            candidate = grid["candidates"][best]
            if len(grid["candidates"]) != 9 or best != grid["selected_index"]:
                raise AssertionError("Candidate selection differs from validation argmax")
            policy = selected["policies"][width]
            if (policy["ridge"],policy["margin"]) != (candidate["ridge"],candidate["margin"]):
                raise AssertionError("Selected policy hyperparameters mismatch")
            scalar_count = 0
            for head_name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
                head = policy[head_name]
                weight, bias = np.asarray(head["weight"]), np.asarray(head["bias"])
                prefix = (10,) if family == "token-conditioned" else ()
                if weight.shape != prefix+(int(width), outputs) or bias.shape != prefix+(outputs,):
                    raise AssertionError("Frozen policy coefficient-bank shape mismatch")
                if not np.isfinite(weight).all() or not np.isfinite(bias).all():
                    raise AssertionError("Nonfinite frozen policy coefficients")
                scalar_count += weight.size + bias.size
            if "coefficient_scalar_count" in selected and scalar_count != selected["coefficient_scalar_count"][width]:
                raise AssertionError("Reported parameter storage differs from retained coefficient banks")
            selection_checks[seed]["widths"][width] = {"selected_index": best,
                "ridge": policy["ridge"], "margin": policy["margin"], "candidate_count": 9,
                "coefficient_scalar_count": int(scalar_count), "coefficient_bytes_float64": int(scalar_count)*8}
        primary_grid = selected["validation"]["100"]
        fallback_dynamic = primary_grid["candidates"][primary_grid["selected_index"]]["utility"] > selected["static"][static_route]["utility"]
        if fallback_dynamic != selected["fallback_dynamic"] or fallback_dynamic != reported["fallback_dynamic"]:
            raise AssertionError("Fallback choice differs from validation comparison")
        fallback = reported["dynamic"]["100"] if fallback_dynamic else reported["static"]
        if reported["fallback"] != fallback:
            raise AssertionError("Reported fallback metrics mismatch")
        for key, method, expected in (("static", "static", reported["static"]),
                                     ("width100", "dynamic100", reported["dynamic"]["100"]),
                                     ("width90", "dynamic90", reported["dynamic"]["90"])):
            means = {}
            for metric in METRICS:
                values = arrays[f"seed{seed}_{key}_{metric}"]
                if values.shape != (360,) or not np.isfinite(values).all():
                    raise AssertionError("Invalid per-input score array")
                means[metric] = float(values.mean())
                close(means[metric], expected[metric])
            close(arrays[f"seed{seed}_{key}_utility"], arrays[f"seed{seed}_{key}_quality"]-FEE*arrays[f"seed{seed}_{key}_macs"])
            if max(arrays[f"seed{seed}_{key}_macs"]) > BUDGET:
                raise AssertionError("Expected MAC budget exceeded")
            rows.append(dict(seed=seed, method=method, **means))
            if key != "static":
                d = expected["decomposition"]
                close(d["gap"], d["selection"]-d["mixture_loss"]-d["control_fee"])
                close(d["gap"], expected["utility"]-reported["static"]["utility"])
                close(d["residual"], 0)
                rows[-1].update({k:d[k] for k in ("selection","mixture_loss","control_fee","gap")})
        rows.append(dict(seed=seed, method="validation_fallback", **{m:fallback[m] for m in METRICS}))
        deltas.append(arrays[f"seed{seed}_width100_utility"]-arrays[f"seed{seed}_static_utility"])
        actual = read(f"rollouts_{seed}.json")
        rollouts[seed] = {}
        for mode in ("dynamic", "static"):
            means, verification = audit_rollouts(actual[mode], mode, selected["policies"]["100"], static_route,
                ids, arrays, seed, truth["target"], truth["label"])
            rollouts[seed][mode] = verification
            for metric in ("utility", "accuracy", "pixel_error"):
                close(means[metric], reported[f"sampled_{mode}"][metric], atol=1e-7)
            if verification["route_counts"] != {k:v for k,v in reported[f"sampled_{mode}"]["routes"].items() if v}:
                raise AssertionError("Sampled route counts mismatch")
            rows.append(dict(seed=seed, method="sampled_"+mode, **means))
    stacked = np.stack(deltas)
    paired = stacked.mean(0)
    rng = np.random.default_rng(2026122301)
    bootstrap = paired[rng.integers(len(ids),size=(5000,len(ids)))].mean(1)
    interval = np.quantile(bootstrap,[.025,.975]).tolist()
    close(stacked.mean(1), result["primary_per_seed_gap"])
    close(paired.mean(), result["primary_mean_gap"])
    close(interval, result["paired_image_bootstrap_95"])
    method_means = {}
    for method in sorted({row["method"] for row in rows}):
        selected_rows = [row for row in rows if row["method"] == method]
        method_means[method] = {m:float(np.mean([r[m] for r in selected_rows])) for m in METRICS}
        rows.append(dict(seed="mean", method=method, **method_means[method]))
    primary = [result["seeds"][seed]["dynamic"]["100"]["decomposition"] for seed in result["seeds"]]
    summary = dict(schema="hepta.ndu.continuation.independent-analysis.v1", source_ref=args.source_ref,
        executed_source_sha256=source_checks, archive_sha256=sha(raw), archive_bytes=len(raw),
        head_family=result.get("head_family", "additive"),
        verification_status="passed", validations=["cloud artifact bytes/hash and ZIP CRC", "executed source matches git object",
        "sealed policy and training split bytes; frozen run selects before scoring", "input and generator identities", "disjoint train/validation/test IDs",
        "54 validation candidate records and selected argmaxes; retained coefficient-bank dimensions and storage", "per-input score means and cost identities",
        "recomputed image-paired bootstrap", "2160 selected-path score/action/MAC/budget traces", "sampled output and metric reproduction"],
        image_count=len(ids), generator_seed_count=len(result["seeds"]), actual_rollout_count=sum(v["count"] for r in rollouts.values() for v in r.values()),
        primary_mean_gap=float(paired.mean()), primary_per_seed_gap=stacked.mean(1).tolist(), paired_image_bootstrap_95=interval,
        bootstrap_unit="image paired across the same three frozen checkpoints; not a new-corpus uncertainty interval",
        method_means=method_means, decomposition_mean={k:float(np.mean([d[k] for d in primary])) for k in ("selection","mixture_loss","control_fee","gap","residual")},
        selection=selection_checks, actual_rollouts=rollouts,
        scope="Same previously used digits corpus; fixed generators; analytic expected scores and separate real selected-path samples. No held-out novelty claim.",
        seal_scope="Exact sealed bytes and executed source call order checked; external timestamp or public preregistration chronology is not inferred from this seal.")
    (output/"analysis_summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    fields = ["seed","method",*METRICS,"selection","mixture_loss","control_fee","gap"]
    with (output/"metrics.csv").open("w",newline="") as handle:
        writer=csv.DictWriter(handle,fieldnames=fields,lineterminator="\n");writer.writeheader();writer.writerows(rows)
    figure(rows,result,output)
    return summary


if __name__ == "__main__":
    study=Path(__file__).resolve().parent
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-bundle",type=Path,required=True)
    parser.add_argument("--archive","--artifact",type=Path,default=study/"evidence/v1/continuation_results.zip")
    parser.add_argument("--receipt",type=Path,default=study/"evidence/v1/public_execution_receipt.json")
    parser.add_argument("--source-ref",default=SOURCE_REF)
    parser.add_argument("--output-dir","--output",type=Path,default=study/"evidence/v1")
    result=analyze(parser.parse_args())
    print(json.dumps({k:result[k] for k in ("verification_status","primary_mean_gap","paired_image_bootstrap_95","actual_rollout_count")},indent=2))
