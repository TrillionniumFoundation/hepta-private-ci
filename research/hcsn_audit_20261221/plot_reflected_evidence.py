"""Render archived reflected-HCSN evidence; never run a model or an oracle.

Panel A evaluates the stated scalar closed forms for illustration only.
Panels B-D read immutable result archives. All plotted numbers and identities
are saved in REFLECTED_PLOT_MANIFEST.json alongside high-resolution PNG/PDF.
"""

import argparse
import csv
import hashlib
import io
import json
import platform
import struct
import sys
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator


BOUNDARY_ZIP = "tools/hcsn/reflected_boundary_20261221/RAW_RESULTS.zip"
NETWORK_ZIP = "tools/hcsn/reflected_network_20261221/RAW_RESULTS.zip"
PINNED = {
    BOUNDARY_ZIP: "486d98bbe201bde852eed52388190f3ada192add8aa5d7e8bf4d422adb67273c",
    NETWORK_ZIP: "94472892e6683380c82bc417c800b60b46fc2dcfd6655386feb2acaa89803dcd",
}
MEMBERS = {
    "validation/RESULTS.json": "7e4f470387339143e12a9b0735775516d2a9f9731b8cfc612bcac90362ae9acf",
    "qualification/CHECKS.csv": "207114d208c1f6f73696bbffdd91c4aaf93a58a1813736f563cc4c104dfa70d6",
    "pilot/SUMMARY.tsv": "8ffca203e14dce09a36bbe950607f76b0f54ebdc430680cdc83076135b2e3bc6",
}
STEM = "HCSN_REFLECTED_EVIDENCE_20261221"
BLOCKS = ["full_parameter", "full_input", "b3_initial", "mixed"]
COLORS = {"blue": "#0072B2", "orange": "#D55E00", "green": "#009E73", "purple": "#7B5BA7"}


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def read_archive(root, relative, selected):
    raw = (root / relative).read_bytes()
    digest = sha256(raw)
    if digest != PINNED[relative]:
        raise ValueError(f"Unexpected archive identity: {relative}: {digest}")
    receipt = {"repository_path": relative, "bytes": len(raw), "sha256": digest, "members": {}}
    contents = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for member in selected:
            value = archive.read(member)
            member_digest = sha256(value)
            if member_digest != MEMBERS[member]:
                raise ValueError(f"Unexpected member identity: {member}: {member_digest}")
            receipt["members"][member] = {"bytes": len(value), "sha256": member_digest}
            contents[member] = value.decode("utf-8")
    return contents, receipt


def scalar_fields():
    constants = {"mu": -0.5, "sigma": 0.25, "D": 0.03125, "r": 0.5,
                 "Q": 1.0, "L": 2.0, "tau": 0.1, "reset": 0.2, "b": -0.25}
    mu, diffusion, rate, flow, length = (constants[key] for key in ("mu", "D", "r", "Q", "L"))
    kp = (-mu + np.sqrt(mu * mu + 4 * diffusion * rate)) / (2 * diffusion)
    km = -rate / (diffusion * kp)
    a = -np.expm1(km * length) / (np.exp(kp * length) - np.exp(km * length))
    bw = 1 - a
    rho = np.exp((km - kp) * length)

    def call(position):
        # Cancel the first-order term analytically; y=0 is exactly zero.
        return -flow / rate * (a * (np.expm1(kp * position) - kp * position) / kp
                              + bw * (np.expm1(km * position) - km * position) / km)

    def hit(position):
        return (kp * np.exp(km * position)
                - km * np.exp((km - kp) * length + kp * position)) / (kp - km * rho)

    y = np.linspace(0, length, 801)
    call_scale = float(call(length))
    gap = constants["reset"] - constants["b"]
    delta = np.exp(-rate * constants["tau"])
    missing = -np.expm1(-rate * constants["tau"])
    amplitude = missing / (missing + delta * (1 - hit(gap))**2)
    normalized_call = call(y) / call_scale
    risk = amplitude * hit(y) * (2 - hit(y))
    if not (np.isfinite(normalized_call).all() and np.isfinite(risk).all()):
        raise ValueError("Nonfinite scalar illustration")
    return {"scope": "scalar analytic illustration only; no new numerical qualification or model run",
            "constants": constants, "k_plus": float(kp), "k_minus": float(km),
            "call_scale": call_scale, "amplitude": float(amplitude),
            "reset_gap": gap, "y": y.tolist(), "normalized_call": normalized_call.tolist(),
            "risk": risk.tolist()}


