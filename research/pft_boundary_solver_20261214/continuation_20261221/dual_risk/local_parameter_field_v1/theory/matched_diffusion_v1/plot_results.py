"""Plot saved quadrature results without repeating the numerical experiment."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).parent / "cloud_v2/RESULTS.json"
    raw = source.read_bytes()
    expected = "6383550eee492f7a7f0dfb9db8eb2336b799dc586061b9208dd519266765b0ec"
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Saved cloud result identity differs")
    data = json.loads(raw)
    if not data["all_passed"]:
        raise ValueError("Numerical checks did not pass")
    points = sorted(data["expected_boundary_roots"], key=lambda p: p["epsilon"])
    epsilon = [p["epsilon"] for p in points]
    energy = [p["energy_from_terminal_entropy"] for p in points]
    mean = [p["terminal_mean"][0] for p in points]
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "svg.fonttype": "none", "axes.titleweight": "semibold"})
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.2))
    titles = ["Control energy", "Mean terminal parameter"]
    values = [energy, mean]
    limits = [data["deterministic_limit"]["energy"], data["deterministic_limit"]["terminal"]]
    for ax, title, y, reference in zip(axes, titles, values, limits):
        ax.plot(epsilon, y, color="#246B9B", marker="o", markersize=6, linewidth=2,
                label="Matched diffusion, same expected NLL")
        ax.axhline(reference, color="#B86A21", linestyle="--", linewidth=1.6,
                   label="Deterministic limit")
        ax.set_xscale("log")
        ax.set_xlabel(r"Diffusion scale $\varepsilon$ (log scale)")
        ax.set_title(title, loc="left", fontsize=13)
        ax.grid(True, which="major", color="#DDE3E8", linewidth=.7)
        ax.legend(frameon=False, fontsize=9, loc="upper left")
    fig.suptitle("A solved boundary within the fixed convex scalar model", x=.075,
                 ha="left", fontsize=16, fontweight="semibold", y=.99)
    fig.text(.075, .90, r"$T=0.8$, $G=1.4$, expected terminal NLL $\alpha=0.2$; six fixed noise levels.",
             fontsize=11, color="#46535F")
    fig.text(.075, .035, "Source: saved Colab quadrature results (13/13 checks). Ordinary float64 diagnostics; no training-speed claim.",
             fontsize=9, color="#46535F")
    fig.subplots_adjust(left=.075, right=.98, top=.79, bottom=.18, wspace=.25)
    args.output.mkdir(parents=True, exist_ok=True)
    for extension in ("png", "svg"):
        destination = args.output / ("Hepta_PFT_Matched_Diffusion_20261221_0bf8." + extension)
        if destination.exists():
            raise FileExistsError(destination)
        fig.savefig(destination, dpi=180, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
