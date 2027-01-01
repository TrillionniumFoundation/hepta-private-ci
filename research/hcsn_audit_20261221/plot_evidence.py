"""Plot retained observations only; no model, solver or training execution."""
from pathlib import Path
import hashlib
import json
import zipfile
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SENS = REPO / "tools/hcsn/qvi_sensitivity_20261221"
INV = REPO / "tools/hcsn/reachable_inverse_20261221"
sources = [SENS / "constant_boundary/RESULTS.json", SENS / "TRAINING_RESULTS.json", INV / "RAW_RESULTS.zip"]
continuum = json.loads(sources[0].read_text())
training = json.loads(sources[1].read_text())
with zipfile.ZipFile(sources[2]) as archive:
    inverse = json.loads(archive.read("inverse_output/RESULTS.json"))
    reachability = json.loads(archive.read("inverse_output/round_0/REACHABILITY.json"))

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10.5,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.spines.top": False,
    "axes.spines.right": False, "figure.facecolor": "#f5f7fb", "axes.facecolor": "white",
    "savefig.facecolor": "#f5f7fb", "pdf.fonttype": 42, "ps.fonttype": 42})
teal, blue, amber, muted = "#007f86", "#5366ad", "#c67828", "#566170"
fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.2))
fig.subplots_adjust(left=.075, right=.975, top=.865, bottom=.13, hspace=.53, wspace=.30)
fig.suptitle("HCSN: numerical qualification and actual learning outcomes", x=.075,
             y=.97, ha="left", fontsize=20, weight="bold", color="#172a3a")
fig.text(.075, .925, "Retained CPU experiments  |  21 Dec 2026  |  Development data are exposed; official test unopened", color=muted, fontsize=11)

ax = axes[0, 0]
rows = continuum["rows"]
grid = np.array([r["active_cells"] for r in rows])
error = np.array([r["absolute_error"]["count_db"] for r in rows])
ax.loglog(grid, error, "o-", color=teal, lw=2.2, ms=6, label="Boundary derivative error")
ax.loglog(grid, error[0] * (grid[0] / grid) ** 2, "--", color=muted, lw=1.4, label="Second-order reference")
ax.set_xticks(grid, [str(x) for x in grid])
ax.set_xlabel("Active spatial cells (dt refined by 4 each level)")
ax.set_ylabel("Absolute error")
ax.set_title("A  Constant-boundary analytic oracle", loc="left", pad=14)
ax.grid(which="major", alpha=.18)
ax.legend(frameon=False, fontsize=9, loc="upper right")
ax.text(.03, .06, "Fixed boundary and finite upper domain\nNot a full coupled continuum proof", transform=ax.transAxes, color=muted, fontsize=9)

ax = axes[0, 1]
routes = training["routes"]
totals = [r["seconds"]["route_total"] for r in routes]
learn = [r["seconds"]["training"] for r in routes]
y = np.arange(3)
ax.barh(y, totals, color="#dfe5ed", height=.50, label="Other route costs")
ax.barh(y, learn, color=blue, height=.50, label="Training segment")
for i, total in enumerate(totals):
    ax.text(total + .10, i, f"{total:.2f}s", va="center", color="#172a3a")
ax.set_yticks(y, ["Reverse", "4 JVP", "Central FD"])
ax.invert_yaxis()
ax.set_xlim(0, max(totals) * 1.22)
ax.set_xlabel("Measured wall seconds, single run on desktop CPU")
ax.set_title("B  Same 4D body update, three derivatives", loc="left", pad=14)
ax.grid(axis="x", alpha=.18)
ax.legend(frameon=False, fontsize=9, loc="upper right")
ax.text(.02, -.31, "All final CE = 0.883037; correct 1135 -> 1134 / 1495\nMatching derivatives did not favor JVP/FD speed or improve accuracy.", transform=ax.transAxes, color=muted, fontsize=9)

ax = axes[1, 0]
round0 = inverse["rounds"][0]
targets = round0["targets"]["fixed_head_diagnostics"]
candidates = round0["candidates"]
initial_ce = inverse["initial_fit"]["mean_ce"]
target_changes = [d["mean_target_ce"] - initial_ce for d in targets]
actual_changes = [c["fit"]["mean_ce"] - initial_ce for c in candidates]
x = np.arange(4)
ax.bar(x - .18, target_changes, width=.34, color=teal, label="Desired fixed-head target")
ax.bar(x + .18, actual_changes, width=.34, color=amber, label="Actual autonomous network")
ax.axhline(0, color=muted, lw=.9)
ax.set_xticks(x, [str(c["scale"]) for c in candidates])
ax.set_xlabel("Registered trajectory scale")
ax.set_ylabel("Fit CE change (negative is better)")
ax.set_title("C  Reachable targets did not transfer to weights", loc="left", pad=14)
ax.grid(axis="y", alpha=.18)
ax.legend(frameon=False, fontsize=8.5, loc="center right", bbox_to_anchor=(1, .36))
ax.text(.42, .075, "All 4 free-fit edits rejected\nCorrect: 195 -> 194; model unchanged", transform=ax.transAxes, color=muted, fontsize=8.7)

ax = axes[1, 1]
beta = np.array([r["beta"] for r in reachability["examples"]])
ax.hist(beta, bins=np.linspace(0, 1, 17), color=blue, edgecolor="white", linewidth=.8)
ax.axvline(np.median(beta), color=teal, lw=2, label=f"Median {np.median(beta):.3f}")
ax.set_xlabel("Common beta per example, shared by all 8 features")
ax.set_ylabel("Examples in the fixed fit panel")
ax.set_title("D  Reachability contraction was nonzero", loc="left", pad=14)
ax.set_xlim(0, 1.02)
ax.grid(axis="y", alpha=.18)
ax.legend(frameon=False, fontsize=9)
ax.text(.025, .94, f"256 examples; min {beta.min():.5f}; mean {beta.mean():.3f}\nNo zero beta or adjusted target", transform=ax.transAxes, color=muted, fontsize=9, va="top")
fig.text(.075, .045, "Scope: A is a fixed-boundary check. B uses identical updates. C-D are an adaptive inverse-force experiment after v2 failed.\nNo GPU, energy, equal-quality speedup, unseen-test or foundation-model advantage is established by these measurements.", fontsize=9.2, color=muted, linespacing=1.6)
for extension in ("png", "pdf"):
    fig.savefig(HERE / f"HCSN_EVIDENCE_20261221.{extension}", dpi=220)
plt.close(fig)
manifest = {"schema": "hcsn.saved-evidence-plot.v1", "model_reruns": 0,
    "sources": [{"path": p.relative_to(REPO).as_posix(), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sources],
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "outputs": [{"path": p.name, "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in (HERE / "HCSN_EVIDENCE_20261221.png", HERE / "HCSN_EVIDENCE_20261221.pdf")]}
(HERE / "PLOT_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest))
