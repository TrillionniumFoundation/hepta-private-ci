"""Static independent cross-check. No import or execution of the target program."""
from collections import Counter
from hashlib import sha256
from itertools import combinations_with_replacement, product
from pathlib import Path
import json,lzma,sys

PINS={"implication.py":"53c10f0fce1b99c59355dc445a24db1ceb1baa34f0b78f7219b24270cd938100",
      "GRAPH.json":"c64187db1cdfe896e66c864d8f280f610f4d09c8cb46f868c3acf754d4b92696",
      "INTERVAL_PAIRS_RESULT.json.xz":"dccc887b0cd580fc9919af90083cbf7aadd306be0ab7d5fdea435329908afd8b"}


def need(ok,tag):
    if not ok:
        raise ValueError(tag)


def advance(st,q,y):
    return tuple(min(2,a+(b!=y)) for a,b in zip(st,q,strict=True))


def adaptive(states,tests):
    # Backwards reachability. Include the constant query; no informative restriction.
    depth={s:0 for s in states if s.count(2)>=3}
    for t in range(1,10):
        layer=[]
        for s in states:
            if s in depth:
                continue
            if any(all(advance(s,q,y) in depth for y in (0,1)) for q in tests):
                layer.append(s)
        depth.update({s:t for s in layer})
        if len(depth)==len(states):
            return depth
    raise ValueError("incomplete adaptive search")


def disjoint(st,queries):
    # Explicitly construct all allowed response strings as bit integers. No distance formula.
    seen=set()
    for i,b in enumerate(st):
        if b==2:
            continue
        bits=sum(q[i]<<j for j,q in enumerate(queries))
        allowed={bits}
        if b==0:
            allowed.update(bits^(1<<j) for j in range(len(queries)))
        if seen & allowed:
            return False
        seen.update(allowed)
    return True


def fixed(states,tests):
    pending=set(states)
    result={}
    for t in range(10):
        for qs in combinations_with_replacement(tests,t):
            ready={s for s in pending if disjoint(s,qs)}
            result.update({s:t for s in ready})
            pending-=ready
            if not pending:
                return result
    raise ValueError("incomplete nonadaptive search")


def disagreement(guess,bits,unit):
    mismatch=[a!=b for a,b in zip(guess,bits,strict=True)]
    if unit=="source":
        return int(any(mismatch[:2]))+int(any(mismatch[2:]))
    return sum(mismatch)


