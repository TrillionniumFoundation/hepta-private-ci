"""Closed-form plots for THEORY_ZH.md section 7.3, B=1 and H=1.

The price p uses the model's mean terminal-error scale: lambda_theory = 4*p.
This script evaluates analytic formulas only. It imports no model or trainer.
"""
from pathlib import Path
import csv
import hashlib
import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

DIRECTORY = Path(__file__).resolve().parent
THEORY_SHA256 = "6c996d2c351a7a25d1820fa7aeb15536e7a5d2c2e4b6b721be08bb9498711e61"
STEM = "analytic_service_portfolio"
BUDGET, HORIZON = 1.0, 1
K = 55.0 / 144.0
ALPHA = 51.0 * BUDGET / 160.0
ZETA = math.exp(-ALPHA / 4.0)
ZETA_GAP = -math.expm1(-ALPHA / 4.0)
PRICE_CRITICAL = K*K*ALPHA*ZETA_GAP / (2.0*BUDGET)


def curves(point_count=401):
    normalized = np.linspace(0.0, 1.0, point_count, dtype=np.float64)
    price = normalized * PRICE_CRITICAL
    discriminant = np.sqrt(ZETA*ZETA + 4.0*ZETA_GAP*normalized)
    # Rationalization preserves 1-u near the all-idle boundary u=exp(-alpha*q).
    one_minus_u = (
        2.0*ZETA_GAP*(1.0-normalized) / (2.0-ZETA+discriminant)
    )
    per_mode = -np.log1p(-one_minus_u)/ALPHA
    # Exact closed-simplex boundary limits, not finite softmax parameters.
    per_mode[0], per_mode[-1] = 0.25, 0.0
    idle = 1.0 - 4.0*per_mode
    spent = 4.0*BUDGET*per_mode
    terminal_difference = ZETA*np.expm1(ALPHA*(0.25-per_mode))
    terminal_error = K*K*terminal_difference**2
    service_charge = price*spent
    total = terminal_error+service_charge
    onehot_error = K*K/4.0 * (
        (ZETA*math.expm1(-3.0*ALPHA/4.0))**2 + 3.0*ZETA_GAP**2
    )
    onehot_total = onehot_error+price*BUDGET
    return dict(
        normalized_price=normalized, service_price=price,
        q_each=per_mode, q_idle=idle, service_spent=spent,
        mean_terminal_error=terminal_error, service_charge=service_charge,
        total_cost=total, onehot_mean_terminal_error=np.full_like(price, onehot_error),
        onehot_total_cost=onehot_total,
    )


def check_formulas(data):
    q, idle, price = data["q_each"], data["q_idle"], data["service_price"]
    # The direct price formula independently checks the mean/sum factor of four.
    direct_u = (ZETA+np.sqrt(ZETA*ZETA+8.0*price*BUDGET/(K*K*ALPHA)))/2.0
    direct_q = -np.log(direct_u)/ALPHA
    np.testing.assert_allclose(q, direct_q, rtol=0, atol=2e-15)
    np.testing.assert_allclose(4.0*q+idle, 1.0, rtol=0, atol=2e-15)
    np.testing.assert_allclose(
        data["service_spent"]+BUDGET*idle, BUDGET, rtol=0, atol=2e-15
    )
    np.testing.assert_allclose([q[0], idle[0], q[-1], idle[-1]],
                               [.25, 0, 0, 1], rtol=0, atol=0)
    assert np.all(q[1:-1] > 0) and np.all(idle[1:-1] > 0)
    assert np.all(np.diff(q) < 0) and np.all(np.diff(idle) > 0)
    assert np.all(data["total_cost"] < data["onehot_total_cost"])
    # Each-coordinate KKT derivative for E_mean + p*B*sum(q_m).
    u = np.exp(-ALPHA*q)
    residual = -.5*K*K*ALPHA*u*(u-ZETA)+price*BUDGET
    assert float(np.abs(residual).max()) < 1e-14
    assert 0 < ALPHA < 4.0*math.log(2.0)/3.0
    np.testing.assert_allclose(data["mean_terminal_error"][-1],
                               K*K*ZETA_GAP**2, rtol=2e-14, atol=0)
    np.testing.assert_allclose(data["service_charge"],
                               price*data["service_spent"], rtol=0, atol=0)
    np.testing.assert_allclose(data["total_cost"],
                               data["mean_terminal_error"]+data["service_charge"],
                               rtol=0, atol=0)
    return dict(
        mean_error_price_conversion="lambda_theory = 4 * p",
        maximum_direct_formula_difference=float(np.abs(q-direct_q).max()),
        maximum_kkt_residual=float(np.abs(residual).max()),
        simplex_and_service_accounting=True,
        boundary_limits_and_positive_interior=True,
        strictly_below_onehot_total=True,
    )


def write_csv(data):
    fields = [
        "normalized_price", "service_price", "price_critical", "service_budget", "horizon",
        "q_text", "q_audio", "q_image", "q_video", "q_idle", "service_spent",
        "mean_terminal_error", "service_charge", "total_cost",
        "onehot_mean_terminal_error", "onehot_total_cost", "solution_kind",
        "source_theory_sha256",
    ]
    path = DIRECTORY / f"{STEM}.csv"
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        last = len(data["normalized_price"])-1
        for index in range(last+1):
            row = {key: float(values[index]) for key, values in data.items()
                   if key != "q_each"}
            row.update(price_critical=PRICE_CRITICAL, service_budget=BUDGET,
                       horizon=HORIZON, source_theory_sha256=THEORY_SHA256)
            row.update({f"q_{mode}": float(data["q_each"][index])
                        for mode in ("text", "audio", "image", "video")})
            row["solution_kind"] = (
                "relative_face_boundary_limit" if index == 0 else
                "idle_vertex_boundary_limit" if index == last else
                "finite_softmax_interior"
            )
            writer.writerow({key: format(value, ".17g") if isinstance(value, float)
                             else value for key, value in row.items()})
    return path


