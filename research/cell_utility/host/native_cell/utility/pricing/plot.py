"""Render the observed primary curve and its simultaneous band from result.json."""
from bisect import bisect_right
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt
from matplotlib.ticker import FormatStrFormatter


def render(font):
    folder = Path(__file__).parent
    result = json.loads((folder/"result.json").read_bytes())["primary"]
    table = result["segments"]
    a,b = table["host_cal"],table["joint"]
    grid = sorted({r[0] for r in a+b})
    cost = .01*result["joint_cost"]["native"]["seconds"]
    radius = result["inference"]["band_radius"]
    def loss(rows, q, t):
        _, fp, fn = rows[bisect_right([r[0] for r in rows],q)-1]
        return t*fp+(1-t)*fn

    xs, ys = [], []
    for left, right in zip(grid,grid[1:]):
        for q in (left,right):
            t = q/(1<<24)
            xs.append(t)
            ys.append((loss(a,left,t)-loss(b,left,t)-cost)*1000)
    low = [v-1000*radius for v in ys]
    high = [v+1000*radius for v in ys]
    font_manager.fontManager.addfont(font)
    family = font_manager.FontProperties(fname=font).get_name()
    plt.rcParams.update({"font.family":family, "axes.unicode_minus":False, "font.size":10,
                         "text.color":"#203449", "axes.labelcolor":"#203449",
                         "xtick.color":"#415568", "ytick.color":"#415568"})
    fig,(left,right) = plt.subplots(1,2,figsize=(10,4.1),sharey=True)
    fig.subplots_adjust(top=.73,bottom=.19,left=.09,right=.98,wspace=.10)
    fig.text(.053,.90,"逐次原生读取相对已校准宿主的净收益",size=16)
    fig.text(.053,.815,"每次决策的归一化损失差 × 1,000     •     蓝线为估计值，浅蓝为近似 95% 同时带，橙色标出下沿高于零的区间",size=10)
    for ax in (left,right):
        ax.set_ylim(-19,29)
        ax.grid(axis="y",color="#e1e8ee",lw=.7)
        ax.set_axisbelow(True)
        ax.fill_between(xs,low,high,color="#cde5ef")
        ax.fill_between(xs,0,low,where=[v>0 for v in low],color="#cf5c11")
        ax.plot(xs,ys,color="#00678b",lw=1.4)
        ax.axhline(0,color="#374656",lw=.9,linestyle="--")
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0,pad=5)
        ax.set_yticks([-15,-10,-5,0,5,10,15,20,25])
    left.set_xlim(0,1)
    left.set_xlabel("全部代价阈值")
    right.set_xlim(.40,.52)
    right.set_xlabel("局部放大")
    right.xaxis.set_major_formatter(FormatStrFormatter("%.2f"))
    right.annotate("0.44324 至 0.44491", xy=(.444,1.7),xytext=(.463,17),
                   color="#a5450a",arrowprops=dict(arrowstyle="->",color="#a5450a"))
    fig.savefig(folder/"thresholds.png", dpi=155)
    plt.close(fig)


if __name__ == "__main__":
    render(sys.argv[1])
