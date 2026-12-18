"""Check all deterministic runs and regenerate the direct-update tables."""
import json
from statistics import median, mean

from train import SEEDS, data


def require(ok,label):
    if not ok:
        raise ValueError(label)


def check(record):
    require(record["hash"]==data.HASH and record["parts"]==[1003854,55770,55770]
            and record["test_tokens"]==55680,"direct protocol")
    if "train_tokens" in record:
        require(record["train_tokens"]==1003776,"direct targets")
    if "chunks" in record:
        require(len(record["chunks"])==15 and
                abs(mean(record["chunks"])-record["test"])<1e-10,"direct scores")


def validate(run):
    check(run)
    require(run["ridge"]==.001 and run["params"]==2401 and run["slope"]<0,"descent")
    require(run["scales"]==[0,.125,.25,.5,1.] and
            run["scales"][run["valid"].index(min(run["valid"]))]==run["chosen"],"selection")
    require(run["check"]["gradient_error"]<2e-8 and run["check"]["asymmetry"]<1e-11,"derivatives")


def direct_tables(folder):
    load=lambda name:json.loads((folder/(name+".json")).read_text())
    raw,first,controls,replay,schur,decoded=map(load,
        ("solve","fisher","controls","replay","schur","decode"))
    check(raw)
    validate(first)
    check(replay)
    check(schur)
    simple,dyn=raw["rank_bigram"],raw["rank_trigram"]
    require(simple["max_logit_error"]<1e-10 and dyn["rank"]==81
            and dyn["max_inverse_error"]<1e-10,"assignment")
    for row in (simple,dyn):
        require(row["params"]==2401 and abs(mean(row["chunks"])-row["test"])<1e-10,"assignment scores")
    direct=controls["decode"]["metrics"]
    require(direct=={k:v for k,v in first.items() if k not in ("cpu_s","wall_s")},"direct repeat")
    print("\n## 无时间反传的直接求解\n")
    print("权重写入方式与适用条件见[推导](FISHER_ZH.md)。"
          "前两行为单次实验，后三行的耗时为同一解交错计时三次的中位数。\n")
    print("| 方法 | 选中步长 | 验证 BPC | 测试 BPC | CPU 秒 | 墙钟秒 |")
    print("|---|---:|---:|---:|---:|---:|")
    for name,row in (("二元投影",simple),("三元轨迹拟合",dyn)):
        print(f"| {name} | — | {row['validation']:.5f} | {row['test']:.5f} | "
              f"{row['cpu_s']:.3f} | {row['wall_s']:.3f} |")
    for tag in ("decode","front_leak","tanh"):
        obj=controls[tag]
        r=obj["metrics"]
        validate(r)
        require(len(obj["times"])==3 and min(map(min,obj["times"]))>0,"repeat timing")
        cpu,wall=map(median,zip(*obj["times"]))
        print(f"| Fisher {tag} | {r['chosen']} | {min(r['valid']):.5f} | {r['test']:.5f} | "
              f"{cpu:.3f} | {wall:.3f} |")
    s=schur["metrics"]
    require(s["dense_dimension"]==1296 and s["schur_dimension"]==256 and
            schur["update_l2_difference"]<1e-8 and abs(s["test"]-direct["test"])<1e-9
            and s["chosen"]==direct["chosen"] and s["residual"]<1e-10,"Schur parity")
    print(f"\n矩阵自由求解经过 {s['iterations']} 次迭代，"
          f"完整线性系统残差 {s['residual']:.3g}，"
          f"与密集解的参数更新差范数 {schur['update_l2_difference']:.3g}。\n")
    require([r["seed"] for r in replay["rows"]]==list(SEEDS),"replay seeds")
    order=["direct","cold","warm"]
    for i,(r,prev) in enumerate(zip(replay["rows"],decoded["rows"])):
        require(r["order"]==order[i:]+order[:i],"timing order")
        require(all(r["cold"][k]==prev[k] for k in ("selected_sha256","trace","starts_sha256",
                                                    "bpc","chosen")),"cold BP drift")
        require(all(r["direct"][k]==first[k] for k in ("chosen","test","valid")),"direct drift")
        warm=r["warm"]
        require(len(warm["trace"])==5 and warm["chosen"]==min(
                warm["trace"],key=lambda a:a["valid"])["epoch"],"warm selection")
        for label in ("first","best"):
            require(abs(warm[label]["test"]-mean(warm[label]["chunks"]))<1e-10,"warm test score")
    print("## 串行交错复测\n")
    print("在同一进程中轮换三种训练方式，统一使用解码 HX。BP 运行三个种子，"
          "直接解技术重复三次。BP 第一轮指五轮学习率计划的第一个检查点。"
          "每轮只用验证集决定最终选择，计时包含验证。\n")
    print("| 方案 | 测试 13 | 测试 41 | 测试 97 | 测试均值 | CPU 中位秒 | 墙钟中位秒 |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    rows=replay["rows"]
    for name,trial in (
        ("随机初值 BP 五轮",[(r["cold"]["bpc"],r["cold"]) for r in rows]),
        ("二元初值 BP 首轮",[(r["warm"]["first"]["test"],r["warm"]["trace"][0]) for r in rows]),
        ("二元初值 BP 五轮",[(r["warm"]["best"]["test"],r["warm"]) for r in rows]),
        ("二元初值 Fisher 一步",[(r["direct"]["test"],r["direct"]) for r in rows])):
        scores,time=zip(*trial)
        split="— | — | —" if "Fisher" in name else " | ".join(f"{b:.5f}" for b in scores)
        print(f"| {name} | {split} | {mean(scores):.5f} | "
              f"{median(t['cpu_s'] for t in time):.3f} | {median(t['wall_s'] for t in time):.3f} |")
