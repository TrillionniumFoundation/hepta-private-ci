"""Four research panels from already loaded saved values; no model computation."""
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from plot_comparison_data import ARMS, LABELS, dictionary, finite

BLUE, ORANGE, GREEN = "#0072B2", "#D55E00", "#009E73"
INK, MUTED, GREY = "#25333F", "#566572", "#A6B1BA"


def title(axis, letter, heading, subtitle):
    axis.set_title(f"{letter}  {heading}", loc="left", fontsize=13, fontweight="bold", pad=27)
    axis.text(0, 1.025, subtitle, transform=axis.transAxes, fontsize=9.2, color=MUTED, va="bottom")


def row_axis(axis):
    axis.set_yticks(range(3), [LABELS[arm] for arm in ARMS])
    axis.set_ylim(2.75, -.95)
    axis.set_axisbelow(True)
    axis.grid(axis="x", color="#E1E6EA", linewidth=.7)


def quality_panel(axis, data):
    title(axis, "A", "Observed endpoint quality", "CE change from the same warm start; exact correct counts")
    row_axis(axis)
    values = [entry["delta_ce"] for arm in ARMS for entry in data["stages"][arm]["quality"].values() if entry is not None]
    low, high = min([0.0]+values), max([0.0]+values)
    span = max(high-low, 1e-6)
    axis.set_xlim(low-.22*span, high+.65*span)
    axis.axvline(0, color="#6E7D89", linewidth=1)
    for row, arm in enumerate(ARMS):
        for split, offset, marker, color in (("fit", -.17, "o", BLUE), ("development", .17, "s", ORANGE)):
            value = data["stages"][arm]["quality"][split]
            y = row+offset
            if value is None:
                axis.text(.98, y, f"{split}: unverified / unavailable", transform=axis.get_yaxis_transform(),
                          ha="right", va="center", fontsize=8.5, color=MUTED)
                continue
            delta = value["delta_ce"]
            axis.plot(delta, y, marker=marker, color=color, markersize=7, linestyle="none", zorder=3)
            text = f"{delta:+.3g}; {value['initial_correct']}→{value['final_correct']}/{value['examples']}"
            axis.annotate(text, (delta, y), xytext=(7, 7 if split == "fit" else -8), textcoords="offset points",
                          ha="left", va="bottom" if split == "fit" else "top", fontsize=8.7, color=color)
    axis.set_xlabel("Mean CE change, final − initial (lower is better)")
    axis.ticklabel_format(axis="x", style="sci", scilimits=(-3, 3), useMathText=True)
    axis.legend(handles=[Line2D([], [], marker="o", color=BLUE, linestyle="none", label="Fit, n=256"),
                         Line2D([], [], marker="s", color=ORANGE, linestyle="none", label="Exposed development, n=1495")],
                loc="upper left", frameon=False, ncol=2, fontsize=8.4, handletextpad=.3, columnspacing=.8)


def time_panel(axis, data):
    title(axis, "B", "Measured training and stage time", "Nested wall intervals, drawn separately and never added")
    row_axis(axis)
    known = [clock[key] for arm in ARMS for clock in [data["stages"][arm]["timing"]]
             for key in ("training_seconds", "process_wall_seconds") if clock[key] is not None]
    maximum = max(known, default=1.0)
    axis.set_xlim(0, max(maximum*1.28, 1e-6))
    for row, arm in enumerate(ARMS):
        node = data["stages"][arm]
        for key, offset, color, label in (("training_seconds", -.18, BLUE, "training"),
                                          ("process_wall_seconds", .18, GREY, "process")):
            value = node["timing"][key]
            y = row+offset
            if value is None:
                axis.text(.98, y, label+": unavailable", transform=axis.get_yaxis_transform(),
                          ha="right", va="center", color=MUTED, fontsize=8.5)
                continue
            axis.barh(y, value, height=.27, color=color, alpha=.9 if node["timing"]["verified"] else .35,
                      hatch=None if node["timing"]["verified"] else "//", edgecolor=color)
            suffix = "" if node["timing"]["verified"] else " reported"
            axis.annotate(f"{value:.4g}{suffix}", (value, y), xytext=(5, 0), textcoords="offset points",
                          va="center", fontsize=8.7, color=INK)
    axis.set_xlabel("Wall time (seconds); full stage includes final evaluation and output")
    axis.legend(handles=[Line2D([], [], color=BLUE, linewidth=7, label="Training + round records"),
                         Line2D([], [], color=GREY, linewidth=7, label="Full stage process")],
                loc="upper left", frameon=False, fontsize=8.3, ncol=2, columnspacing=1.2)


