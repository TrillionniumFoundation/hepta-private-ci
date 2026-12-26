"""Validate the contract A language comparison and regenerate the tables."""
import hashlib
import json
from statistics import mean, median
import sys
from pathlib import Path

from run import HERE, T, D, SEEDS, MODES, TAGS, np, data, contract, PANELS

NAMES={"put":"债损","two_hits":"双首达"}
MODELS={"wire":"边界 BP","decode":"解码 BP","warm1":"同初值 BP 首轮",
        "warm":"同初值 BP 五轮","direct":"一步 Fisher"}


def require(ok,message):
    if not ok:
        raise ValueError(message)


def seed_sha(seed):
    starts=np.random.default_rng(seed*173).integers(0,1003854-T,(5,122,64,1))
    return hashlib.sha256(starts.astype("<i8",copy=False).tobytes()).hexdigest()


def score(row,kind):
    if kind=="direct":
        d=row[kind]
        return d["test"],d["chunks"],d,d["crossings"]
    if kind in ("warm","warm1"):
        warm=row["warm"]
        d=warm["first" if kind=="warm1" else "best"]
        return d["test"],d["chunks"],warm["trace"][0] if kind=="warm1" else warm,None
    d=row[kind]
    return d["bpc"],d["chunks"],d,d["crossings"]


def validate(panel, swap, dynamics):
    h,q=contract(**PANELS["A"])
    require(dynamics["equilibrium_gap"]<1e-12 and dynamics["last_gap"]<1e-7
            and dynamics["peak_gap"]>.05,"constant drive")
    require(swap["hash"]==data.HASH and swap["norm_delta"]["h"]==swap["norm_delta"]["b"]==0,
            "fixed readout")
    for mode,raw in panel.items():
        require(raw["mode"]==mode and raw["hash"]==data.HASH and raw["parts"]==[1003854,55770,55770]
                and raw["test_tokens"]==55680,"dataset")
        check=raw["checks"]
        require(max(check["wire"].values())<2e-8 and max(check["decode"].values())<2e-8
                and check["direct"]["gradient_error"]<2e-8,"CE gradient")
        c=raw["contract"]
        require(max(abs(c[k]-v) for k,v in zip(("alpha","m","C","B","q"),
                (h.alpha,h.m,h.C,h.B,q)))<1e-12,"contract mismatch")
        require(c["mid_error"]<1e-9 and c["mid_deriv_error"]<1e-7,"table")
        d=dynamics[mode]
        require(d["impulse_error"]<1e-7 and d["dc_error"]<1e-12 and d["radius"]<1,"local response")
        require([r["seed"] for r in raw["rows"]]==list(SEEDS),"incomplete seeds")
        for i,r in enumerate(raw["rows"]):
            offset=(2*i+MODES.index(mode))%4
            require(r["order"]==list(TAGS[offset:]+TAGS[:offset]),"method order")
            for k in ("wire","decode"):
                v=r[k]
                vals=[j[1] for j in v["trace"]]
                require(v["seed"]==r["seed"] and v["starts_sha256"]==seed_sha(r["seed"])
                        and v["params"]==2401 and v["future"]==0 and len(vals)==5 and
                        v["chosen"]==1+vals.index(min(vals)),"BP comparison")
            vals=[j["valid"] for j in r["warm"]["trace"]]
            require(len(vals)==5 and r["warm"]["chosen"]==1+vals.index(min(vals)),"warm BP")
            v=r["direct"]
            ix=v["valid"].index(min(v["valid"]))
            ref=swap["quality"][mode][mode]
            require(v["params"]==2401 and v["chosen"]==v["scales"][ix]==swap["selected"][mode]
                    and v["crossings"]==ref["down"] and abs(v["test"]-ref["grade"])<1e-10,
                    "direct replay")
            for k in MODELS:
                bpc,chunks,t,cross=score(r,k)
                require(len(chunks)==15 and abs(mean(chunks)-bpc)<1.1e-8 and
                        min(t["wall_s"],t["cpu_s"])>0,"metrics")
                require(cross is None or 0<=cross<=D*55680,"crossing count")