def plotted_data(root):
    boundary, boundary_receipt = read_archive(root, BOUNDARY_ZIP, ["validation/RESULTS.json"])
    network, network_receipt = read_archive(root, NETWORK_ZIP, ["qualification/CHECKS.csv", "pilot/SUMMARY.tsv"])
    saved = json.loads(boundary["validation/RESULTS.json"])
    if saved["passed"] is not True:
        raise ValueError("Archived boundary qualification did not pass")
    grid = []
    for b in [-0.45, -0.25, -0.05]:
        rows = sorted((row for row in saved["observations"]["grid_refinement"] if row["boundary"] == b),
                      key=lambda row: row["active_cells"])
        if [row["active_cells"] for row in rows] != [40, 80, 160, 320, 640, 1280]:
            raise ValueError("Unexpected refinement grid")
        grid.append({"boundary": b, "active_cells": [row["active_cells"] for row in rows],
                     "absolute_event_rate_error": [row["absolute_error"]["rate"] for row in rows],
                     "saved_event_rate": [row["observed"]["rate"] for row in rows]})
    checks = list(csv.DictReader(io.StringIO(network["qualification/CHECKS.csv"])))
    if len(checks) != 750 or sorted({row["block"] for row in checks}) != sorted(BLOCKS):
        raise ValueError("Unexpected qualification rows or labels")
    groups = []
    for block, expected_count in zip(BLOCKS, [332, 400, 16, 2]):
        rows = [row for row in checks if row["block"] == block]
        worst = max(rows, key=lambda row: float(row["scaled_error"]))
        maximum = float(worst["scaled_error"])
        if len(rows) != expected_count or not all(row["passed"] == "true" for row in rows):
            raise ValueError(f"Unexpected qualification block: {block}")
        if not (0 < maximum <= 5e-6):
            raise ValueError(f"Unexpected plotted maximum: {block}")
        groups.append({"block": block, "count": len(rows), "maximum_scaled_error": maximum,
                       "worst_saved_row": worst})
    summary = dict(csv.reader(io.StringIO(network["pilot/SUMMARY.tsv"]), delimiter="\t"))
    for key, value in {"status": "completed_fixed_endpoint", "updates": "24", "batch_size": "32",
                       "optimized_parameters": "166"}.items():
        if summary[key] != value:
            raise ValueError(f"Unexpected pilot condition: {key}")
    pilot = []
    for split, count in [("fit", 256), ("development", 1495)]:
        initial, final = (float(summary[f"{when}_{split}_ce"]) for when in ["initial", "final"])
        pilot.append({"split": split, "examples": count, "initial_ce": initial, "final_ce": final,
                      "change_ce": final - initial,
                      "initial_correct": int(summary[f"initial_{split}_correct"]),
                      "final_correct": int(summary[f"final_{split}_correct"])})
    return {"A": scalar_fields(), "B": grid, "C": groups, "D": pilot}, [boundary_receipt, network_receipt], summary


def heading(axis, letter, title, subtitle):
    axis.set_title(f"{letter}  {title}", loc="left", fontsize=13, fontweight="bold", pad=27)
    axis.text(0, 1.025, subtitle, transform=axis.transAxes, fontsize=9.6, color="#4D5965", va="bottom")


