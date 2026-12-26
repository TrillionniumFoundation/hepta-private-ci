"""Check and summarize the device output without importing PyTorch."""
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import mean, median
import sys

if __package__:
    from . import pack
else:
    import pack

HERE = Path(__file__).resolve().parent
TEXT_SHA = "86c4e6aa9db7c042ec79f339dcb96d42b0075e16b8fc2e86bf0ca57e2dc565ed"
TAGS = ["lif", "leak", "hx"]
SEEDS = [13, 41, 97]
PER_LAYER = 435*128*128


def require(ok, label):
    if not ok:
        raise ValueError(label)


def validate(raw):
    require("error" not in raw, raw.get("error"))
    require(raw["hash"] == TEXT_SHA and raw["split"] == [1003854,55770,55770]
            and raw["tokens"] == 4997120 and raw["test_tokens"] == 55680,
            "text or split changed")
    v = raw["verify"]
    require(v["shape"] == [3,128,128] and v["ties"] > 0 and 0 < v["active"] < 3*128**2,
            "insufficient CUDA witness")
    for name, eps in [("fp64",1e-10),("fp32",2e-5)]:
        require(len(v[name]) == 3 and v[name][0] == 0 and all(0 <= x <= eps for x in v[name]),
                name+" verification failed")
    expected = [(tag,seed) for i, seed in enumerate(SEEDS) for tag in TAGS[i:]+TAGS[:i]]
    require([(r["tag"],r["seed"]) for r in raw["rows"]] == expected, "fit order")
    index = {}
    for r in raw["rows"]:
        tag, seed = r["tag"], r["seed"]
        require(r["params"] == 264513 and 0 <= r["future"] < 2e-5, "size or causality")
        require(len(r["chunks"]) == 15 and len(r["val"]) == 5 and 1 <= r["chosen"] <= 5,
                "trace shape")
        require(all(isfinite(x) and x > 0 for x in [
            *r["chunks"], *r["val"], r["bpc"], r["seconds"], r["peak_MB"]]), "score or cost")
        require(abs(mean(r["chunks"])-r["bpc"])<=5.6e-6, "chunk aggregation")
        require(r["val"][r["chosen"]-1] == min(r["val"]), "selection")
        index[tag, seed] = r
        if tag != "lif":
            require("events" not in r, "spurious events")
            continue
        e = r["events"]
        require(e["per_layer"] == PER_LAYER and all(len(e[k]) == 2 for k in (
            "by_quarter", "rates", "adjacent", "silent")), "event dimensions")
        for i, vec in enumerate(e["by_quarter"]):
            require(len(vec) == 4 and all(type(q) is int and 0 <= q <= PER_LAYER//4 for q in vec),
                    "quarter counts")
            total = sum(vec)
            require(abs(total/PER_LAYER-e["rates"][i]) < 1e-12, "inconsistent event rate")
            rep, silent = e["adjacent"][i], e["silent"][i]
            require(type(silent) is int and 0 <= silent <= 128, "silent count")
            opportunities = 435*(128-silent)
            require(128-silent <= total <= opportunities*128, "activity count")
            require(type(rep) is int and max(0,2*total-opportunities*129) <= rep <= total
                    and rep*128 <= total*127, "adjacent count")
    return index


def report(raw):
    rows = validate(raw)
    prev = json.loads((HERE.parent/"language/colab.json").read_bytes())
    prior = {(d["tag"],d["seed"]): d for d in prev["rows"]}
    v = raw["verify"]
    print("# Tiny Shakespeare 上的二值脉冲与连续边界\n")
    print(f"{raw['device']}，PyTorch {raw['torch']}，全程 {raw['total']:.2f} 秒。"
          "三种网络均为 264,513 参数。每次 610 步更新，见到 4,997,120 个训练目标。"
          "每个种子用验证最低点选择检查点，评估 55,680 个测试目标。"
          "下表的测试 BPC 越低越好，训练秒数含验证，峰值为 CUDA 分配增量。\n")
    print("| 模型 | 种子 13 / 41 / 97 测试 BPC | 平均 BPC | 平均秒 | 平均峰值 MB |")
    print("|---|---|---:|---:|---:|")
    for tag in TAGS:
        group = [rows[tag,s] for s in SEEDS]
        scores = ' / '.join(f"{r['bpc']:.6f}" for r in group)
        print(f"| {tag} | {scores} | {mean(r['bpc'] for r in group):.6f} | "
              f"{mean(r['seconds'] for r in group):.3f} | {mean(r['peak_MB'] for r in group):.2f} |")
    print("\n下表的差为前者减后者，负数表示前者预测更准。耗时比为同一行前者除以后者，"
          "按种子配对取中位数。把测试段按原顺序分成 15 组，每组 29 块，组内先对三个种子求均值。"
          "相邻组可能相关，区间为观测极值。\n")
    print("| 对比 | BPC 均差 | 种子差范围 | 组差范围 | 前者更准的组数 | 耗时比 |")
    print("|---|---:|---|---|---:|---:|")
    for a,b in [("hx","lif"),("leak","lif"),("hx","leak")]:
        pairs = [(rows[a,s],rows[b,s]) for s in SEEDS]
        delta = [x["bpc"]-y["bpc"] for x,y in pairs]
        chunks = [mean(x["chunks"][i]-y["chunks"][i] for x,y in pairs) for i in range(15)]
        ratio = median(x["seconds"]/y["seconds"] for x,y in pairs)
        print(f"| {a} / {b} | {mean(delta):+.6f} | [{min(delta):+.6f}, {max(delta):+.6f}] | "
              f"[{min(chunks):+.5f}, {max(chunks):+.5f}] | "
              f"{sum(d < 0 for d in chunks)}/15 | {ratio:.4f} |")
    print("\n## 真实硬脉冲\n")
    print(f"每种子每层有 {PER_LAYER:,} 个单元时步。每个 128 步窗口依序切成四段。"
          "连续事件表示同一窗口同一单元相邻两步均发放。连续事件除以总发放数，"
          "可区分单次脉冲与连续发放。静默数统计测试期间从未发放的单元。\n")
    print("| 种子 | 层 | 发放数 | 总率 | 第 1 到 4 段的事件率 | 连续事件占发放 | 静默数 |")
    print("|---:|---:|---:|---:|---|---:|---:|")
    for s in SEEDS:
        e = rows["lif",s]["events"]
        for i,vec in enumerate(e["by_quarter"]):
            quarters = ' / '.join(f"{q*4/PER_LAYER:.2%}" for q in vec)
            count = sum(vec)
            repeat = f"{e['adjacent'][i]/count:.2%}" if count else "—"
            print(f"| {s} | {i+1} | {count:,} | {e['rates'][i]:.3%} | {quarters} | "
                  f"{repeat} | {e['silent'][i]} |")
    print("\n## 数值与因果检查\n")
    print(f"独立的合成校验输入共 49,152 个单元时步，含 {v['ties']:,} 次恰到阈值，"
          f"共 {v['active']:,} 次发放。该输入不计入上表。\n")
    print("| 格式 | 输出最大误差 | 输入梯度最大误差 | 循环权重梯度最大误差 |")
    print("|---|---:|---:|---:|")
    for precision in ("fp64","fp32"):
        print("| " + precision + " | " + " | ".join(f"{x:.4g}" for x in v[precision]) + " |")
    print()
    for tag in ("leak","hx"):
        gap = max(abs(rows[tag,s]["bpc"]-prior[tag,s]["bpc"]) for s in SEEDS)
        print(f"{tag} 和[原运行](../language/colab.json)同种子测试 BPC 最大偏差 {gap:.6f}。\n")
    print(f"改变第 64 步及以后输入，前 63 步 logits 的最大差为 "
          f"{max(d['future'] for d in raw['rows']):.3g}。本次测试为短文本上的探索性复核。"
          "残差网络、投影和前馈层仍用稠密计算，不能由脉冲率推出硬件能耗。\n")


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"colab.json"
    raw = path.read_bytes()
    require(len(raw)<11000, "oversize")
    report(json.loads(raw))
    print(f"打包脚本输出 SHA-256 为 `{sha256(pack.payload()).hexdigest()}`。"
          f"[原始结果](colab.json)共 {len(raw):,} 字节，SHA-256 为 `{sha256(raw).hexdigest()}`。")
