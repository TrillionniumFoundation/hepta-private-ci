"""Cold public controller. Reads only the JSON transcript supplied on standard input."""
import functools
import json
from pathlib import Path
import sys
import time

def matching(tokens,facts,functions,value):
    index={v:i for i,v in enumerate(functions)}
    allowed={t:(1<<len(functions))-1 for t in tokens}
    for fact in facts:
        values=value(fact["input"])
        allowed[fact["token"]]&=sum(1<<index[f] for f,v in values.items() if v==fact["actual_value"])
    masks=[allowed[t] for t in tokens]
    terminal=(1<<len(tokens))-1
    successors=0
    @functools.cache
    def suffix(mask):
        nonlocal successors
        if mask==terminal:return 1
        options=masks[mask.bit_count()]&~mask
        result=0
        while options:
            bit=options&-options;options-=bit;successors+=1;result+=suffix(mask|bit)
        return result
    total=suffix(0)
    seen={0};support=[0 for _ in tokens]
    for k in range(len(tokens)):
        future=set()
        for mask in seen:
            options=masks[k]&~mask
            while options:
                bit=options&-options;options-=bit
                if suffix(mask|bit):
                    support[k]|=bit;future.add(mask|bit)
        seen=future
    return {"compatible_bijections":total,"possibilities":{t:sorted(f for f,j in index.items() if s&(1<<j)) for t,s in zip(tokens,support,strict=True)},
            "memo_states":suffix.cache_info().currsize,"count_transitions":successors}

def reply(obj):
    print(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)

def run(repo):
    sys.path.insert(0,str(repo))
    from experiments.stateful_tool_loop_v2 import belief,planner,common,exposure
    intro=json.loads(sys.stdin.readline());arm=intro["arm"]
    public=[s.encode("ascii") for s in intro["probe_bodies"]]
    assert arm in ("frozen","adaptive","ordinary") and len(public)==7
    measures={}
    for n in (4,7):
        raws=public[:n];facts=[]
        for raw in raws:
            b=exposure.parse(raw)
            assert b["request"]["operation"]=="probe" and b["observation"]["resolution"]=="new"
            facts.append({"token":b["request"]["arguments"]["token"],"input":b["request"]["arguments"]["input"],
                          "actual_value":b["observation"]["outcome"]["staged_value"]})
        tokens=b["context"]["tokens"]
        t=time.perf_counter_ns();dp=matching(tokens,facts,common.FUNCTIONS,common.function_values);dpt=time.perf_counter_ns()-t
        t=time.perf_counter_ns();dfs=belief.possibilities(tokens,facts);dfst=time.perf_counter_ns()-t
        assert all(dp[k]==dfs[k] for k in ("compatible_bijections","possibilities"))
        measures[str(n)]={"memo":dp,"dfs_enumeration_nodes":dfs["enumeration_nodes"],"dp_ns":dpt,"dfs_ns":dfst}
    if intro["phase"]=="learn":
        # Retain only the selected sources. The two matched full-history arms retain all seven.
        state=belief.checkpoint(public[:4 if arm=="frozen" else 7])
        assert belief.checkpoint(belief.restore(state))==state
        reply({"state":state,"kernel_checks":measures})
        return
    assert intro["phase"]=="goal"
    state=intro["state"];restored=belief.restore(state)
    assert set(restored)==set(public[:4 if arm=="frozen" else 7])
    dp=measures["7"]["memo"];goal=intro["goal"]
    reply({"status":"READY","source_count":len(restored)})
    for line in sys.stdin:
        p=json.loads(line);steps=[v.encode("ascii") for v in p["steps"]]
        decision=planner.decide(state,goal,steps,p["intents"])
        if arm=="ordinary" and len(steps)==1:
            # The ordinary policy selects using independently computed public matching supports.
            read=exposure.parse(steps[0]);x=read["observation"]["outcome"]["value"]
            vals=common.function_values(x)
            eligible=[token for token,fs in sorted(dp["possibilities"].items()) if fs and all(vals[f]==goal for f in fs)]
            token=eligible[0] if eligible else None
            proposed=(decision["next_action"] or {}).get("arguments",{}).get("token")
            assert proposed==token
            if proposed is not None:decision["next_action"]["arguments"]["token"]=token
            decision["ordinary_independently_selected_token"]=token
        reply(decision)

if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