def draw(data):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.labelcolor": "#25354A", "text.color": "#25354A",
        "xtick.color": "#43546B", "ytick.color": "#43546B",
        "svg.fonttype": "none", "svg.hashsalt": "hepta-joint-clock-analytic-v1",
    })
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 6.9))
    fig.subplots_adjust(left=.07, right=.985, top=.81, bottom=.24, wspace=.25)
    fig.suptitle("Analytic calibration: simultaneous HCSN service",
                 x=.07, y=.96, ha="left", fontsize=19, fontweight="semibold")
    fig.text(.07, .905, "Synthetic renewal target · not a natural benchmark",
             fontsize=12, color="#52657C")
    x = data["normalized_price"]
    blue, purple, orange, green = "#0072B2", "#8E5AA7", "#D55E00", "#00856A"
    active, = axes[0].plot(x, data["q_each"], color=blue, lw=2.5,
                           label="Each of text, audio, image, video")
    inactive, = axes[0].plot(x, data["q_idle"], color=purple, lw=2.5, label="Idle")
    for line, values in ((active, data["q_each"]), (inactive, data["q_idle"])):
        axes[0].scatter([0, 1], [values[0], values[-1]], s=48,
                        facecolors="white", edgecolors=line.get_color(),
                        linewidths=1.6, zorder=5, clip_on=False)
    axes[0].set(title="(a) Optimal service shares", ylabel="Share of the step cap",
                ylim=(-.025, 1.035))
    axes[0].set_yticks([0, .25, .5, .75, 1])
    axes[0].legend(loc="upper left", fontsize=9.5, frameon=False)
    axes[1].plot(x, data["mean_terminal_error"], color=blue, lw=2.2,
                 label="Mean terminal error")
    axes[1].plot(x, data["service_charge"], color=orange, lw=2.2,
                 label="Service charge")
    axes[1].plot(x, data["total_cost"], color=green, lw=3.0, label="Optimal total")
    axes[1].plot(x, data["onehot_total_cost"], color=purple, lw=2.2, ls="--",
                 label="One-hot total (boundary comparator)")
    axes[1].set(title="(b) Terminal error and priced service", ylabel="Cost",
                ylim=(0, float(data["onehot_total_cost"][-1])*1.12))
    axes[1].ticklabel_format(axis="y", style="sci", scilimits=(-3, -3), useMathText=True)
    axes[1].legend(loc="upper left", fontsize=9.5, frameon=False)
    for axis in axes:
        axis.set_xlim(0, 1)
        axis.set_xticks([0, .25, .5, .75, 1])
        axis.set_xlabel(r"Normalized service price $p/p_{\mathrm{crit}}$", labelpad=10)
        axis.grid(True, color="#DDE4EC", lw=.65, alpha=.8)
        axis.set_axisbelow(True)
        axis.title.set_fontsize(12)
    fig.text(.07, .115,
             "Endpoints are closed-simplex boundary limits; finite five-way softmax realizes only 0 < p/pcrit < 1.",
             fontsize=10, color="#43546B")
    fig.text(.07, .071,
             f"B = 1, H = 1  |  pcrit = {PRICE_CRITICAL:.10g} mean-error units per service  |  Source: THEORY_ZH.md §7.3",
             fontsize=10, color="#43546B")
    description = (
        "Closed-form synthetic renewal calibration, not a natural benchmark. "
        f"B=1; H=1; THEORY_ZH.md SHA256={THEORY_SHA256}; "
        "mean-error price p; finite five-way softmax applies only to 0<p/pcrit<1."
    )
    png, svg = DIRECTORY/f"{STEM}.png", DIRECTORY/f"{STEM}.svg"
    fig.savefig(png, dpi=180, facecolor="white",
                metadata={"Title": "Analytic HCSN service calibration", "Description": description})
    fig.savefig(svg, facecolor="white",
                metadata={"Title": "Analytic HCSN service calibration", "Description": description,
                          "Creator": "plot_analytic.py", "Date": None})
    plt.close(fig)
    return png, svg


def main():
    actual_theory_sha = hashlib.sha256((DIRECTORY/"THEORY_ZH.md").read_bytes()).hexdigest()
    if actual_theory_sha != THEORY_SHA256:
        raise RuntimeError("The frozen theory source changed; re-review the plotted formulas.")
    data = curves()
    checks = check_formulas(data)
    csv_path = write_csv(data)
    paths = [Path(__file__).resolve(), csv_path, *draw(data)]
    print(json.dumps({
        "profile": {"B": BUDGET, "H": HORIZON, "price_critical": PRICE_CRITICAL,
                    "points": len(data["normalized_price"]), "theory_sha256": THEORY_SHA256},
        "checks": checks,
        "artifacts": {path.name: {"bytes": path.stat().st_size,
                                "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                      for path in paths},
    }, indent=2))


if __name__ == "__main__":
    main()