def count(value):
    return f"{value:,}" if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else "n/a"


def pair_count(values, success, attempt):
    return count(values.get(success))+" / "+count(values.get(attempt))


def work_panel(axis, data):
    title(axis, "C", "Actual instrumented work", "Successes / attempts; candidate queries are nested in forwards")
    axis.set_axis_off()
    rows = []
    for arm in ARMS:
        node = data["stages"][arm]
        work = dictionary(node["work"])
        label = LABELS[arm]+("" if node["work_complete"] else " †")
        rows.append([label, pair_count(work, "retained_forward_successes", "retained_forward_attempts"),
                     pair_count(work, "omitted_forward_successes", "omitted_forward_attempts"),
                     pair_count(work, "vjp_successes", "vjp_attempts"),
                     pair_count(work, "candidate_evaluated", "candidate_attempts")])
    table = axis.table(cellText=rows, colLabels=["Arm", "Retained\nforwards", "Omitted\nforwards", "Body\nVJP", "Candidate\nqueries"],
                       cellLoc="center", colWidths=[.23, .22, .22, .15, .18], bbox=[0, .55, 1, .43])
    table.auto_set_font_size(False)
    table.set_fontsize(8.5)
    for (row, column), cell in table.get_celld().items():
        cell.set_edgecolor("#D8E0E6")
        cell.set_linewidth(.6)
        cell.set_facecolor("#EAF0F4" if row == 0 else "white" if row % 2 else "#F6F8FA")
        if row == 0:
            cell.set_text_props(weight="bold", color=INK)
    operations = data["direct_operations"]
    verified = data["direct_operations_verified"]
    label = "Direct additional work — audited saved counters" if verified else "Direct additional work — incomplete / unverified receipts"
    axis.text(0, .47, label, transform=axis.transAxes, fontsize=9.4, fontweight="bold", color=INK if verified else ORANGE)
    lines = [
        "Reflected law: "+pair_count(operations, "forced_steps", "forced_law_attempts")
        +"; phase observations: "+pair_count(operations, "forced_phase_completed", "forced_phase_attempts"),
        "Head factor / RHS: "+pair_count(operations, "targets.head_solves.factorizations_completed", "targets.head_solves.factorizations_attempted")
        +" ; "+pair_count(operations, "targets.head_solves.right_hand_sides_completed", "targets.head_solves.right_hand_sides_attempted"),
        "Ridge factor / RHS: "+pair_count(operations, "ridge_solves.factorizations_completed", "ridge_solves.factorizations_attempted")
        +" ; "+pair_count(operations, "ridge_solves.right_hand_sides_completed", "ridge_solves.right_hand_sides_attempted"),
    ]
    cell_rows = operations.get("collocation_rows_per_cell")
    vector = "["+", ".join(count(x) for x in cell_rows)+"]" if isinstance(cell_rows, list) and len(cell_rows) == 4 else "n/a"
    lines.append("Collocation rows per upper cell: "+vector)
    lines.append("Direct body VJP: "+count(operations.get("body_vjp_calls"))+"; JVP: "+count(operations.get("body_jvp_calls"))
                 +"; additional task forwards: "+count(operations.get("additional_task_forwards")))
    for line, y in zip(lines, [.37, .285, .20, .115, .03]):
        axis.text(0, y, line, transform=axis.transAxes, fontsize=8.8, color=MUTED, va="center")


