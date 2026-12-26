"""Reconcile pinned reports with local SDK panels and independently sum the counters."""
import itertools
import json
from pathlib import Path
import sys

from scan_steps import check, material, HERE


def sdk(f):
    peer = f["sdk_student.json"]
    hosts = f["sdk_runner.json"]
    trial = json.loads((HERE/"sdk_trial.json").read_bytes())
    student = json.loads((HERE/"sdk_student.json").read_bytes())
    check(trial["versions"]==hosts["versions"])
    imitation = trial["imitation"]
    attempts = (sum(g["verified"]+g["replay_duplicates"] for g in trial["groups"])
                +imitation["fit_runs"]+sum(x["verified"] for x in imitation["observations"]))
    check(attempts==491 and hosts["teachers"]==imitation["fit_runs"])
    check(peer["fields"][:3]==["complete","host_match","calls"])
    refs = {r["name"]:r for r in student["states"]}
    counted = 0
    totals = {}
    aliases = dict(unique="unique",firstmax="first",ridge="bag",cg="bag",
                   association="union",known="manual")
    for src,dst in dict(empty="empty",first="forward",second="reverse",both="opposite").items():
        k = (0 if src=="empty" else 2 if src=="both" else 1)
        state = hosts["states"][src]
        check(state["actions"]==104*k and state["sessions"]==40*k==refs[dst]["received"])
        for panel,n in (("familiar",10),("compose",5)):
            rows = peer["results"][src]["tally"][panel]
            counted += len(rows)*n
            for policy,(values,digest) in rows.items():
                check(len(values)==len(peer["fields"]) and len(digest)==64)
                check(0<=values[0]<=n and values[0]==values[1])
                if policy in aliases:
                    ref = refs[dst]["results"][aliases[policy]][panel]
                    item = totals.setdefault(policy,[0,0,0])
                    item[0] += 1
                    item[1] += int(values[0]==ref["correct"])
                    item[2] += int(values[2]==ref["calls"])
    check(counted==hosts["students"] and sum(v[0] for v in totals.values())==44)
    check(all(v[0]==v[1] for v in totals.values()))
    ident = f["sdk_identify.json"]
    maps = ident["mappings"]
    check(len(maps)==24 and {tuple(x["mapping"]) for x in maps}==set(itertools.permutations(range(4))))
    for method,pair in ident["success"].items():
        check(pair==[sum(x["success"][method][k] for x in maps) for k in (0,1)])
    exact = f["sdk_exact.json"]
    check(exact["steps"]*15*4==exact["comparisons"])
    check(exact["flips"]["rank_one"]==len(exact["ties"])==4)
    return dict(local=[attempts,student["sdk_runs"]],student=counted,counts=totals,
                success=ident["success"],comparisons=exact["comparisons"],
                flips=exact["flips"],q24=exact["q24_errors"])


def ticket(f):
    def split(s,key="novel"):
        for metric,value in s["all"].items():
            check(value==s["legacy"][metric]+s[key][metric])
        check(s["all"]["rows"]==4700 and s[key]["rows"]==586)
    table = []
    for seed in ("41","83","127"):
        frozen = f["anchor.json"]["records"][seed]["batches"]["16"]["soft"]
        split(frozen)
        check(sum(frozen["requested"])==1238)
        guard = f["guard.json"][seed]["models"]["both"]["scores"]["scaled"]
        actual = guard["actual"]["2"]
        split(actual)
        overlay = f["overlay_score.json"][seed]["both_scaled"]["previous"]
        split(overlay,"mixed")
        for a,b in (("all","all"),("legacy","legacy"),("novel","mixed"),("correct","correct")):
            check(actual[a]==overlay[b])
        check(sum(overlay["splits"].values())==586)
        check(sum(overlay["feasible"].values())==overlay["splits"]["neither"])
        rn = f["recurrent.json"][seed]["scores"]
        def feedback(name):
            end = rn[name]["end"]
            v = end["feedback"]
            split(v)
            for k in ("legacy","novel","all"):
                check(v[k]["complete"]==end["observed"][k]["complete"])
            return [v[k]["complete"] for k in ("novel","all")]
        table.append([sum(frozen["correct"]),sum(guard["candidates"]),sum(actual["correct"]),
                      actual["lost"],actual["novel"]["complete"],overlay["splits"]["neither"],
                      feedback("suffix"),feedback("bp")])
    return table


