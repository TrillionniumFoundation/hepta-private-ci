"""Plot frozen evidence; plots do not create or select new experiments."""

import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from confinement import ConfinedFlow


HERE = Path(__file__).resolve().parent


def main():
    source = HERE / "results/confinement_v2.json"
    record = json.loads(source.read_text())
    if not record["pass"]:
        raise ValueError("qualification did not pass")
    theta = np.array(record["protocol"]["theta"])
    model = ConfinedFlow(record["protocol"]["graph"])
    response = record["responsiveness"]
    t = np.array(response["confined_no_pulse"]["times"])
    y = np.array(response["confined_no_pulse"]["margin_states"])
    yp = np.array(response["confined_pulse"]["margin_states"])
    tc = np.array(response["clock_no_pulse"]["times"])
    old = np.array(response["clock_no_pulse"]["absolute_states"])
    oldp = np.array(response["clock_pulse"]["absolute_states"])
    old_margin = old[:, 0::3] - model.boundary(old[:, 2::3], theta)[0]["b"]
    new_response = model.absolute(yp, theta) - model.absolute(y, theta)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.0), constrained_layout=True)
    blue, red = "#176B98", "#BB4A37"
    ax = axes[0, 0]
    ax.axhspan(-.12, .2, color="#DCEFE5", label="Protected core")
    ax.plot(t, y[:, 3], color=blue, lw=2, label="Inward restoring flow")
    ax.plot(tc, old_margin[:, 1], color=red, lw=1.8, ls="--", label="Previous bounded clock")
    ax.axhline(-1, color="#505050", lw=.8, ls=":")
    ax.axhline(.3, color="#505050", lw=.8, ls=":")
    ax.set(title="A  Receiver margin stays responsive", ylabel="Margin x of cell 2", xlim=(0, 40))
    ax.legend(loc="lower left", fontsize=9)
    ax.text(.98, .12, "Previous minimum clock = 5.29e-15", ha="right", transform=ax.transAxes, fontsize=9)
    ax = axes[0, 1]
    ax.plot(t, y[:, 4], color=blue, lw=2, label="Inward restoring flow")
    ax.plot(tc, old[:, 4], color=red, lw=1.8, ls="--", label="Previous bounded clock")
    ax.set(title="B  Recovery continues on its own clock", ylabel="Recovery h of cell 2", xlim=(0, 40))
    ax.legend(fontsize=9)
    ax = axes[1, 0]
    ax.axvspan(20, 24, color="#EAE7F3", label="Held input +0.03")
    ax.semilogy(t, np.maximum(abs(new_response[:, 3]), 1e-16), color=blue, lw=2, label="Inward restoring flow")
    ax.semilogy(tc, np.maximum(abs(oldp[:, 3]-old[:, 3]), 1e-16), color=red, lw=1.8, ls="--", label="Previous bounded clock")
    ax.set(title="C  Finite response to an input pulse", ylabel="Absolute readout change |delta a2|", xlim=(18, 40), ylim=(1e-12, .1))
    ax.legend(fontsize=9)
    ax = axes[1, 1]
    profile = next(p for p in record["profiles"] if p["duration"] == 100)
    errors = abs(np.array(profile["margin_states"])-np.array(profile["reference_states"])).max(axis=1)
    ax.semilogy(profile["times"], np.maximum(errors, 1e-16), color=blue, lw=2, label="SSPRK3 vs DOP853")
    ax.axhline(record["protocol"]["state_absolute_budget"], color=red, lw=1.4, ls="--", label="Frozen error budget")
    ax.set(title="D  Independent high-accuracy solver check", ylabel="Maximum coordinate error", xlim=(0, 100))
    ax.legend(fontsize=9)
    for ax in axes.flat:
        ax.set_xlabel("Dimensionless time")
        ax.grid(alpha=.18)
    fig.suptitle("HCSN: preserving the core field while preventing edge clock collapse", fontsize=15)
    out = HERE / "figures"
    out.mkdir(exist_ok=True)
    fig.savefig(out / "confinement_evidence.png", dpi=170)
    fig.savefig(out / "confinement_evidence.pdf")
    (out / "PROVENANCE.json").write_text(json.dumps({
        "source": str(source.relative_to(HERE)), "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "plot_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "same_dt": 1/128, "new_integrator": "SSPRK3", "old_integrator": "RK4",
        "scope": "One frozen two-cell diagnostic; different vector fields; no learning, throughput, energy, or universal response superiority claim. Values below 1e-16 are floored only for log plotting."}, indent=2)+"\n")
    print(out / "confinement_evidence.png")


if __name__ == "__main__":
    main()