def paired_panel(axis, data):
    title(axis, "D", "Paired classification changes", "Same 1,495 exposed-development examples versus common initial")
    row_axis(axis)
    known = [entry[key] for entry in data["paired"].values() if entry is not None
             for key in ("wrong_to_correct", "correct_to_wrong")]
    extent = max(known, default=0)
    limit = max(1.4, extent*1.45)
    axis.set_xlim(-limit, limit)
    axis.axvline(0, color="#6E7D89", linewidth=1)
    for row, arm in enumerate(ARMS):
        value = data["paired"][arm]
        if value is None:
            axis.text(.5, row, "Paired evidence unavailable / unverified", transform=axis.get_yaxis_transform(),
                      ha="center", va="center", color=MUTED, fontsize=8.7)
            continue
        lost, gained = value["correct_to_wrong"], value["wrong_to_correct"]
        axis.barh(row, -lost, height=.31, color=ORANGE, alpha=.9)
        axis.barh(row, gained, height=.31, color=GREEN, alpha=.9)
        if lost == gained == 0:
            axis.plot(0, row, marker="o", color=MUTED, markersize=4)
            axis.annotate("0 lost / 0 gained", (0, row), xytext=(7, 0), textcoords="offset points", va="center", fontsize=9)
        else:
            axis.annotate(str(lost), (-lost, row), xytext=(-5, 0), textcoords="offset points", ha="right", va="center", fontsize=9, color=ORANGE)
            axis.annotate(str(gained), (gained, row), xytext=(5, 0), textcoords="offset points", ha="left", va="center", fontsize=9, color=GREEN)
        axis.text(.02, row+.32, f"Net correct: {value['correct_change']:+d}; wrong→wrong label changes: {value['wrong_to_wrong_changed']}",
                  transform=axis.get_yaxis_transform(), fontsize=8.8, color=MUTED, va="center")
    axis.set_xlabel("Development examples: correct→wrong (left), wrong→correct (right)")
    axis.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=7))
    axis.legend(handles=[Line2D([], [], color=ORANGE, linewidth=7, label="Lost correct"),
                         Line2D([], [], color=GREEN, linewidth=7, label="Gained correct")],
                loc="upper right", frameon=False, fontsize=8.8, ncol=2)


def time_text(value):
    return f"{value:.4g} s" if finite(value) and value >= 0 else "unavailable"


def render(data):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
        "axes.labelsize": 10, "xtick.labelsize": 9, "ytick.labelsize": 10,
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#81909D",
        "axes.labelcolor": INK, "text.color": INK, "xtick.color": MUTED, "ytick.color": MUTED,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white"})
    figure, axes = plt.subplots(2, 2, figsize=(16.6, 12.2), facecolor="white")
    figure.subplots_adjust(left=.08, right=.975, bottom=.23, top=.81, wspace=.34, hspace=.50)
    figure.suptitle("Reflected HCSN: matched upper-32 comparison", x=.08, y=.978, ha="left", fontsize=20, fontweight="bold")
    figure.text(.08, .943, "Fixed-physics profile  |  Shared warm start  |  134 frozen parameters  |  One run  |  Exposed development",
                fontsize=11, color=MUTED)
    if data["publication_ready"]:
        status = "Saved records and Direct algebra audits passed; fixed endpoints shown."
        color = GREEN
    else:
        status = "INCOMPLETE / FAILED EVIDENCE — comparative conclusion unavailable. Missing values are not zero."
        color = ORANGE
    figure.text(.08, .901, status, fontsize=10.5, fontweight="bold", color=color)
    quality_panel(axes[0, 0], data)
    time_panel(axes[0, 1], data)
    work_panel(axes[1, 0], data)
    paired_panel(axes[1, 1], data)
    preflight = data["stages"]["preflight"]["timing"]["process_wall_seconds"]
    initial = data["stages"]["initial"]["timing"]["process_wall_seconds"]
    outer = data["whole_execution_timing"]
    shared = "Shared preflight: "+time_text(preflight)+"   |   Common initial evaluation: "+time_text(initial)
    shared += "   |   Archive: "+time_text(outer.get("archive_wall_seconds"))
    figure.text(.08, .155, shared, fontsize=9.7, color=INK)
    lines = [
        "Registered design: 24 × 32 batches in each arm. Fit 256 belongs to training; development 1,495 was already exposed.",
        "Quality and cost are separate single-run observations. Plain BP has no candidate search; no time-to-target speedup was measured.",
        "Full BP VJP includes frozen-parameter and input cotangents. Direct uses the output CE derivative and global forward feedback.",
        "Work counts have different units and nested categories. † marks reported prefixes or unverified receipts; unknown work remains unavailable.",
    ]
    for line, y in zip(lines, [.126, .101, .076, .051]):
        figure.text(.08, y, line, fontsize=9.2, color=MUTED)
    return figure
