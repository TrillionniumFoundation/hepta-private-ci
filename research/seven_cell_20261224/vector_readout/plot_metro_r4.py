"""Render saved R4 evidence only: no model imports, fitting, scoring or timing.

Run from any directory: python plot_metro_r4.py
The three original JSON files are read as bytes and checked unchanged at exit.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.text import Text
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter


INPUTS = ("metro_r4_selection.json", "metro_r4_final.json", "metro_r4_costs.json")
BASELINE = "previous_week"
CANDIDATE = "s1_n1_p0_c1"
FAMILY = "s1_n1_p0"
BLUE, ORANGE = "#2366A2", "#D16D27"
BETTER, WORSE = "#18736B", "#BD5348"


def identity(path: Path, payload: bytes | None = None) -> dict:
    payload = path.read_bytes() if payload is None else payload
    return {"file": path.name, "bytes": len(payload), "sha256": sha256(payload).hexdigest()}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def build_figure(results: Path, output: Path) -> dict:
    raw = {name: (results / name).read_bytes() for name in INPUTS}
    selection, final, costs = (json.loads(raw[name]) for name in INPUTS)
    require(selection["candidate"] == CANDIDATE, "Unexpected frozen candidate")
    require(selection["baseline"] == selection["adopted"] == BASELINE, "Unexpected adoption")
    require(final["actual_adoption"]["name"] == BASELINE, "Final adoption disagrees")
    require(final["prespecified_source_development_positive"] is False, "Unexpected R4 outcome")
    require(final["independent_project_unseen_confirmation"] is False, "Unexpected confirmation scope")
    methods = selection["tie_order"]  # Saved fixed order; never sort by observed loss.
    expected = {"persistence", "previous_day", "previous_week", "fit_mean"}
    expected |= {f"s{s}_n{n}_p{p}_c{c}" for s in (0, 1) for n in (0, 1)
                 for p in (0, 1) for c in (0, 1)}
    require(len(methods) == 20 and set(methods) == expected, "Incomplete fixed method order")
    require(set(selection["scores"]) == set(final["scores"]) == expected, "Incomplete scores")
    nmse = {split: [record["scores"][m]["normalized_mse"] for m in methods]
            for split, record in (("selection", selection), ("final", final))}
    require(all(math.isfinite(v) and v > 0 for values in nmse.values() for v in values),
            "NMSE log axis requires finite positive saved values")

    stream = costs[FAMILY]["complete_stream"]
    baseline_cost = costs["selected_baseline"]
    require(stream["raw_rows"] == baseline_cost["raw_hours"] == 7941, "Selection clocks disagree")
    require(baseline_cost["name"] == BASELINE, "Wrong baseline cost record")
    require(len(baseline_cost["samples"]) == 5, "Unexpected baseline repetitions")
    backends = ("numpy_float64", "native_batch", "native_scalar")
    cost_ns = [baseline_cost["median_complete_stream_ns"]]
    for name in backends:
        path = stream["paths"][name]
        require(len(path["samples"]) == 5, "Unexpected candidate repetitions")
        require(all(s["raw_rows_including_non_endpoints"] == 7941 and s["endpoints"] == 426
                    for s in path["samples"]), "Timing does not cover the same clock/endpoints")
        cost_ns.append(path["median_ns"]["complete_stream_ns"])
    require(all(math.isfinite(v) and v > 0 for v in cost_ns), "Invalid saved stream costs")
    cost_ms = [value / 1_000_000 for value in cost_ns]

    weeks = final["weekly_paired"]
    require(len(weeks) == 85 and sum(w["windows"] for w in weeks) == 1866, "Wrong final coverage")
    dates = [date.fromisocalendar(int(w["week"][:4]), int(w["week"][-2:]), 1) for w in weeks]
    require(dates == sorted(set(dates)), "Week order is not unique and chronological")
    deltas = [w["candidate_minus_baseline_nmse"] for w in weeks]
    require(all(math.isfinite(v) for v in deltas), "Non-finite saved weekly difference")
    directions = final["weekly_direction_counts"]
    require(directions == {"candidate_better": 10, "candidate_worse": 75, "tie": 0},
            "Unexpected saved weekly directions")
    require((sum(v < 0 for v in deltas), sum(v > 0 for v in deltas), sum(v == 0 for v in deltas))
            == (10, 75, 0), "Weekly differences disagree with the saved direction counts")

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.labelcolor": "#334155", "text.color": "#172C40",
                         "xtick.color": "#475569", "ytick.color": "#475569",
                         "pdf.fonttype": 42, "savefig.facecolor": "white"})
    fig = plt.figure(figsize=(14, 9), dpi=150)
    ax = fig.add_axes((.165, .22, .355, .58))
    cost_ax = fig.add_axes((.66, .565, .31, .235))
    week_ax = fig.add_axes((.66, .22, .31, .215))
    fig.text(.04, .962, "Metro R4: baseline retained; no observed gain from the new head",
             fontsize=17, weight="bold", va="top")
    fig.text(.04, .919, "Frozen candidate: s1_n1_p0_c1   |   Adopted: previous_week   |   "
             "Selection: 426 windows; final: 1,866 windows", fontsize=10.8)
    fig.text(.04, .891, f"Final NMSE: candidate {final['scores'][CANDIDATE]['normalized_mse']:.6f} "
             f"vs baseline {final['scores'][BASELINE]['normalized_mse']:.6f}   |   "
             "Prespecified development-positive flag: false", fontsize=10.8, color="#8F3F34")

    for method, color in ((BASELINE, BETTER), (CANDIDATE, "#75569B")):
        row = methods.index(method)
        ax.axhspan(row - .46, row + .46, color=color, alpha=.09, linewidth=0)
    y = list(range(20))
    ax.scatter(nmse["selection"], [v - .15 for v in y], s=27, color=BLUE,
               marker="o", label="Selection", zorder=3)
    ax.scatter(nmse["final"], [v + .15 for v in y], s=29, color=ORANGE,
               marker="D", label="Final", zorder=3)
    labels = [m + ("  [adopted]" if m == BASELINE else "  [frozen]" if m == CANDIDATE else "")
              for m in methods]
    ax.set_yticks(y, labels, fontsize=9.1)
    for label, method in zip(ax.get_yticklabels(), methods):
        if method in (BASELINE, CANDIDATE):
            label.set_weight("bold")
            label.set_color(BETTER if method == BASELINE else "#75569B")
    ax.set_ylim(19.7, -.8)
    ax.set_xscale("log")
    ax.set_xlim(.075, 1.3)
    ax.xaxis.set_major_locator(FixedLocator([.08, .1, .2, .3, .5, 1]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.grid(axis="x", alpha=.2)
    ax.axhline(3.5, color="#CBD5E1", linewidth=.8)
    ax.set_xlabel("NMSE (log scale; lower is better)", labelpad=8)
    ax.set_title("A  Prediction error: all 20 fixed methods", loc="left", fontsize=12, pad=29)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.005), ncols=2, frameon=False,
              fontsize=9.4, handletextpad=.4, borderaxespad=0)

    cost_labels = ["previous_week", "NumPy float64", "HIA batch", "HIA scalar"]
    cost_ax.barh(range(4), cost_ms, height=.57,
                 color=[BETTER, "#8391A1", BLUE, "#51799A"], zorder=3)
    for index, value in enumerate(cost_ms):
        cost_ax.annotate(f"{value:.6f}", (value, index), xytext=(5, 0),
                         textcoords="offset points", va="center", fontsize=9.1)
    cost_ax.set_yticks(range(4), cost_labels, fontsize=9.3)
    cost_ax.set_ylim(3.6, -.6)
    cost_ax.set_xscale("log")
    cost_ax.set_xlim(.6, 330)
    cost_ax.xaxis.set_major_locator(FixedLocator([1, 10, 100]))
    cost_ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    cost_ax.xaxis.set_minor_formatter(NullFormatter())
    cost_ax.grid(axis="x", alpha=.2, zorder=0)
    cost_ax.set_xlabel("Complete stream replay, ms (log scale)", labelpad=7, fontsize=9.8)
    cost_ax.set_title("B  Complete selection-stream cost", loc="left", fontsize=12, pad=29)
    cost_ax.text(0, 1.025, "7,941 hourly rows; 426 endpoints; medians of 5", fontsize=9,
                 transform=cost_ax.transAxes)

    week_ax.bar(mdates.date2num(dates), deltas, width=5.5,
                 color=[BETTER if value < 0 else WORSE for value in deltas], linewidth=0, zorder=3)
    week_ax.axhline(0, color="#334155", linewidth=.8, zorder=4)
    week_ax.set_ylim(min(deltas) - .08, max(deltas) + .08)
    tick_indices = (0, 17, 34, 51, 68, 84)
    week_ax.set_xticks([mdates.date2num(dates[i]) for i in tick_indices],
                       [weeks[i]["week"] for i in tick_indices], rotation=25, ha="right", fontsize=8.4)
    week_ax.set_ylabel("Candidate minus baseline NMSE", fontsize=9.2)
    week_ax.set_xlabel("ISO week; calendar gaps left blank", fontsize=9.2, labelpad=7)
    week_ax.grid(axis="y", alpha=.2, zorder=0)
    week_ax.set_title("C  Final-period weekly differences", loc="left", fontsize=12, pad=26)
    week_ax.text(0, 1.025, "85 weeks: 10 better (negative) / 75 worse (positive) / 0 ties", fontsize=8.6,
                 transform=week_ax.transAxes)

    notes = [
        "R4 conditional development: fit gate revised after R3 qualification; no independent project-unseen confirmation. "
        "Weeks are descriptive blocks, not independent replications.",
        "S 0/1: short/long explicit windows; N 0/1: fixed/causal EMA normalization; "
        "P 0/1: normalization-mean/current-value center; C 0/1: no/fit-range output clipping.",
        "Cost panel: s1_n1_p0 backends include both C outputs, state/features and numerical I/O; "
        "stream replay excludes fitting and data access. Each week has 1–28 windows.",
        "Saved selection/final/cost JSON only. No fitting, rescoring, reselection or new timing. "
        "Exact source, script and output hashes: figure_metadata.json.",
    ]
    for offset, note in enumerate(notes):
        fig.text(.04, .118 - .025 * offset, note, fontsize=8.65, color="#475569", va="top")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    for text in fig.findobj(match=Text):
        if not text.get_visible() or not text.get_text():
            continue
        box = text.get_window_extent(renderer)
        require(box.x0 >= -1 and box.y0 >= -1 and box.x1 <= fig.bbox.width + 1
                and box.y1 <= fig.bbox.height + 1, f"Figure text exceeds canvas: {text.get_text()}")

    output.mkdir(parents=True, exist_ok=True)
    png, pdf = (output / f"metro_r4_evidence.{suffix}" for suffix in ("png", "pdf"))
    fig.savefig(png, dpi=300, metadata={"Software": "plot_metro_r4.py; saved R4 JSON only"})
    fig.savefig(pdf, metadata={"Title": "Metro R4 saved evidence", "Creator": "plot_metro_r4.py",
                              "CreationDate": None, "ModDate": None})
    plt.close(fig)
    require(all((results / name).read_bytes() == data for name, data in raw.items()),
            "Original result JSON changed while rendering")
    metadata = {
        "schema": "hepta-metro-r4-evidence-figure-v1",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "script": identity(Path(__file__)),
        "inputs": [identity(results / name, data) for name, data in raw.items()],
        "outputs": [identity(png), identity(pdf)],
        "matplotlib_version": matplotlib.__version__, "figure_inches": [14, 9], "png_dpi": 300,
        "method_order_source": "metro_r4_selection.json/tie_order", "method_order": methods,
        "nmse": nmse, "candidate": CANDIDATE, "adopted": BASELINE,
        "prespecified_source_development_positive": final["prespecified_source_development_positive"],
        "cost_ns": dict(zip([BASELINE, *backends], cost_ns)),
        "cost_family": FAMILY, "cost_includes_paired_c_outputs": True,
        "cost_source": "selected_baseline/median_complete_stream_ns and "
                       "s1_n1_p0/complete_stream/paths/{backend}/median_ns/complete_stream_ns",
        "cost_clock_hourly_rows": 7941, "cost_endpoints": 426, "cost_replays_per_path": 5,
        "cost_scope": "complete selection-stream replay; excludes fitting and data access",
        "weekly_direction_counts": directions, "weekly_blocks": 85,
        "weekly_source": "metro_r4_final.json/weekly_paired",
        "weekly_display": "actual ISO week calendar positions; empty weeks blank; no independence claim",
        "original_json_unchanged": True, "canvas_text_bounds_checked": True,
        "fit_executed": False, "scoring_executed": False, "selection_executed": False,
        "timing_executed": False, "raw_dataset_loaded": False,
        "scope": "Visualization of saved R4 conditional development results only",
    }
    (output / "figure_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path(__file__).resolve().parent / "results")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    receipt = build_figure(args.results, args.output or args.results)
    print(json.dumps({"outputs": receipt["outputs"], "original_json_unchanged": True}, indent=2))