def tables(panel,swap):
    print("## 合同 A 的逐字符预测\n")
    print("测试 BPC 越小越好。BP 成本是三个种子的中位数，Fisher 是相同权重解重复三次的中位数。"
          "下穿次数按每个种子 890,880 个单元步平均。同初值 BP 未记录下穿。\n")
    print("| 训练 | 通道 | 13 | 41 | 97 | 平均 BPC | CPU 秒 | 墙钟秒 | 平均下穿 |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for k,name in MODELS.items():
        for mode,raw in panel.items():
            bpcs,_,t,cross=zip(*(score(r,k) for r in raw["rows"]))
            cols="— | — | —" if k=="direct" else " | ".join(f"{x:.5f}" for x in bpcs)
            n="—" if cross[0] is None else f"{mean(cross):.1f}"
            print(f"| {name} | {NAMES[mode]} | {cols} | {mean(bpcs):.5f} | "
                  f"{median(u['cpu_s'] for u in t):.3f} | {median(u['wall_s'] for u in t):.3f} | {n} |")
    print("\n## 债损减双首达的配对差\n")
    print("先在每个种子内作差，再在同一文本区段上跨种子平均。"
          "负值代表使用债损后预测损失较低。Fisher 的解不依赖种子。\n")
    print("| 训练 | BPC 差 | 种子差范围 | 15 段的范围 | 债损较低的段数 |")
    print("|---|---:|---:|---:|---:|")
    for k,name in MODELS.items():
        rec=[[score(r,k) for r in panel[m]["rows"]] for m in MODES]
        ds=np.array([a[0]-b[0] for a,b in zip(*rec)])
        dc=np.mean([np.array(a[1])-b[1] for a,b in zip(*rec)],axis=0)
        seeds="—" if k=="direct" else f"{ds.min():+.6f} 至 {ds.max():+.6f}"
        print(f"| {name} | {ds.mean():+.6f} | {seeds} | {dc.min():+.6f} 至 {dc.max():+.6f} | "
              f"{sum(dc<0)}/15 |")
    print("\n## 一步 Fisher 之后固定权重互换通道\n")
    print("| 更新时用的通道 | 测试用债损，BPC / 下穿 | 测试用双首达，BPC / 下穿 | 差值 |")
    print("|---|---:|---:|---:|")
    delta=[]
    for mode in MODES:
        p,h=(swap["quality"][mode][t] for t in MODES)
        d=p["grade"]-h["grade"]
        delta.append(d)
        print(f"| {NAMES[mode]} | {p['grade']:.6f} / {p['down']} | "
              f"{h['grade']:.6f} / {h['down']} | {d:+.6f} |")
    total=swap["quality"]["put"]["put"]["grade"]-swap["quality"]["two_hits"]["two_hits"]["grade"]
    print(f"\n两条交换路径的平均值将总差 {total:+.6f} BPC 分成"
          f"固定权重换通道 {mean(delta):+.6f} 与固定通道换权重 {total-mean(delta):+.6f}。")


def gain_tables(swap,raw):
    rows=raw["rows"]
    require(raw["hash"]==data.HASH and raw["test_tokens"]==55680 and
            raw["train_tokens"]==1003776 and len(rows)==5,"gain panel")
    for p,h in ((rows[0],rows[1]),(rows[2],rows[3])):
        require(p["channel"]=="put" and h["channel"]=="two_hits" and
                abs(p["rest_derivative"]-h["rest_derivative"])<1e-12,"slope match")
    for m,row in zip(MODES,(rows[0],rows[3])):
        require(row["gain"]==.65 and abs(swap["quality"][m][m]["grade"]-row["test"])<1e-10,
                "unmatched primary")
    require(rows[-1]["gain"]==0,"control")
    print("\n## 匹配静息导数的一步更新\n")
    print("| 再生通道 | 斜率参照 | 增益 | 有效斜率 | 步长 | 验证 BPC | 测试 BPC | 下穿 |")
    print("|---|---|---:|---:|---:|---:|---:|---:|")
    for r in rows:
        require(len(r["chunks"])==15 and abs(mean(r["chunks"])-r["test"])<1e-11,"gain score")
        ref=NAMES.get(r["reference"],"关闭")
        print(f"| {NAMES[r['channel']]} | {ref} | {r['gain']:.6f} | {r['rest_derivative']:.6f} | "
              f"{r['chosen']} | {r['validation']:.6f} | {r['test']:.6f} | {r['down']} |")
    a,b,c,d=[r["test"] for r in rows[:4]]
    print(f"\n固定斜率比较曲线形状的平均差为 {(a-b+c-d)/2:+.6f} BPC，"
          f"固定形状比较两种斜率的平均差为 {(a-c+b-d)/2:+.6f} BPC。")


if __name__=="__main__":
    folder=HERE if len(sys.argv)==1 else Path(sys.argv[1]).resolve()
    load=lambda name:json.loads((folder/(name+".json")).read_text())
    panel={m:load(m) for m in MODES}
    swap=load("swap")
    validate(panel,swap,load("dynamics"))
    tables(panel,swap)
    gain_tables(swap,load("gain"))
