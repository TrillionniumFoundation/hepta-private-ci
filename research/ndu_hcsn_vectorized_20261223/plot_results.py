"""Regenerate the complete recorded forward timing figure without running a model."""
import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import ScalarFormatter
import numpy as np

ROOT = Path(__file__).resolve().parent
OUTER_SHA = "22feae5ebd8cb1261bc9f41ad879b202f36d04954b8780b0e8ec03c5d7dfbcdf"
INNER_SHA = "4af9f351de20ee836dd0f3d943e9aaaf04108c5633285f5903319adedd341a1d"
ROLES = ("reference", "candidate")
BATCHES = (1, 32, 128)
COLORS = {"reference": "#4b5563", "candidate": "#087f8c"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_records(path, audit_path):
    raw = path.read_bytes()
    if len(raw) != 15611819 or sha(raw) != OUTER_SHA:
        raise ValueError("The exact original Colab envelope is required")
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        inner = outer.read("scientific_results.zip")
    if len(inner) != 15582683 or sha(inner) != INNER_SHA:
        raise ValueError("The original inner scientific ZIP differs")
    with zipfile.ZipFile(io.BytesIO(inner)) as archive:
        raw_timings = archive.read("BENCHMARK_RESULTS.json")
        benchmark = json.loads(raw_timings)
        setup = json.loads(archive.read("SETUP_TIMINGS.json"))
        environment = json.loads(archive.read("environment_after.json"))
        protocol = json.loads(archive.read("candidate_source/QUALIFICATION_PROTOCOL.json"))
    audit_raw = audit_path.read_bytes()
    audit = json.loads(audit_raw)
    if not audit["passed"] or not audit["independent_numeric_passed"] or audit["archive_sha256"] != INNER_SHA:
        raise ValueError("A passing independent audit of this exact inner archive is required")
    expected = {f"timed/round_{repeat}/{seed}/{arm}/batch_{batch}"
                for repeat in range(3) for seed in [1103, 2207, 3301]
                for arm in ["phase_fixed", "phase_trainable"] for batch in BATCHES}
    rows = benchmark["timed"]
    if len(rows) != 54 or {r["case"] for r in rows} != expected or len(benchmark["warmup"]) != 6:
        raise ValueError("The complete prescribed paired timings are required")
    if not benchmark["passed"] or not all(r["passed"] for r in rows+benchmark["warmup"]):
        raise ValueError("A numerical gate failed; this success figure cannot be generated")
    for row in rows+benchmark["warmup"]:
        if any(row["timings"][role]["wall_ns"] <= 0 or row["timings"][role]["error"] is not None for role in ROLES):
            raise ValueError("A recorded full forward call failed")
    return benchmark, setup, environment, protocol, audit, sha(audit_raw), sha(raw_timings)


def summarize(benchmark):
    summaries = []
    for batch in BATCHES:
        rows = [row for row in benchmark["timed"] if row["batch_size"] == batch]
        if len(rows) != 18 or any(row["rows"] != batch for row in rows):
            raise ValueError("Paired call/row count differs")
        wall = {role: sum(row["timings"][role]["wall_ns"] for row in rows)/1e9 for role in ROLES}
        cpu = {role: sum(row["timings"][role]["cpu_ns"] for row in rows)/1e9 for role in ROLES}
        means = {role: wall[role]*1000/(18*batch) for role in ROLES}
        ratio = wall["reference"]/wall["candidate"]
        saved = next(row for row in benchmark["summary"] if row["batch_size"] == batch)
        if (not math.isclose(ratio, saved["reference_over_candidate_factor"], rel_tol=1e-12, abs_tol=1e-12)
                or any(not math.isclose(means[role], saved["mean_ms_per_row"][role],
                                      rel_tol=1e-12, abs_tol=1e-12) for role in ROLES)):
            raise ValueError("Recomputed timing summary differs from the complete record")
        summaries.append(dict(batch_size=batch, paired_calls=18, row_executions_per_implementation=18*batch,
            total_wall_seconds=wall, total_cpu_seconds=cpu, mean_ms_per_row=means,
            reference_over_candidate_factor=ratio, candidate_wall_change_fraction=wall["candidate"]/wall["reference"]-1,
            first_in_pair_counts={role: sum(row["order"][0] == role for row in rows) for role in ROLES}))
    return summaries


def write_csv(path, benchmark):
    columns = ["case", "seed", "arm", "round", "batch_size", "rows", "first_implementation",
               "reference_wall_ns", "candidate_wall_ns", "reference_cpu_ns", "candidate_cpu_ns",
               "reference_ms_per_row", "candidate_ms_per_row", "reference_over_candidate_ratio", "numerical_passed"]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for record in benchmark["timed"]:
            row = {name: record[name] for name in ["case", "seed", "arm", "round", "batch_size", "rows"]}
            row.update(first_implementation=record["order"][0], numerical_passed=record["passed"])
            for role in ROLES:
                row[role+"_wall_ns"] = record["timings"][role]["wall_ns"]
                row[role+"_cpu_ns"] = record["timings"][role]["cpu_ns"]
                row[role+"_ms_per_row"] = record["timings"][role]["wall_ns"]/1e6/record["rows"]
            row["reference_over_candidate_ratio"] = row["reference_wall_ns"]/row["candidate_wall_ns"]
            writer.writerow(row)


def make_figure(benchmark, summaries, environment, output):
    matplotlib.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False, "svg.hashsalt": OUTER_SHA})
    fig, (cost, speed) = plt.subplots(1, 2, figsize=(11.4, 6.4))
    fig.subplots_adjust(left=.075, right=.98, bottom=.29, top=.80, wspace=.27)
    fig.suptitle("Phase forward on one Colab CPU allocation", fontsize=17, fontweight="bold", y=.96)
    fig.text(.5, .90, "All 54 prescribed pairs | Complete trace construction included | No training measurement",
             ha="center", color="#4b5563", fontsize=10)
    for index, summary in enumerate(summaries):
        batch = summary["batch_size"]
        rows = [row for row in benchmark["timed"] if row["batch_size"] == batch]
        jitter = np.linspace(-.065, .065, len(rows))
        for j, row in enumerate(rows):
            values = [row["timings"][role]["wall_ns"]/1e6/batch for role in ROLES]
            xs = np.array([index-.14, index+.14])+jitter[j]
            cost.plot(xs, values, color="#c4cbd1", linewidth=.65, alpha=.8, zorder=1)
            for x, value, role in zip(xs, values, ROLES):
                cost.scatter(x, value, s=20, color=COLORS[role], alpha=.55, edgecolors="none", zorder=2)
            ratio = row["timings"]["reference"]["wall_ns"]/row["timings"]["candidate"]["wall_ns"]
            speed.scatter(index+jitter[j]*2, ratio, s=25, color="#6b7280", alpha=.65, edgecolors="none")
        for offset, role in [(-.14, "reference"), (.14, "candidate")]:
            cost.scatter(index+offset, summary["mean_ms_per_row"][role], marker="D", s=64,
                         color=COLORS[role], edgecolors="white", linewidth=.8, zorder=4)
        color = "#b42318" if summary["candidate_wall_change_fraction"] > 0 else "#087f8c"
        speed.scatter(index, summary["reference_over_candidate_factor"], marker="D", s=88,
                      color=color, edgecolors="white", linewidth=.9, zorder=4)
    cost.set_title("Wall time per row\nEach line connects one recorded pair", loc="left", fontsize=11)
    cost.set_ylabel("Milliseconds per row (log scale)")
    cost.set_yscale("log"); cost.set_yticks([.1, .2, .5, 1, 2, 5, 10, 20])
    cost.yaxis.set_major_formatter(ScalarFormatter())
    speed.set_title("Scalar wall time / vector wall time\nDiamonds use summed durations", loc="left", fontsize=11)
    speed.set_ylabel("Ratio (log scale; above 1 favors vector)")
    speed.set_yscale("log"); speed.set_yticks([.25, .5, 1, 2, 5, 10, 20, 40, 80])
    speed.yaxis.set_major_formatter(ScalarFormatter())
    speed.axhline(1, color="#9ca3af", linestyle="--", linewidth=1)
    for axis in (cost, speed):
        axis.set_xlim(-.45, 2.45); axis.grid(axis="y", which="major", alpha=.18)
        axis.set_xticks(range(3), [str(batch) for batch in BATCHES]); axis.set_xlabel("Batch size")
    speed.set_xticks(range(3), [f"{batch}\n{row['reference_over_candidate_factor']:.3f}x"
                              for batch, row in zip(BATCHES, summaries)])
    handles = [Line2D([], [], marker="o", linestyle="", color=COLORS[role],
                     label=label, markersize=5) for role, label in
               [("reference", "Original scalar forward"), ("candidate", "Vectorized forward")]]
    handles.append(Line2D([], [], marker="D", linestyle="", color="#111827", label="Aggregate of all 18 pairs", markersize=6))
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .11), ncol=3, frameon=False)
    caption = (f"Batch 1: vector wall time {summaries[0]['candidate_wall_change_fraction']:+.2%}. "
               f"Batch 32: {summaries[1]['reference_over_candidate_factor']:.3f}x. "
               f"Batch 128: {summaries[2]['reference_over_candidate_factor']:.3f}x.")
    fig.text(.5, .078, caption,
             ha="center", fontsize=10, color="#1f2937")
    threads = sorted({row['num_threads'] for row in environment['observed_threadpools']})
    fig.text(.5, .036, "18 pairs per batch = 3 seeds x 2 phase arms x 3 rounds. Repeated rows; no confidence intervals.\n"
             f"{environment['cpu_models'][0]}; NumPy {environment['dependencies']['numpy']}; BLAS threads {threads}. Setup/warmups separate.",
             ha="center", fontsize=8.5, color="#4b5563")
    fig.savefig(output/"forward_timing.png", dpi=180, facecolor="white")
    svg = output/"forward_timing.svg"
    fig.savefig(svg, facecolor="white", metadata={"Date": None})
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines())+"\n")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--audit", type=Path, default=ROOT/"evidence/cloud_benchmark/independent_audit.json")
    parser.add_argument("--output", type=Path, default=ROOT/"evidence/cloud_benchmark")
    args = parser.parse_args()
    benchmark, setup, environment, protocol, audit, audit_sha, timing_sha = read_records(args.archive, args.audit)
    summaries = summarize(benchmark)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output/"timing_pairs.csv", benchmark)
    make_figure(benchmark, summaries, environment, args.output)
    receipt = dict(schema="hepta.ndu.hcsn-vectorized.recorded-timing-plot.v1", source_sha256=sha(Path(__file__).read_bytes()),
        original_outer_archive_sha256=OUTER_SHA, original_scientific_archive_sha256=INNER_SHA,
        benchmark_record_sha256=timing_sha, independent_audit_sha256=audit_sha,
        independent_checker_sha256=audit["checker_sha256"], summaries=summaries, setup_seconds=setup,
        warmup_pairs=6, warmup_total_wall_seconds={role: sum(r["timings"][role]["wall_ns"]
            for r in benchmark["warmup"])/1e9 for role in ROLES}, actual_execution_environment=environment,
        plot_environment=dict(numpy=np.__version__, matplotlib=matplotlib.__version__),
        all_recorded_pairs_included=True, independent_confidence_intervals=False,
        model_or_timing_reexecuted=False,
        scope="Only full-trace forward on the frozen rows/checkpoints and observed CPU process; no VJP or training speed claim.",
        artifacts={name: dict(bytes=(args.output/name).stat().st_size, sha256=sha((args.output/name).read_bytes()))
                   for name in ["timing_pairs.csv", "forward_timing.png", "forward_timing.svg"]})
    (args.output/"plots.json").write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps(dict(passed=True, paired_calls=len(benchmark["timed"]), summaries=summaries), indent=2))


if __name__ == "__main__":
    main()
