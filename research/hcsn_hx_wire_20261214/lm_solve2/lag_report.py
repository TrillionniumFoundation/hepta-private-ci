"""Audit validation-only schedules and matched-budget replay."""
from statistics import mean,median
import json
from local import data,np,train,T


def require(ok,label):
    if not ok:
        raise ValueError(label)


def compare(rows,methods):
    require([r["seed"] for r in rows]==list(train.SEEDS),"unfinished matched comparison")
    for r in rows:
        for method in methods:
            v=r[method]
            require(min(v["cpu_s"],v["wall_s"])>0 and len(v["chunks"])==15
                    and abs(mean(v["chunks"])-v["test"])<1e-10,"lagged estimates")
            if method not in ("fast","epoch"):
                require(v["targets"]==r["lag"]["targets"],"different token counts")


def line(title,rows,method):
    obs=[r[method] for r in rows]
    average=lambda key:mean(x[key] for x in obs)
    metric=lambda key:median(x[key] for x in obs)
    print(f"| {title} | {obs[0]['targets']:,} | {average('valid'):.6f} | {average('test'):.6f} | "
          f"{metric('cpu_s'):.3f} | {metric('wall_s'):.3f} |")


def pair(title,rows,method):
    trials=[(r["lag"],r[method]) for r in rows]
    diffs=np.mean([np.asarray(x["chunks"])-z["chunks"] for x,z in trials],axis=0)
    ratios=lambda key:median(z[key]/x[key] for x,z in trials)
    print(f"| {title} | {mean(x['test']-z['test'] for x,z in trials):+.6f} | "
          f"{sum(diffs<0)}/15 | {ratios('cpu_s'):.3f} | {ratios('wall_s'):.3f} |")


def tables(folder):
    load=lambda name:json.loads((folder/(name+".json")).read_text())
    matched,controls,epoch=map(load,("matched","transfer","equal_budget"))
    for trial in (matched,controls,epoch):
        require(trial["hash"]==data.HASH and trial["test_n"]==55680
                and trial["sizes"]==[1003854,55770,55770],"split")
    search=load("delayed_val")+load("delayed_scale")
    best=min(search,key=lambda x:x["val"])
    config=best["settings"]
    require(matched["config"]==controls["config"]==config and epoch["config"][1:]==config[1:],
            "selected hyperparameters")
    require(matched["derivative"]["local_surrogate_abs_error"]<1e-8
            and matched["derivative"]["full_bp_w_difference"]>1e-6,"surrogate derivative")
    rows=matched["rows"]
    compare(rows,("lag","instant","matched","fast"))
    require(abs(rows[0]["lag"]["valid"]-best["val"])<1e-10,"selected validation replay")
    for r in rows:
        require(r["lag"]["signature"]==r["matched"]["signature"]==r["instant"]["signature"] and
                r["lag"]["targets"]==config[0]*config[1]*T,"identical minibatches")
    compare(epoch["rows"],("lag","matched"))
    require(epoch["rows"][0]["lag"]["targets"]==122*64*T,"full comparison")
    panels={}
    for key in ("put","two_hits","no_put","tanh"):
        arms=[r for r in controls["rows"] if r["mode"]==key]
        compare(arms,("lag","matched","epoch") if key=="put" else ("lag","matched"))
        panels[key]=arms
    for a,b,e in zip(rows,panels["put"],epoch["rows"]):
        require(abs(b["epoch"]["test"]-e["matched"]["test"])<1e-10 and
                abs(a["lag"]["test"]-b["lag"]["test"])<1e-10 and
                abs(a["matched"]["test"]-b["matched"]["test"])<1e-10,
                "independent matched replay")
    print("\n## 短延迟资格迹与同调度 BP\n")
    print("所有行使用静息逆滤波的合同 A。除最后两行的满轮实验外，"
          "局部解、直接截去历史的对照与同调度 BP 使用同样的 288×16 个训练块。"
          "另列出前面选出的高学习率 122×64 BP，用来分离更新次数的影响。\n")
    print("| 方法 | 预测目标数 | 验证 BPC | 测试 BPC | CPU 秒 | 墙钟秒 |")
    print("|---|---:|---:|---:|---:|---:|")
    for method,title in (("fast","122×64 高学习率 BP"),("instant","288×16 无资格迹"),
                         ("lag","288×16 前向资格迹"),("matched","288×16 同调度 BP")):
        line(title,rows,method)
    line("488×16 前向资格迹",epoch["rows"],"lag")
    line("488×16 同调度 BP",epoch["rows"],"matched")
    print("\n每组以资格迹减对照计算 BPC 差，以对照除以资格迹计算时间比。"
          "区段胜出代表该区段按三个种子平均后的损失较低。\n")
    print("| 对照 | BPC 差 | 资格迹更优段数 | CPU 时间比 | 墙钟比 |")
    print("|---|---:|---:|---:|---:|")
    pair("高学习率大批 BP",rows,"fast")
    pair("无资格迹",rows,"instant")
    pair("同调度 BP",rows,"matched")
    pair("满轮同调度 BP",epoch["rows"],"matched")
    print("\n## 同调度激活复测\n")
    print("固定批量 16、288 次更新、同一组训练块。激活组按顺序运行，计时只作组内参考。\n")
    print("| 方法 | 预测目标数 | 验证 BPC | 测试 BPC | CPU 秒 | 墙钟秒 |")
    print("|---|---:|---:|---:|---:|---:|")
    for key,title in zip(panels,("合同 A 债损","双首达","关闭债损","tanh")):
        line(title+" 资格迹",panels[key],"lag")
        line(title+" BP",panels[key],"matched")