def render(data):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "axes.labelsize": 11,
        "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#7C8791", "axes.labelcolor": "#24313D",
        "text.color": "#24313D", "xtick.color": "#42505D", "ytick.color": "#42505D",
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
    })
    figure, axes = plt.subplots(2, 2, figsize=(14.4, 11), facecolor="white")
    figure.subplots_adjust(left=0.075, right=0.975, bottom=0.15, top=0.875, wspace=0.31, hspace=0.44)
    figure.suptitle("Reflected HCSN: analytic operators and measured evidence",
                   x=0.075, y=0.983, ha="left", fontsize=19, fontweight="bold")
    figure.text(0.075, 0.945, "Fixed physical parameters  |  Separate research profile  |  Archived numerical and training results",
                fontsize=11, color="#556270")
    for axis in axes.flat:
        axis.set_axisbelow(True)
        axis.grid(axis="y", which="major", color="#DCE2E7", linewidth=0.7)
        axis.tick_params(length=4)

    axis = axes[0, 0]
    analytic = data["A"]
    heading(axis, "A", "Closed-form scalar fields", "Fixed b = −0.25 and L = 2; analytic illustration only")
    axis.plot(analytic["y"], analytic["normalized_call"], color=COLORS["blue"], linewidth=2.5,
              label=r"Call: $C(y)/C(L)$")
    axis.plot(analytic["y"], analytic["risk"], color=COLORS["orange"], linewidth=2.5,
              label=r"Risk: $a_R(b)\,[2h(y)-h(y)^2]$")
    axis.set(xlim=(0, 2), ylim=(-0.015, 1.06), xlabel=r"Relative state $y=X-b$", ylabel="Normalized scalar field")
    axis.legend(loc="upper left", frameon=False)
    axis.text(0.98, 0.06, "h is a discounted hitting transform", transform=axis.transAxes,
              ha="right", fontsize=9.3, color="#65727E")

    axis = axes[0, 1]
    heading(axis, "B", "Stationary event-rate refinement", "Saved independent oracle; native network grid is M = 40")
    axis.set_xscale("log", base=2)
    axis.set_yscale("log")
    for row, color, marker in zip(data["B"], [COLORS["blue"], COLORS["green"], COLORS["orange"]], ["o", "s", "^"]):
        axis.plot(row["active_cells"], row["absolute_event_rate_error"], marker=marker,
                  color=color, linewidth=2, markersize=6, label=f"b = {row['boundary']:.2f}")
    axis.axvspan(36, 44.5, color="#8C99A5", alpha=0.12, zorder=0)
    axis.set(xlim=(34, 1500), ylim=(5e-6, 0.15), xlabel="Active grid cells, M",
             ylabel=r"Absolute event-rate error $|j_h-j_*|$")
    axis.xaxis.set_major_locator(FixedLocator([40, 80, 160, 320, 640, 1280]))
    axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
    axis.xaxis.set_minor_locator(NullLocator())
    axis.yaxis.set_minor_locator(NullLocator())
    axis.legend(loc="upper right", frameon=False, handlelength=2.2)
    axis.text(40, 6.2e-6, "native", rotation=90, fontsize=8.8, color="#65727E", va="bottom", ha="center")

    axis = axes[1, 0]
    heading(axis, "C", "Whole-network gradient qualification", "750 saved finite-difference comparisons; four original block labels")
    positions = np.arange(4)
    maxima = np.array([group["maximum_scaled_error"] for group in data["C"]])
    floor = 1e-12
    axis.bar(positions, maxima - floor, bottom=floor, width=0.58,
              color=[COLORS["blue"], COLORS["green"], COLORS["purple"], COLORS["orange"]], alpha=0.9)
    axis.set_yscale("log")
    axis.set(ylim=(floor, 2e-5), ylabel="Maximum scaled FD error")
    axis.set_xticks(positions, [f"{group['block']}\n(n = {group['count']})" for group in data["C"]], fontsize=9.6)
    axis.yaxis.set_minor_locator(NullLocator())
    axis.axhline(5e-6, color="#B24732", linestyle=(0, (5, 3)), linewidth=1.5)
    axis.text(0.98, 6.7e-6, "Acceptance threshold: 5 × 10⁻⁶", transform=axis.get_yaxis_transform(),
              ha="right", va="bottom", fontsize=10, color="#A33C2B")
    for position, value in zip(positions, maxima):
        axis.text(position, value * 1.45, f"{value:.2e}", ha="center", va="bottom", fontsize=10, fontweight="bold")

    axis = axes[1, 1]
    heading(axis, "D", "Fixed 24-update full-166 pilot", "SGD: 24 × 32 examples, learning rate 0.01; fixed final checkpoint")
    changes = [row["change_ce"] for row in data["D"]]
    axis.bar([0, 1], changes, width=0.5, color=[COLORS["blue"], COLORS["orange"]], alpha=0.9)
    axis.axhline(0, color="#52616F", linewidth=1)
    axis.set(xlim=(-0.65, 1.65), ylim=(-0.0043, 0.0011), ylabel="Change in CE (final − initial)")
    axis.yaxis.set_major_locator(FixedLocator([0, -0.001, -0.002, -0.003, -0.004]))
    axis.yaxis.set_major_formatter(FuncFormatter(lambda value, _: "0" if value == 0 else f"{value:.3f}"))
    labels = []
    for index, row in enumerate(data["D"]):
        name = "Fit" if row["split"] == "fit" else "Exposed development"
        labels.append(f"{name}\nCorrect: {row['initial_correct']} → {row['final_correct']} / {row['examples']}")
        axis.text(index, 0.00072, f"{row['initial_ce']:.6f} → {row['final_ce']:.6f}",
                  ha="center", va="center", fontsize=10.2)
        axis.text(index, row["change_ce"] - 0.00018, f"ΔCE = {row['change_ce']:+.6f}",
                  ha="center", va="top", fontsize=10.5, fontweight="bold")
    axis.set_xticks([0, 1], labels, fontsize=10)

    figure.text(0.075, 0.076,
                "Warm start from an already trained profile • Single run • Development previously exposed • No matched architecture comparison",
                fontsize=10.3, fontweight="bold", color="#384653")
    figure.text(0.075, 0.043,
                "A: formula illustration, not new qualification.  B–D: archived evidence only.  C scaled error = |analytic − FD| / (1 + |analytic| + |FD|).",
                fontsize=9.5, color="#65727E")
    return figure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--overwrite", action="store_true", help="Replace only these generated plot artifacts")
    arguments = parser.parse_args()
    root = arguments.repo_root.resolve()
    output_dir = arguments.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    png = output_dir / f"{STEM}.png"
    pdf = output_dir / f"{STEM}.pdf"
    manifest_path = output_dir / "REFLECTED_PLOT_MANIFEST.json"
    if not arguments.overwrite and any(path.exists() for path in [png, pdf, manifest_path]):
        raise FileExistsError("Plot outputs already exist; use --overwrite for a deliberate rerender")
    data, inputs, pilot_summary = plotted_data(root)
    source = Path(__file__).resolve()
    source_digest = sha256(source.read_bytes())
    figure = render(data)
    figure.savefig(png, dpi=300, bbox_inches="tight", pad_inches=0.25,
                   metadata={"Title": "Reflected HCSN research evidence",
                             "Description": "Scalar illustration and archived results; no new model, training or oracle run",
                             "Software": f"Matplotlib {matplotlib.__version__}",
                             "Source-script-SHA256": source_digest})
    figure.savefig(pdf, bbox_inches="tight", pad_inches=0.25,
                   metadata={"Title": "Reflected HCSN: analytic operators and measured evidence",
                             "Author": "Hepta research evidence",
                             "Subject": "Fixed-physics reflected profile; archived numerical checks and a warm-start pilot",
                             "Keywords": "HCSN, reflection, finite volume, gradient qualification, exposed development",
                             "Creator": f"plot_reflected_evidence.py; Matplotlib {matplotlib.__version__}",
                             "CreationDate": None, "ModDate": None})
    plt.close(figure)
    png_raw = png.read_bytes()
    if png_raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Unexpected PNG signature")
    width, height = struct.unpack(">II", png_raw[16:24])
    outputs = []
    for path in [png, pdf]:
        raw = path.read_bytes()
        entry = {"file": path.name, "bytes": len(raw), "sha256": sha256(raw)}
        if path == png:
            entry.update({"width_pixels": width, "height_pixels": height, "dpi": 300})
        outputs.append(entry)
    manifest = {
        "schema": "hepta.hcsn.reflected-evidence.plot.v1.20261221",
        "scope": "Plot-only derivation from archived evidence. Panel A evaluates scalar closed forms only.",
        "scientific_execution": {"model_forwards": 0, "training_updates": 0,
                                 "VJP_or_JVP_calls": 0, "stationary_oracle_solves": 0},
        "source": {"file": source.name, "bytes": source.stat().st_size, "sha256": source_digest},
        "inputs": inputs,
        "outputs": outputs,
        "rendering": {"nominal_figure_inches": [14.4, 11], "png_dpi": 300,
                      "pdf": "vector figure with embedded TrueType fonts", "font": "DejaVu Sans",
                      "layout": "2 by 2, panels A-D", "matplotlib_backend": "Agg"},
        "environment": {"python": sys.version, "platform": platform.platform(),
                        "matplotlib": matplotlib.__version__, "numpy": np.__version__},
        "plotted_numbers": data,
        "C_definition": {"blocks": BLOCKS, "total_saved_comparisons": 750, "gate": 5e-6,
                         "scaled_error": "abs(analytic-FD)/(1+abs(analytic)+abs(FD))"},
        "B_scope": "Independent stationary finite-volume oracle grids M=40..1280; native network uses M=40 only",
        "D_saved_summary": pilot_summary,
        "caveats": ["warm start from already trained absorbing-profile numeric parameters",
                    "single fixed-endpoint full166 SGD run", "development was already exposed",
                    "no matched architecture or time-to-quality comparison",
                    "CE and classification counts are distinct metrics",
                    "rendering does not constitute new qualification or independent generalization evidence"],
        "reproduction": "python3 research/hcsn_audit_20261221/plot_reflected_evidence.py --overwrite",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps({"source_sha256": source_digest, "outputs": outputs,
                      "manifest": {"file": manifest_path.name, "sha256": sha256(manifest_path.read_bytes())}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
