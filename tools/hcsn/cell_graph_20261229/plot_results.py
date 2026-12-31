"""Verify and plot the archived synthetic graph experiment without regenerating it."""

import argparse
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import platform
import zipfile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

from gain_bounds import GainBound, GainMode, check_trace


SOURCES = ("gain_bounds.py", "qualify.py", "test_gain_bounds.py", "build_hia.py")
SEEDS = (0, 1, 17, 97)
DELAYS = (0, 1, 3, 9)
SCHEDULES = ("synchronous", "round_robin")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def comparison_bound(delay, schedule):
    """The two fixed gain modes declared by PROTOCOL.md and frozen qualify.py."""
    modes = []
    for diagonal, neighbor, offset in (("1/2", "1/4", 1), ("5/8", "1/8", -1)):
        matrix = [[Fraction(0) for _ in range(7)] for _ in range(7)]
        for i in range(7):
            matrix[i][i] = Fraction(diagonal)
            matrix[i][(i + offset) % 7] = Fraction(neighbor)
        modes.append(GainMode(matrix, [9] * 7))
    return GainBound([1] * 7, modes, "3/4", max_delay=delay,
                     sweep_steps=1 if schedule == "synchronous" else 7)


def verify_archive(archive):
    directory = archive.parent
    collection = json.loads((directory / "COLLECTION.json").read_text())
    freeze = json.loads((directory / "SOURCE_FREEZE.json").read_text())
    manifest = json.loads((directory / "SOURCE_MANIFEST.json").read_text())
    raw = archive.read_bytes()
    require(identity(raw) == collection["files"][archive.name], "archive identity mismatch")
    offset = 0
    for chunk in collection["zip_chunk_manifest"]:
        require(chunk["offset"] == offset, "noncontiguous archive collection")
        offset = chunk["next_offset"]
        require(identity(raw[chunk["offset"]:offset])["sha256"] == chunk["chunk_sha256"],
                "archive chunk identity mismatch")
        require(chunk["eof"] == (offset == len(raw)), "archive EOF mismatch")
    require(offset == len(raw), "incomplete archive collection")
    require(manifest == freeze["files"], "source manifest differs from submission freeze")
    for name in SOURCES:
        require(identity(Path(__file__).with_name(name).read_bytes()) == manifest[name],
                f"current frozen source mismatch: {name}")
    submitted = gzip.decompress((directory / "submitted_source.py.gz").read_bytes())
    require(identity(submitted) == {"bytes": freeze["submission_bytes"],
                                   "sha256": freeze["submission_sha256"]},
            "submission wrapper identity mismatch")

    groups = {(delay, schedule): [] for delay in DELAYS for schedule in SCHEDULES}
    runs = []
    transitions = updates = 0
    with zipfile.ZipFile(archive) as packed:
        require(packed.testzip() is None, "ZIP CRC check failed")
        result = json.loads(packed.read("graph_result/RESULT.json"))
        require(result == json.loads((directory / "RESULT.json").read_text()),
                "loose result differs from archived result")
        require(json.loads(packed.read("graph_result/SOURCE_MANIFEST.json")) == manifest,
                "archived source manifest mismatch")
        expected_cases = {(seed, delay, schedule) for seed in SEEDS
                          for delay in DELAYS for schedule in SCHEDULES}
        cases = [(r["seed"], r["max_delay"], r["schedule"]) for r in result["results"]]
        require(len(cases) == len(expected_cases) and set(cases) == expected_cases,
                "missing, duplicated or unexpected experiment case")
        names = {f"graph_result/{r['trace']}" for r in result["results"]}
        names.update(("graph_result/RESULT.json", "graph_result/SOURCE_MANIFEST.json"))
        require(len(packed.namelist()) == 34 and set(packed.namelist()) == names,
                "unexpected or duplicated archive entry")
        for row in result["results"]:
            compressed = packed.read(f"graph_result/{row['trace']}")
            require(identity(compressed)["sha256"] == row["packed_sha256"],
                    f"compressed trace mismatch: {row['trace']}")
            payload = gzip.decompress(compressed)
            require(identity(payload) == {"bytes": row["trace_bytes"],
                                          "sha256": row["trace_sha256"]},
                    f"uncompressed trace mismatch: {row['trace']}")
            trace = json.loads(payload)
            bound = comparison_bound(row["max_delay"], row["schedule"])
            checked = check_trace(bound, trace["initial_history"], trace["events"])
            require(checked == row["check"], f"rechecked trace differs: {row['trace']}")
            require(checked["transitions"] == 420, "unexpected trace length")
            initial = bound.initial_excess(trace["initial_history"])
            states = [trace["initial_history"][-1]] + [e[3] for e in trace["events"]]
            observed = np.array([max(state) for state in states], dtype=float)
            envelope = np.array([float(bound.envelope(initial, t))
                                 for t in range(len(states))])
            groups[row["max_delay"], row["schedule"]].append((observed, envelope))
            transitions += len(trace["events"])
            updates += sum(len(event[1]) for event in trace["events"])
            runs.append({key: row[key] for key in
                         ("seed", "max_delay", "schedule", "trace", "trace_bytes",
                          "trace_sha256", "packed_sha256")})
        totals = {"runs": len(runs), "transitions": transitions, "coordinate_updates": updates}
        require(totals == {"runs": 32, "transitions": 13440, "coordinate_updates": 53760},
                "unexpected recomputed totals")
        require(all(result[key] == value == collection[key] for key, value in totals.items()),
                "reported totals differ from actual traces")
        require(result["common_contraction"] == "3/4"
                and result["normalized_disturbance_bound"] == "9"
                and result["steady_radius"] == "36" and result["all_checked"] is True
                and result["native_execution"] is False
                and result["rsi_improvement_established"] is False,
                "qualification scope differs from fixed plotting protocol")
    audit = {"schema": "hepta.cell.graph-plot-audit.v1", "archive": identity(raw),
             "source_files": manifest, "submission": identity(submitted), **totals,
             "archive_entries": 34, "all_traces_rechecked": True, "traces": runs,
             "scope": "synthetic conditional bound; no production or RSI claim"}
    return groups, audit


