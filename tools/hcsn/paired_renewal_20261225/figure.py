"""Render the exact rate feedback, integrated pulses and actual optimal quotes."""

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import torch

from quotes import Q0, boundary, fields, step_block, velocity

mpl.rcParams.update(
    {
        "svg.fonttype": "path",
        "svg.hashsalt": "HCSN-1225",
        "font.family": ["Noto Sans CJK JP", "DejaVu Sans"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#94a3b8",
        "text.color": "#132d3f",
        "axes.labelcolor": "#284657",
        "xtick.color": "#476171",
        "ytick.color": "#476171",
        "axes.unicode_minus": False,
        "legend.frameon": False,
        "font.size": 10.5,
        "lines.linewidth": 2.3,
    }
)
NAVY, TEAL, ORANGE = "#1e487b", "#007870", "#bc4825"


def canvas():
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    fig, axs = plt.subplots(2, 2, figsize=(12, 8.4))
    fig.subplots_adjust(
        left=0.076, right=0.972, bottom=0.11, top=0.825, hspace=0.6, wspace=0.23
    )
    fig.text(
        0.055,
        0.936,
        "HCSN    /    固定息票下的触发、放电与边界传输",
        weight="bold",
        fontsize=19,
    )
    fig.text(
        0.055,
        0.891,
        "上排显示静态合同响应。下排对同一组群体逐帧重算违约边界，零相位起步，共 48 帧。",
        fontsize=12,
        color="#476171",
    )
    for ax, title in zip(
        axs.flat,
        [
            "A   股权与平滑损失",
            "B   展期压力改变放电速度",
            "C   每帧越界的群体比例",
            "D   下一层收到的两份最优报价",
        ],
    ):
        ax.grid(axis="y", color="#dce7ea", linewidth=0.7)
        ax.set_axisbelow(True)
        ax.set_title(title, loc="left", pad=10, weight="bold", fontsize=13)
        ax.margins(x=0)
    ax = axs[0, 0]
    x = torch.linspace(-0.038, 0.35, 321)
    q = x.new_tensor(Q0)
    a, p, _ = fields(q, x.clamp_min(0), boundary(q))
    ax.axvspan(-0.038, 0, color="#e3f0ed")
    ax.axvline(0.2804762887, color="#7c8e96", ls=":", lw=1.5)
    ax.plot(x, a, color=TEAL, label="Call  股权")
    ax.plot(x, p, color=ORANGE, label="Put 型损失")
    ax.text(0.27, 0.58, "静息接点", ha="right", color="#476171")
    ax.legend(loc="upper right", bbox_to_anchor=(0.81, 1), fontsize=10)
    ax.set(xlabel="对数安全距离  x", ylim=(-0.04, 1.07))
    ax = axs[0, 1]
    u = torch.linspace(-2.7, 2.15, 261)
    for rate, color in zip([0.081, 0.09, 0.099], [TEAL, NAVY, ORANGE]):
        ax.plot(
            u, velocity(u, u.new_tensor(rate)), color=color, label=f"q = {rate:.3f}"
        )
    ax.set(xlabel="输入驱动  u", ylim=(-0.04, 1.07))
    ax.legend(loc="upper left", fontsize=10)
    t = torch.arange(48)
    inp = torch.full((1, 48, 1), -0.42)
    inp[:, 0:6] = -2.6
    inp[:, 30:35] = 0.14
    inp[:, 42:] = -2.6
    prices, _, v = step_block(inp)
    end = v.flatten().cumsum(0)
    diff = 0.85 / (2 * torch.pi) * torch.sin(2 * torch.pi * end)
    for ax in axs[1]:
        ax.set(xlabel="帧序号", xticks=range(0, 49, 8), xlim=(0, 48))
        ax.axvspan(30, 35, color="#e3f0ed")
    for i, (s, c, label) in enumerate([(1, TEAL, "群体 +"), (-1, ORANGE, "群体 −")]):
        pulse = torch.diff(end + s * diff, prepend=torch.zeros(1))
        axs[1, 0].stairs(
            pulse, torch.arange(49), color=c, baseline=None, linewidth=1.9, label=label
        )
        axs[1, 1].plot(t + 1, prices[0, :, i], color=c, linewidth=1.9, marker=".", ms=4)
    axs[1, 0].legend(loc="upper left", fontsize=10)
    axs[1, 0].set_ylim(-0.03, 1.05)
    axs[1, 1].axhline(boundary(q).item(), color=NAVY, ls="--", lw=1.3)
    axs[1, 1].text(1, 1.103, "基准报价", color=NAVY)
    axs[1, 1].set_ylim(1.061, 1.137)
    fig.text(
        0.055,
        0.025,
        "下排输入依次为 −2.6、−0.42、0.14、−0.42、−2.6，长度为 6、24、5、7、6 帧。浅色区标出 5 帧增强驱动。",
        fontsize=10,
        color="#476171",
    )
    return fig


if __name__ == "__main__":
    canvas().savefig(Path(__file__).with_name("flow.svg"), metadata={"Date": None})