def native(f):
    x = f["node-after-ack-archive-comparison.json"]
    check(len(x["groups"])==6 and all(g["same_archive_bytes"] for g in x["groups"].values()))
    members = sum(v["member_count"] for v in x["groups"].values())
    d = f["node-directory-native-execution.json"]
    check(d["compiled_from_published_archive"] and not d["whole_node_qualified"])
    check(len(d["commands"])==4 and all(c["exit_code"]==0 for c in d["commands"]))
    exe = {c["label"]:json.loads(c["stdout"]) for c in d["commands"] if c["label"].startswith("execute-")}
    step = exe["execute-step"]
    check(step["all_input_and_output_guards"] and not exe["execute-transport"]["caller_fd_closed_on_refusal"])
    w = f["worker-native-execution.json"]
    check(w["all_pass"] and not w["whole_worker_qualified"])
    check(all(c["compile_returncode"]==c["returncode"]==0 for c in w["cases"]))
    a = f["ack-diagnostic-native-regression.json"]
    check(a["machine"]=="aarch64" and not a["qemu_used"])
    fixed = a["profiles"]["fixed"]
    passed = fixed["observation"]["passed"]
    check(passed==len(fixed["roster"]) and fixed["observation"]["exit_code"]==0)
    return [x["source_count"],members,step["step_cases"],exe["execute-transport"]["ownership_cases"],
            len(w["cases"]),passed]


def joining(f):
    x = f["summary.json"]
    check(not x["production"] and not x["measured_public_network"])
    out = []
    check(len({r["job"] for r in x["runs"]})==16)
    for g in x["groups"]:
        runs = [r for r in x["runs"] if (r["batch"],r["quota"])==(g["batch"],g["quota"])]
        check(len(runs)==g["runs"]==4 and len(g["windows"])==2)
        for j,w in enumerate(g["windows"]):
            windows = [r["windows"][j] for r in runs]
            check(all(v["budget"]==w["budget"] for v in windows))
            row = [g["batch"],g["quota"],w["budget"]//10**9]
            for key,label in (("original","original"),("fixture","recorded")):
                late = 0
                for v in windows:
                    s = v[key]
                    check(s["successor_late_ns"]==max(s["successor_from_release_ns"]-w["budget"],0))
                    late += int(s["successor_late_ns"]>0)
                check(late==w[label+"_successor_late"])
                check(sum(v[key]["past_last_deadline"] for v in windows)==w[label+"_after_all"])
                row.append(late)
            out.append(row)
    return out


def recalc(f):
    summary = f["SUMMARY.json"]
    check(sum(g["trials"] for g in summary["groups"])==summary["trials"]==32)
    check(all(sum(g["task_rows_by_node"].values())==512*g["trials"] for g in summary["groups"]))
    check(summary["trials"]*512==summary["correct_rows"])
    routes = [g["task_rows_by_node"] for g in summary["groups"] if g["arm"]=="adaptive"]
    prices = f["price_dual_capacity.json"]
    totals = []
    for name in ("retention","coverage"):
        t = prices[name]
        opt = t["independent_min"]
        check(opt["wins"]==30-len(set(t["unwinnable"])))
        check(opt["total"][0]<=t["loss_at_most"] and opt["total"][1]>=t["required_hits"])
        loss = [v[0] for v in opt["period_loss_hits"]]
        check(opt["passed"]==(max(loss)<=0))
        totals.append([opt["wins"],max(loss)])
    return dict(sdk=sdk(f),ticket=ticket(f),native=native(f),joining=joining(f),
                adaptive=routes,price=totals,production=False)


if __name__=="__main__":
    print(json.dumps(recalc(material(Path(sys.argv[1]),"105")),sort_keys=True,separators=(",",":")))