def plot(groups, output, archive_sha):
    plt.rcParams.update({"font.size": 11, "axes.titlesize": 13, "axes.labelsize": 11,
                         "svg.hashsalt": archive_sha, "savefig.facecolor": "white"})
    colors = {"synchronous": "#1677a6", "round_robin": "#c46716"}
    figure, axes = plt.subplots(2, 2, figsize=(13, 9), sharex=True, sharey=True)
    time = np.arange(421)
    final = []
    for axis, delay in zip(axes.flat, DELAYS):
        for schedule in SCHEDULES:
            samples = groups[delay, schedule]
            observed = np.stack([sample[0] for sample in samples])
            envelope = samples[0][1]
            require(all(np.array_equal(envelope, sample[1]) for sample in samples),
                    "seed envelopes differ; a single displayed bound would be ambiguous")
            low, median, high = observed.min(axis=0), np.median(observed, axis=0), observed.max(axis=0)
            color = colors[schedule]
            axis.fill_between(time, low, high, color=color, alpha=0.20, linewidth=0)
            axis.plot(time, median, color=color, linewidth=1.8)
            axis.step(time, envelope, where="post", color=color, linestyle="--", linewidth=1.3)
            final.append({"max_delay": delay, "schedule": schedule,
                          "final_median": float(median[-1]), "final_min": float(low[-1]),
                          "final_max": float(high[-1]), "final_bound": float(envelope[-1])})
        axis.axhline(36, color="#626974", linestyle=":", linewidth=1.4)
        axis.set_title(f"Maximum delay D = {delay}", loc="left", pad=10)
        axis.set_yscale("log")
        axis.set_ylim(10, 2e8)
        axis.set_xlim(0, 420)
        axis.set_xticks([0, 70, 140, 210, 280, 350, 420])
        axis.grid(which="major", color="#dbe0e5", linewidth=0.7)
        axis.spines[["top", "right"]].set_visible(False)
    figure.suptitle("Synthetic asynchronous comparison graphs", fontsize=19, y=0.98)
    figure.text(0.5, 0.936,
                "7 coordinates  |  q = 0.75  |  R = 9  |  32 archived trajectories  |  420 transitions each",
                ha="center", fontsize=11, color="#485260")
    figure.supxlabel("Transition index t (not elapsed time or matched compute)", y=0.132)
    figure.supylabel("Maximum normalized error  max_i e_i(t) / w_i  (log scale)", x=0.025)
    handles = [Line2D([], [], color=colors["synchronous"], linewidth=1.8,
                      label="Synchronous median (B = 1)"),
               Line2D([], [], color=colors["round_robin"], linewidth=1.8,
                      label="Round-robin median (B = 7)"),
               Patch(facecolor="#7f8994", alpha=0.25, label="Four-seed min-max range"),
               Line2D([], [], color=colors["synchronous"], linestyle="--",
                      label="Synchronous conditional bound"),
               Line2D([], [], color=colors["round_robin"], linestyle="--",
                      label="Round-robin conditional bound"),
               Line2D([], [], color="#626974", linestyle=":", label="Steady radius S = 36")]
    figure.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.043),
                  ncol=3, frameon=False, fontsize=10)
    figure.text(0.5, 0.017,
                "Conditional bound for a synthetic recurrence; no deployed-Cell, learning-gain or RSI claim."
                "  Shading is not a confidence interval.",
                ha="center", fontsize=9, color="#485260")
    figure.subplots_adjust(left=0.095, right=0.98, top=0.88, bottom=0.20,
                           hspace=0.29, wspace=0.14)
    output.mkdir(parents=True, exist_ok=True)
    files = {}
    for extension in ("png", "svg"):
        path = output / f"asynchronous_gain_envelopes.{extension}"
        metadata = {"Date": None} if extension == "svg" else None
        figure.savefig(path, dpi=180, metadata=metadata)
        files[path.name] = identity(path.read_bytes())
    plt.close(figure)
    return files, final


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    groups, audit = verify_archive(args.archive)
    files, final = plot(groups, args.output_dir, audit["archive"]["sha256"])
    audit.update({"plotter": identity(Path(__file__).read_bytes()), "artifacts": files,
                  "final_values": final, "python": platform.python_version(),
                  "matplotlib": matplotlib.__version__, "numpy": np.__version__,
                  "summary_statistic": "pointwise median and min-max of seeds 0, 1, 17, 97",
                  "plot_only_float_conversion": True, "trajectories_regenerated": False})
    (args.output_dir / "PLOT_AUDIT.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(json.dumps({"archive": audit["archive"], "runs_verified": audit["runs"],
                      "transitions_verified": audit["transitions"], "artifacts": files}, indent=2))
