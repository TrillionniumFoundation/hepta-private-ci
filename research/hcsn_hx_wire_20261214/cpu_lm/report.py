"""Regenerate the tables and check the archived CPU-LM invariants without training."""
from pathlib import Path
import hashlib
import json
import math
from statistics import mean, median
import sys

from direct_report import direct_tables
from train import TAGS, SEEDS, FLAGS, EPOCHS, D, B, T, data, np

HERE=Path(__file__).resolve().parent
SIZE=[1003854,55770,55770]


def require(ok, claim):
    if not ok:
        raise ValueError(claim)


def starts(seed):
    digest=hashlib.sha256()
    rng=np.random.default_rng(seed*173)
    for _ in range(EPOCHS):
        offset=rng.integers(0,SIZE[0]-T,((SIZE[0]-1)//(T*B),B,1))
        digest.update(offset.astype("<i8",copy=False).tobytes())
    return digest.hexdigest()


def read(folder):
    load=lambda name: json.loads((folder/name).read_text())
    files=[load(f"run_{seed}.json") for seed in SEEDS]
    decoded, bi, bounds=map(load,("decode.json","bigram.json","stability.json"))
    table={}
    for f in files+[decoded,bi]:
        require(f["parts"]==SIZE and f["hash"]==data.HASH and f["test_tokens"]==55680,
                "canonical data split")
    require(bi["train_tokens"]==1003853 and bi["bytes"]==16900
            and len(bi["chunks"])==15 and abs(mean(bi["chunks"])-bi["bpc"])<1e-8,"count model")
    require(bounds["hash"]==data.HASH and bounds["entries"]==64*T*D and
            [v["bits"] for v in bounds["probes"]]==[4,6,8,10,12,16],"probe scope")
    expected=1.35/(2.6*.171)*(1.62+.38*(.8*bounds["lc"]+1.3*bounds["lp"]))
    require(abs(expected-bounds["global_bound"])<1e-12,"inverse gain")
    for v in bounds["probes"]:
        require(0<=v["max_error"]<=v["bound"]+1e-11 and
                abs(v["bound"]-expected*v["wire_error"])<1e-12,"inverse inequality")
    for pos, (seed,f) in enumerate(zip(SEEDS,files)):
        require(f["seed"]==seed and f["flags"]==list(FLAGS),"build and seed")
        tags=TAGS[3*pos:]+TAGS[:3*pos]
        require([r["tag"] for r in f["rows"]]==list(tags) and
                all(r["seed"]==seed for r in f["rows"]),"run order or incomplete seed")
        require(set(f["check"])==set(TAGS),"verification coverage")
        for d in f["check"].values():
            require(set(d)=={"e","w","h","b","forward"} and d["forward"]<=1e-11
                    and max(d.values())<=2e-8,"forward or VJP parity")
    require([r["seed"] for r in decoded["rows"]]==list(SEEDS) and
            all(r["tag"]=="decode" for r in decoded["rows"]),"decoder coverage")
    require(decoded["check"]["recovery"] <=1e-11 and max(decoded["check"].values())<=2e-8,
            "inverse check")
    starts_by_seed={s:starts(s) for s in SEEDS}
    for f in files+[decoded]:
        require(f["train_tokens"]==4997120,"training token budget")
        for r in f["rows"]:
            require(r["params"]==2401 and r["future"]==0 and
                    r["starts_sha256"]==starts_by_seed[r["seed"]],"params or sample order")
            require(len(r["selected_sha256"])==64,"parameter digest")
            require(len(r["trace"])==5 and all(math.isfinite(a) and math.isfinite(b)
                    for a,b in r["trace"]),"training log")
            vals=[b for a,b in r["trace"]]
            require(r["chosen"]==1+vals.index(min(vals)),"checkpoint selected on validation")
            require(0<=r["clip_count"]<=610 and r["max_grad"]>0,"gradient stats")
            require(r["cpu_s"]>0 and r["wall_s"]>0 and r["bpc"]>0 and len(r["chunks"])==15
                    and abs(mean(r["chunks"])-r["bpc"])<=1.1e-8,"scores and timings")
            if r["tag"] not in ("tanh","attn"):
                require(0<=r["crossings"]<=55680*D,"boundary counts")
            table[r["tag"],r["seed"]]=r
    require(len(table)==27,"fit count")
    return table, bi, bounds


def tables(table, bi, bounds):
    print("## 逐字符预测\n")
    print("三个种子各有 55,680 次测试预测。验证与测试列为 BPC，成本列为三个种子中位数。"
          "下穿比例为测试时由正变为非正的单元步数除以全部单元步数。\n")
    print("| 模型 | 验证 | 测试 13 | 测试 41 | 测试 97 | 测试均值 | CPU 秒 | 墙钟秒 | 下穿 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for tag in TAGS+("decode",):
        rows=[table[tag,s] for s in SEEDS]
        v=mean(min(a[1] for a in r["trace"]) for r in rows)
        bpc=[r["bpc"] for r in rows]
        w=median(r["wall_s"] for r in rows)
        c=median(r["cpu_s"] for r in rows)
        crossing="—" if rows[0]["crossings"] is None else f"{mean(r['crossings'] for r in rows)/(55680*D):.3%}"
        print(f"| {tag} | {v:.5f} | "+" | ".join(f"{b:.5f}" for b in bpc)
              +f" | {mean(bpc):.5f} | {c:.2f} | {w:.2f} | {crossing} |")
    print(f"| bigram | {bi['val']:.5f} | — | — | — | {bi['bpc']:.5f} | {bi['cpu_s']:.4f} | "
          f"{bi['wall_s']:.4f} | — |\n")
    print("## 同种子和同文本的配对差\n")
    print("差值等于左侧减右侧，负值代表左侧预测损失较小。先将每个区段的配对差跨种子平均，"
          "再统计 15 个连续区段的取值范围与左侧胜出的区段数。CPU 比值取三对比值的中位数。\n")
    print("| 配对 | 平均差 | 种子最小至最大 | 区段最小至最大 | 左侧更优区段 | CPU 比值 |")
    print("|---|---:|---:|---:|---:|---:|")
    for a,b in [("hx","leak"),("hx","no_call"),("hx","no_panic"),("front","hx"),
                ("front","front_leak"),("decode","front"),("decode","front_leak"),
                ("hx","tanh"),("front","tanh"),("decode","tanh"),("hx","attn"),
                ("front","attn"),("decode","attn")]:
        pairs=[(table[a,s],table[b,s]) for s in SEEDS]
        seed=np.array([u["bpc"]-v["bpc"] for u,v in pairs])
        chunk=np.mean([np.array(u["chunks"])-v["chunks"] for u,v in pairs],axis=0)
        ratio=median(u["cpu_s"]/v["cpu_s"] for u,v in pairs)
        print(f"| {a} − {b} | {seed.mean():+.5f} | {seed.min():+.5f} 至 {seed.max():+.5f} | "
              f"{chunk.min():+.5f} 至 {chunk.max():+.5f} | {sum(chunk<0)}/15 | {ratio:.3f} |")
    print("\n## 边界量化与接收端恢复\n")
    print(f"基于插值表的误差放大上界系数为 {bounds['global_bound']:.6f}。"
          "探针固定随机初值，使用训练段的开头 64 个上下文。\n")
    print("| 位数 | 最大边界误差 | 最大恢复误差 | 恢复均方根误差 | 理论上界 | 超出 tanh 开区间 |")
    print("|---:|---:|---:|---:|---:|---:|")
    for r in bounds["probes"]:
        print(f"| {r['bits']} | {r['wire_error']:.6g} | {r['max_error']:.6g} | "
              f"{r['rms_error']:.6g} | {r['bound']:.6g} | {r['abs_ge_one']:,} |")


if __name__=="__main__":
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    tables(*read(folder))
    direct_tables(folder)
