"""Regenerate CPU tables from the archived scores, sample orders and timings."""
from pathlib import Path
from statistics import mean,median
import sys
import json
from bench import np, train, data, B, T, MODES, HYPER, PREFIX, ROUNDS, signature
HERE=Path(__file__).resolve().parent


def require(ok,label):
    if not ok:
        raise ValueError(label)


def extract(r,method):
    if method=="prefix":
        return r["bp"]["prefix"]
    if method=="fast_prefix":
        return r["fast"]["prefix"]
    return r[method]


def validate(raw,methods):
    require(raw["hash"]==data.HASH and raw["sizes"]==[1003854,55770,55770]
            and raw["test_n"]==55680,"split")
    require([r["seed"] for r in raw["rows"]]==list(train.SEEDS),"incomplete seeds")
    if "settings" in raw:
        require(raw["settings"]==list(HYPER) and raw["rounds"]==ROUNDS,"local settings")
    for r in raw["rows"]:
        seed=r["seed"]
        order=np.random.default_rng(seed*173).permutation((1003854-1)//T)[:122*B]
        orig=np.random.default_rng(seed*173).integers(0,1003854-T,122*B)
        require(set(r["order"])==set(methods),"missing run")
        for k in methods:
            item=r[k]
            if k in ("bp","original","fast"):
                prefix=item["prefix"]
                require(prefix["signature"]==signature((orig if k=="original" else order)[:PREFIX*B])
                        and prefix["targets"]==PREFIX*B*T,"prefix")
                require(abs(prefix["test"]-mean(prefix["chunks"]))<1.e-10,"prefix score")
                require(item["targets"]==122*B*T and
                        item["signature"]==signature(orig if k=="original" else order),"BP order")
            elif k=="local":
                require(item["signature"]==signature(order[:PREFIX*B]) and
                        item["targets"]==PREFIX*B*T,"local order")
            elif k=="fisher":
                require(item["targets"]==1003776 and item["step"]==.5,"single update")
            require(len(item["chunks"])==15 and abs(mean(item["chunks"])-item["test"])<1.e-10
                    and min(item["cpu_s"],item["wall_s"])>0,"actual score or timing")


def header():
    print("| 方法 | 验证均值 | 测试 13 | 测试 41 | 测试 97 | 测试均值 | CPU 秒 | 墙钟秒 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")


def show(raw,method,title):
    runs=[extract(r,method) for r in raw["rows"]]
    scores=[t["test"] for t in runs]
    cols="— | — | —" if method=="fisher" else " | ".join(f"{s:.5f}" for s in scores)
    print(f"| {title} | {mean(u['valid'] for u in runs):.5f} | {cols} | {mean(scores):.5f} | "
          f"{median(u['cpu_s'] for u in runs):.3f} | {median(u['wall_s'] for u in runs):.3f} |")


def paired(raw,control,title):
    a=[r["local"] for r in raw["rows"]]
    b=[extract(r,control) for r in raw["rows"]]
    delta=[x["test"]-y["test"] for x,y in zip(a,b)]
    wins=np.mean([np.array(x["chunks"])-y["chunks"] for x,y in zip(a,b)],axis=0)<0
    def cost(key):
        ratios=[y[key]/x[key] for x,y in zip(a,b)]
        return f"{median(ratios):.3f} [{min(ratios):.3f}, {max(ratios):.3f}]"
    print(f"| {title} | {mean(delta):+.5f} | {sum(wins)}/15 | {cost('cpu_s')} | {cost('wall_s')} |")


def main(folder):
    load=lambda name:json.loads((folder/(name+".json")).read_text())
    panels={tag:load(tag) for tag in MODES}
    a=panels["put"]
    strong=load("strong")
    rec=load("receiver_bench")
    grid=load("bp_val2")
    checks=load("verify")
    trace=load("verify_trace")
    rc=load("receiver_check")
    for name,raw in panels.items():
        require(raw["mode"]==name,"channel ID")
        validate(raw,("bp","local","fisher","original") if name=="put" else ("bp","local"))
        start,other=checks[name]
        require(max(start["full_difference"].values())<1e-10 and
                max(start["solve_residual"])<1e-9 and other["full_difference"]["w"]>1e-7,
                "anchor versus nonzero feedback")
        require(max(max(v["local_fd"].values()) for v in checks[name])<1e-8,"local finite differences")
        require(max(trace[name].values())<1e-7 and trace[name]["reset"]==0,"eligibility response")
    for ck in rc.values():
        require(ck["future"]==0 and max(ck["forward"].values())<1e-8 and
                max(ck["finite_difference"].values())<1e-8,"receiver derivative")
    require(min(grid["scores"],key=lambda d:d["valid"])["multiplier"]==strong["multiplier"]
            ==grid["choice"],"BP learning rate selection")
    validate(strong,("bp","local"))
    validate(rec,("bp","local","fast"))
    reference=json.loads((HERE.parent/"debt_lm"/"put.json").read_text())
    for r,repeat,old in zip(a["rows"],strong["rows"],reference["rows"]):
        require(r["local"]["test"]==repeat["local"]["test"],"repeat drift")
        require(abs(r["original"]["test"]-old["warm"]["first"]["test"])<1e-11,
                "prior one-epoch BP")
        require(abs(r["fisher"]["test"]-old["direct"]["test"])<1e-11,"prior Fisher")
    print("## 原始反馈的合同 A\n")
    print("交叉熵以每字符比特数计，越小越好。耗时是进程 CPU 与墙钟的三个种子中位数。"
          "一次 Fisher 的三次技术重复给出同一解。学习率对照单独交错复测。\n")
    header()
    for method,title in (("original","原协议 BP 一轮"),("bp","同顺序 BP 一轮"),
                         ("prefix","同顺序 BP 前缀"),("fisher","一步 Fisher"),
                         ("local","分块局部求解")):
        show(a,method,title)
    show(strong,"bp","调学习率 BP 一轮")
    show(strong,"prefix","调学习率 BP 前缀")
    show(strong,"local","分块局部求解复测")
    print("\n## 递归接收端加静息逆滤波\n")
    header()
    for key,title in (("bp","默认 BP 一轮"),("prefix","默认 BP 前缀"),
                      ("fast","高学习率 BP 一轮"),("fast_prefix","高学习率 BP 前缀"),
                      ("local","分块局部求解")):
        show(rec,key,title)
    print("\n## 组内配对差与时间比\n")
    print("BPC 差等于局部法减对照，负值为局部法损失低。每个区段跨种子平均后统计。"
          "耗时为对照除以局部法的同种子比值，中位数后附实测极值。\n")
    print("| 同模型对照 | BPC 差 | 局部法更优区段 | CPU 时间比 | 墙钟比 |")
    print("|---|---:|---:|---:|---:|")
    for raw,control,title in ((a,"bp","原反馈 BP"),(a,"prefix","原反馈 BP 前缀"),
                              (a,"original","原协议 BP"),(a,"fisher","原反馈一步 Fisher"),
                              (strong,"bp","原反馈调学习率 BP"),(strong,"prefix","原反馈调学习率 BP 前缀"),
                              (rec,"bp","逆滤波 BP"),(rec,"fast","逆滤波高学习率 BP"),
                              (rec,"fast_prefix","逆滤波高学习率 BP 前缀")):
        paired(raw,control,title)
    print("\n## 原始反馈的激活消融\n")
    header()
    for name,title in zip(MODES,("债损","双首达","关闭债损","仅泄漏","tanh")):
        show(panels[name],"local",title+" 局部")
        show(panels[name],"bp",title+" 默认 BP")


    from lag_report import tables
    tables(folder)


if __name__=="__main__":
    main(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
