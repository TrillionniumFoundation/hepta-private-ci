"""Action, gate and score sensitivity to observer-side tool renaming."""
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.study_pair import blocks
from prefix import DOMAINS,root
from ..freeze import project,empty_audit,matrix
from ..score import read_target,decide
from ..visibility import agent_view
from .agreement import collect,workflow,others,groups,stats,scores,HERE
from .fit import require
from .nameless import fit,lower_bound,mismatches,blind,rename,VERBS
from .registry import Registry


def apply(ep,translate):
    """Copy only role and tool identity fields used by the projector."""
    messages = []
    for event in ep["messages"]:
        role = event["role"]
        calls = event.get("tool_calls") or []
        require(role=="assistant" or not calls,"private action")
        messages.append(dict(role=role,tool_calls=[dict(name=translate(c["name"])) for c in calls]))
    return dict(messages=messages)


def roundtrip(episodes,source):
    """Verify the shortcut against event-by-event projections on a complete catalogue."""
    tools = sorted({c["name"] for ep in episodes for e in ep["messages"]
                    if e["role"]=="assistant" for c in e.get("tool_calls") or []})
    def design(transform):
        rows = [p for ep in episodes for p in project(transform(ep),empty_audit())]
        return matrix(rows)
    x,y = design(lambda ep:ep)
    for word in VERBS:
        registry = Registry(source,[(t,word+"_"+t) for t in tools])
        def alter(ep):
            return apply(ep,lambda a:registry.alias(source,a))
        def invert(ep):
            return apply(alter(ep),lambda a:registry.resolve(source,a))
        masked,label = design(alter)
        restored,same = design(invert)
        require(np.array_equal(masked,rename(x,word)) and np.array_equal(restored,x)
                and np.array_equal(label,y) and np.array_equal(same,y),"feature mismatch")
    return dict(episodes=len(episodes),operators=len(tools),rows=len(x),variants=len(VERBS))


def results(x,y,ids,name,domain,draw,policy,anonymous,prior):
    labels,index,mean = groups(ids)
    named = policy.apply(x)
    reference = mean(scores(named["parent"][0],y))
    require(root(labels.tolist())==prior["roster"],"changed tasks")
    table,base = {},None
    for word in ("original",*VERBS):
        z = x if word=="original" else rename(x,word)
        shifted = policy.apply(z)
        unknown = anonymous.apply(blind(z))
        require(np.array_equal(blind(z),blind(x)),"retained name feature")
        choices = {k:shifted[k] for k in ["parent","exact","loose"]}
        choices.update(blind=unknown["exact"],blind_all=unknown["all"],
                       blind_parent=unknown["parent"],canonical=named["exact"])
        if base is None:
            base = choices
        row = {}
        same = mean(scores(shifted["parent"][0],y))
        for k,(logit,route) in choices.items():
            action = scores(logit,y)
            value = mean(action)
            delta = stats(domain,value-reference,draw)
            current = stats(domain,value-same,draw)
            if k=="canonical":
                require(abs(delta["brier"]-prior["models"]["primary"]["brier"])<1e-12,
                        "baseline mismatch")
            r = mismatches(base[k],(logit,route))
            if k.startswith("blind") or k=="canonical":
                require(not any(r.values()),"identity changed")
            row[k] = dict(coverage=np.bincount(route,minlength=3).tolist(),changes=r,
                          brier=float(value[:,0].mean()),hit=float(value[:,1].mean()),
                          fixed=delta,matched=current)
        table[word] = row
    return table


def counts(panels):
    out = {}
    for word,first in next(iter(panels.values())).items():
        summary = {}
        for key in first:
            rows = [v[word][key] for v in panels.values()]
            summary[key] = {k:sum(r["changes"][k] for r in rows) for k in ("route","score","action")}
            for kind in ("fixed","matched"):
                summary[key][kind] = sum(r[kind]["pass16"] for r in rows)
        out[word] = summary
    return out


def compact(result):
    # Store full pass/fail decisions, retain only a few interval columns per arm.
    for panel in result["panel_summary"].values():
        for case in panel.values():
            for arm in case.values():
                for which in ("fixed","matched"):
                    r = arm[which]
                    arm[which] = [round(r["brier"],10),round(r["hit"],10),
                                  round(r["adjusted"][1],10),r["pass16"]]
    return result


def run(archive,folder,repository):
    a,p0,chunks,early,_ = collect(archive,folder)
    _,_,anchor,y = blocks(archive)
    require(np.array_equal(a,anchor),"changed anchors")
    first = np.vstack([x for x,_ in chunks]).astype(np.int64)
    data = workflow(folder,set(early["o4"][2]))
    valid = data.keep(data.valid)
    policy = fit(anchor,y,first,valid,lambda x:x)
    require(np.array_equal(policy.parent,p0),"parent identity")
    anonymous = fit(anchor,y,first,valid,blind)
    reference = json.loads((HERE/"agreement_results.json").read_bytes())
    values = {name:(name if name in DOMAINS else "telecom",p) for name,p in early.items()}
    values.update(others(repository,folder))
    rng = np.random.default_rng(24122674)
    panels,draws = {},{}
    for name,(domain,(x,label,ids)) in values.items():
        if domain not in draws:
            n = len(set(ids))
            draws[domain] = rng.integers(0,n,(12000,n))
        panels[name] = results(x,label,ids,name,domain,draws[domain],policy,anonymous,
                               reference["panels"][name])
    all_x = np.vstack([x for _,(x,_,_) in values.values()])
    targets = np.concatenate([y for _,(_,y,_) in values.values()])
    exact,routes = policy.apply(all_x)["exact"]
    lower = {kind:{k:lower_bound(x,t) for k,t in dict(teacher=targets,
             action=decide(exact),branch=routes).items()} for kind,x in
             [("named",all_x),("blind",blind(all_x))]}
    summary = counts(panels)
    passed = {k:all(r[k]["action"]==0 and r[k]["fixed"]==16 for r in summary.values())
              for k in summary["original"]}
    check = roundtrip(agent_view(read_target(folder,"o4")[0]),"telecom")
    return dict(summary=summary,pass_both=passed,lower=lower,roundtrip=check,
                panel_summary=panels,rows=len(all_x))


if __name__=="__main__":
    print(json.dumps(compact(run(*map(Path,sys.argv[1:]))),sort_keys=True,allow_nan=False,
                     separators=(",",":")))