def main(root):
    items={name:(root/name).read_bytes() for name in PINS}
    need(all(sha256(b).hexdigest()==PINS[name] for name,b in items.items()),"artifacts")
    model=json.loads(items["GRAPH.json"])
    records=json.loads(lzma.decompress(items["INTERVAL_PAIRS_RESULT.json.xz"]))
    # Rule order: exclude bit first, include bit second. Truth recorded via the public fit grades.
    rules=list(product((0,1),repeat=2))
    def accept(rule,p):
        return int(not any(rule[i]!=v for i,v in p))
    data=[d["positions"] for d in records["design"]]
    probes={str(i)+a:tuple(accept(r,p) for r in rules) for i,opts in enumerate(data[:2])
            for a,p in opts.items()}
    need([list(r) for r in rules]==model["rules"],"rules")
    need(all(tuple(q)==probes[k] for k,q in model["queries"].items()),"query signatures")
    tests=sorted(set(probes.values()))
    need(set(map(tuple,model["queries"].values()))=={q for q in tests if len(set(q))>1},"family")
    slots=[[next(a for a,p in opts.items() if accept(r,p)) for opts in data[2:]] for r in rules]
    truth=[i for i in range(4) if all(probes[str(k)+a][i]==all(bits)
           for k,d in enumerate(records["historical_fit_lookup"]) for a,bits in d.items())]
    need(truth==[1],"historical fit assignment")
    reference=slots[truth[0]]
    for obs,a in zip(records["design"][2:],reference,strict=True):
        need(any(h==obs["observation"] and b==a and bits and all(bits)
                 for h,b,bits in records["summary"]["historical_public_lookup"]),"public reference")
    def pick(candidates):
        return [next(iter(v)) if len(v)==1 else None for v in
                ({slots[i][j] for i in candidates} for j in (0,1))]
    states=list(product(range(3),repeat=4))
    adaptive_cost=adaptive(states,tests)
    fixed_cost=fixed(states,tests)
    need(all(adaptive_cost[s]<=fixed_cost[s] for s in states),"adaptivity dominance")


    by_mask={tuple(d["mask"]):d for d in records["records"]}
    check_counts={k:Counter() for k in ("none","source","event")}
    base=Counter()
    qcosts={"clean_record":Counter(),"one_source_including_clean":Counter(),
            "all_consistent_histories":Counter()}
    states_seen=set()
    todo=[]
    need(len(by_mask)==len(model["rows"])==36 and set(by_mask)=={tuple(x["mask"]) for x in model["rows"]},"masks")
    for row in model["rows"]:
        mask=tuple(row["mask"])
        item=by_mask[mask]
        qs=[probes[str(i)+a] for i,x in enumerate(mask) for a in x]
        expected=list(zip(*qs,strict=True))
        actual=tuple(y for z in item["labels"] for y in z)
        need(expected[1]==actual and row["graph"]==item["methods"]["logic"]["choices"],"original")
        for history in product((0,1),repeat=4):
            state=tuple(disagreement(candidate,history,"source") for candidate in expected)
            if min(state)>1:
                continue
            states_seen.add(state)
            pair=str((fixed_cost[state],adaptive_cost[state]))
            qcosts["all_consistent_histories"][pair]+=1
            if state[1]<=1:
                qcosts["one_source_including_clean"][pair]+=1
            if history==actual:
                qcosts["clean_record"][pair]+=1
                need(state==tuple(row["state"]),"record state")
                need(row["fixed"][0]==fixed_cost[state]==len(row["fixed"][1]) and
                     disjoint(state,[probes[n] for n in row["fixed"][1]]),"optimal code")
                need(row["adaptive"]==model["policy"][str(state)],"initial policy")
                todo.append(state)
            clean_pick=pick([i for i in range(4) if expected[i]==history])
            for unit,t in (("source",1),("event",1),("none",0)):
                if disagreement(actual,history,unit)>t:
                    continue
                selected=pick([i for i in range(4) if disagreement(expected[i],history,unit)<=t])
                ctr=check_counts[unit]
                ctr["groups_of_observations"]+=1
                if history==actual:
                    need(row[unit]==selected,"original predictions")
                    base[unit]+=sum(v is not None for v in selected)
                for prefix,picks in (("",selected),("naive_",clean_pick)):
                    for got,want in zip(picks,reference,strict=True):
                        ctr[prefix+("abstain" if got is None else "correct" if got==want else "wrong")]+=1
    need(check_counts==model["counts"] and base==model["graph_holdouts"],"count tables")
    need(qcosts["clean_record"]==model["fixed_vs_adaptive"],"recorded costs")
    visited=set()
    while todo:
        st=todo.pop()
        if st in visited:
            continue
        visited.add(st)
        length,name=model["policy"][str(st)]
        need(adaptive_cost[st]==length,"minimax")
        if length:
            children=[advance(st,probes[name],bit) for bit in (0,1)]
            need(max(adaptive_cost[s] for s in children)==length-1,"both answers")
            todo.extend(children)
        else:
            need(name=="done" and st.count(2)>=3,"terminal")
    need(len(visited)==len(model['policy']),"policy closure")
    return {"schema":"hepta.implication-adversarial-history-review.v1","pins":PINS,
            "source_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
            "mask_count":len(by_mask),"compared_counts":check_counts,"original_nonabstain":base,
            "reference":reference,"all_costs_by_histories":qcosts,"all_budget_states":len(states),
            "compatible_states_from_masks":len(states_seen),"all_policy_states_verified":len(visited),
            "all_state_cost_histogram":Counter(str((fixed_cost[s],adaptive_cost[s])) for s in states),
            "max_policy_length":max(depth for depth,_ in model["policy"].values()),
            "model_calls":0,"grader_calls":0,"original_program_executions":0}


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),indent=2,sort_keys=True))
