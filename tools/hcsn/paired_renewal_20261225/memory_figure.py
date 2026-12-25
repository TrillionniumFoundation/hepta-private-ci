"""Plot measured sweep branches and finite-horizon sensitivity at the separating state."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from figure import NAVY, TEAL, ORANGE


def draw():
    folder = Path(__file__).resolve().parent
    report = json.loads((folder / "switching.json").read_text())
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12, 4.95))
    fig.subplots_adjust(left=0.078, right=0.975, top=0.77, bottom=0.218, wspace=0.245)
    fig.text(
        0.055,
        0.902,
        "HCSN    /    记忆来自双稳态，分界附近的反传代价很高",
        fontsize=18,
        weight="bold",
    )
    grid = np.array(report["switch"]["grid"])
    traj = np.array(report["switch"]["sweeps"][-1]["mean_pressure"])
    ax.plot(grid, traj[:, 0], color=TEAL, label="输入递增")
    ax.plot(grid, traj[::-1, 1], color=ORANGE, label="输入递减")
    limits = sorted(r["u"] for r in report["study"]["folds"])
    ax.axvspan(*limits, color="#e3f0ed", zorder=-5)
    ax.set(
        xlabel="输入驱动  u",
        ylabel="两路平均压力  m",
        xlim=(-0.2, 0.2),
        ylim=(-0.65, 0.65),
    )
    ax.set_xticks([-0.2, -0.1, 0, 0.1, 0.2])
    ax.legend(loc="upper left")
    ax.set_title(
        "A   每个输入保持 32 帧的往返扫描",
        loc="left",
        fontsize=12,
        weight="bold",
        pad=12,
    )
    bx.set_title(
        "B   临界输入下的平均压力导数", loc="left", fontsize=12, weight="bold", pad=12
    )
    n = np.arange(1, 65)
    for k, color, tag in [
        (1.0, TEAL, "1"),
        (report["study"]["critical"], NAVY, "2.654…"),
        (4.0, ORANGE, "4"),
    ]:
        rows = [r for r in report["bp"] if r["gain"] == k]
        a = rows[0]["multiplier"]
        analytic = report["study"]["vu"] * np.cumsum(a ** (n - 1))
        bx.semilogy(n, analytic, color=color, label="k = " + tag)
        bx.scatter(
            [r["frames"] for r in rows],
            [r["bp"] for r in rows],
            s=36,
            color=color,
            edgecolor="white",
            linewidth=0.9,
            zorder=4,
        )
    bx.set(
        xlabel="帧数",
        ylabel="对恒定驱动的灵敏度（对数轴）",
        xlim=(0, 66),
        ylim=(0.3, 1.5e7),
    )
    bx.set_xticks([0, 8, 16, 24, 32, 40, 48, 56, 64])
    bx.legend(loc="upper left")
    for item in [ax, bx]:
        item.set_axisbelow(True)
        item.grid(axis="y", color="#dce7ea", linewidth=0.7)
    fig.text(
        0.055,
        0.045,
        "左图浅色区为两个静态折点之间的范围。右图曲线由递推式求和得到，圆点是 8、32、64 帧的实际 BP。",
        color="#476171",
        fontsize=10.5,
    )
    return fig


if __name__ == "__main__":
    draw().savefig(Path(__file__).with_name("memory.svg"), metadata={"Date": None})
