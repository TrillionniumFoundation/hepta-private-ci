"""Independent diagnostics after both shadow streams have stopped."""
from collections import Counter,defaultdict
from statistics import mean

from stream_owner import require


def register(episodes,approved):
    names = set()
    for episode in episodes:
        for event in episode["messages"]:
            if event["role"]=="assistant":
                for call in event.get("tool_calls") or ():
                    require(call["requestor"]=="assistant" and call["name"] in approved,
                            "not in public schema")
                    names.add(call["name"])
    require(names,"no training aliases")
    return {k:k for k in sorted(names)}


def inspect_episode(ep,registry):
    rows,unknown = {},[]
    previous = None
    for i,m in enumerate(ep["messages"]):
        role = m["role"]
        if role=="assistant":
            calls = m.get("tool_calls") or []
            if previous=="user":
                rows[i-1] = int(bool(calls))
            for j,c in enumerate(calls):
                if c["name"] not in registry:
                    unknown.append((i,j,c["name"],previous))
        previous = role
    return rows,unknown


class Loss:
    """No hint or a discarded episode costs one in the coverage-aware comparison."""
    def __init__(self):
        self.tasks = defaultdict(Counter)

    def add(self,key,target,prediction):
        s = self.tasks[key]
        s["targets"] += 1
        s["calls"] += target
        if prediction is not None:
            call = int(prediction!=0)
            s["represented"] += 1
            s["called"] += call
            s["represented_calls"] += target
            s["mismatch"] += int(call!=target)
            s["miss"] += (1-call)*target
            s["false"] += call*(1-target)
        else:
            s["abstain"] += 1

    def result(self):
        def average(a,b):
            values = [s[a]/s[b] for s in self.tasks.values() if s[b]]
            return mean(values) if values else None
        count = Counter()
        for s in self.tasks.values():
            s["charged"] = s["mismatch"]+s["abstain"]
            count.update(s)
        require(count["targets"]==count["abstain"]+count["represented"] and
                count["miss"]+count["false"]==count["mismatch"],"loss accounting")
        return dict(tasks=len(self.tasks),represented_tasks=sum(bool(s["represented"]) for s in self.tasks.values()),
                    counts={k:count[k] for k in ("targets","calls","represented","called","represented_calls",
                                                "mismatch","miss","false","abstain","charged")},
                    conditional=average("mismatch","represented"),control=average("represented_calls","represented"),
                    charged=average("charged","targets"),always_reply=average("calls","targets"),
                    coverage=average("represented","targets"))


def score(episodes,all_results,limited_results,registry):
    c = Counter()
    aliases = set()
    lost = Counter()
    metrics = {k:Loss() for k in ("full","limited","provisional","excluded_full")}
    for (key,ep),(u,complete),(v,partial) in zip(episodes,all_results,limited_results,strict=True):
        rows,unknown = inspect_episode(ep,registry)
        stop = unknown[0][0] if unknown else None
        require(u is None and stop==v,"refusal mismatch")
        end = len(ep["messages"]) if stop is None else stop
        require(set(partial)=={k for k in complete if k<end},"prefix alignment")
        c["prefix_differences"] += sum(complete[k]!=p for k,p in partial.items())
        c["prefix_users"] += len(partial)
        c["all_users"] += len(complete)
        c["episodes"] += 1
        lost[key] += int(bool(unknown))
        if unknown:
            c["rejected"] += 1
            c["excluded_user_inputs"] += len(complete)
            c["unknown_calls"] += len(unknown)
            c["unknown_nonleading"] += sum(j!=0 for _,j,_,_ in unknown)
            c["first_refusal_nonleading"] += int(unknown[0][1]!=0)
            c["first_after_"+str(unknown[0][3])] += 1
            aliases.update(name for _,_,name,_ in unknown)
            c["prior_hints"] += sum(p is not None for p in partial.values())
        for i,target in rows.items():
            hint = partial.get(i)
            metrics["full"].add(key,target,complete[i])
            metrics["limited"].add(key,target,hint if stop is None else None)
            metrics["provisional"].add(key,target,hint)
            if unknown:
                metrics["excluded_full"].add(key,target,complete[i])
                c["excluded_targets"] += 1
                if hint is not None:
                    c["prior_"+("at_refusal" if i+1==stop else "earlier")] += 1
    stats = {k:m.result() for k,m in metrics.items()}
    require(c["episodes"]==4*len(lost),"four trials")
    c.update(tasks=len(lost),complete_tasks=sum(n==0 for n in lost.values()),
             lost_all_trials=sum(n==4 for n in lost.values()),unknown_types=len(aliases))
    equal = c["prefix_differences"]==0
    ok = equal and not c["rejected"] and all(stats[k]["charged"]<=stats[k]["always_reply"]
                                            for k in ("full","limited"))
    return dict(counts=dict(c),loss=stats,equal=equal,pass_panel=ok)
