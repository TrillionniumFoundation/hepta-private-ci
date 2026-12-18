"""Finite historical observation masks. Score no new code; no policy value inference."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
import importlib.util
import json, sys

PINS={"dataset":"f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1",
      "grammar":"53295b1c5c9d7b64e35b02f43106a77f603bb5d34372cea674369acdd6dd3591",
      "verdicts":"35a2826ffb17687bdbefb5521ce3afd3734bb08eccf2b6dfe043ff94fbdc293e"}
A="ABCD"
RULES=list(product((0,1),repeat=2))


def need(v,flag):
    if not v:
        raise ValueError(flag)


def read(p,tag):
    b=p.read_bytes()
    need(sha256(b).hexdigest()==PINS[tag],tag)
    return b


def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                             allow_nan=False,default=str).encode()).hexdigest()


def load(root,data):
    path=root/"semantic_circuit/slots.py"
    read(path,"grammar")
    spec=importlib.util.spec_from_file_location("slots",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    parser=module.Circuit("shared")
    dataset=json.loads(read(data,"dataset"))["splits"]
    frozen=json.loads(read(root/"semantic_circuit/RESULT.json","verdicts"))
    need(frozen["input_sha256"]==PINS["dataset"],"verdict source")
    outputs=[]
    for split in ("router_fit","router_select"):
        for j in (0,1):
            rid=split+"-python_interval-0"+str(j)
            row,=[r for r in dataset[split] if r["episode"]["episode_id"]==rid]
            obs=row["original_encoding_cost"]["observation"]
            need(digest(obs)==row["observation_digest"],"observation digest")
            parsed={}
            for a in A:
                entries=parser.entries(obs["contract"],obs["actions"][a]["replacement"])
                need(all(key[:2]==("interval","shared-endpoint") and symbol in ("<","<=")
                         for key,symbol in entries),"interval roles")
                parsed[a]=[(("exclude","include").index(key[2]),int(symbol=="<="))
                           for key,symbol in entries]
            roles=tuple(k for k,z in parsed["A"])
            need(all(tuple(k for k,z in row)==roles for row in parsed.values()),"stable roles")
            need(sorted(tuple(z for k,z in row) for row in parsed.values())==RULES,"four combinations")
            outputs.append({"id":rid,"observation":digest(obs),"positions":parsed})
    need(len({r["observation"] for r in outputs})==4,"four distinct observations")
    by_hash={r["observation"]:r["offline_probes"] for r in frozen["fit_records"]}
    need(len(by_hash)==len(frozen["fit_records"])==8,"unique fit IDs")
    return outputs,[by_hash[r["observation"]] for r in outputs[:2]],frozen


def top(scores):
    best=[a for a,v in scores.items() if v==max(scores.values())]
    return best[0] if len(best)==1 else None


def design(pairs):
    # Coordinates are raw <= counts, never coded using the true labels.
    return [sum(z for role,z in pairs if role==j) for j in (0,1)]


def head(xy,select,cut):
    a=b=F(1)  # lambda/2 in the two-coordinate difference basis.
    c=u=v=F()
    for task in xy:
        (p,s),(q,t)=task
        x,y=design(p)
        i,j=design(q)
        dx,dy=x-i,y-j
        a+=F(dx*dx,2)
        b+=F(dy*dy,2)
        c+=F(dx*dy,2)
        u+=F(dx*(s-t),2)
        v+=F(dy*(s-t),2)
    f=F(0) if cut else c
    det=a*b-f*f
    need(a>0 and det>0,"positive definite")
    left,right=(u*b-v*f)/det,(v*a-u*f)/det
    need(a*left+f*right==u and f*left+b*right==v,"normal equations")
    scores=[]
    for opts in select:
        points={}
        for act,row in opts.items():
            x,y=design(row)
            points[act]=left*x+right*y
        scores.append(points)
    return {"diagonal":[a,b],"true_c":c,"used_c":f,"rhs":[u,v],"weight":[left,right],
            "scores_up_to_common_shift":scores,"choices":[top(z) for z in scores]}


def reasoning(xy,select):
    def obeys(rule,p):
        return all(rule[k]==z for k,z in p)
    feasible=[rule for rule in RULES
              if all(int(obeys(rule,p))==s for task in xy for p,s in task)]
    need(feasible,"no consistent rule")
    possible=[]
    for opts in select:
        outcomes=[]
        for rule in feasible:
            letters=[a for a,p in opts.items() if obeys(rule,p)]
            need(len(letters)==1,"rule prediction")
            outcomes.append(letters[0])
        possible.append(sorted(set(outcomes)))
    return {"feasible":feasible,"identified_actions":possible,
            "choices":[r[0] if len(r)==1 else None for r in possible]}


def positive_only(xy,select):
    votes=[set(),set()]
    for task in xy:
        for opts,s in task:
            if s:
                for j,z in opts:
                    votes[j].add(z)
    actions=[]
    for opts in select:
        good=[a for a,p in opts.items() if all(votes[k]=={z} for k,z in p)]
        actions.append(good[0] if len(good)==1 else None)
    return {"votes":list(map(sorted,votes)),"choices":actions}


def replay(masks,data,probes):
    xy=[]
    for row,table,pair in zip(data[:2],probes,masks,strict=True):
        values=[]
        for a in pair:
            bits=table[a]
            need(len(bits)==2 and all(type(x) is bool for x in bits),"historical public verdict")
            values.append((row["positions"][a],int(all(bits))))
        xy.append(values)
    sel=[z["positions"] for z in data[2:]]
    return {"mask":list(map("".join,masks)),"labels":[[s for _,s in task] for task in xy],
            "methods":{"edge":head(xy,sel,False),"cut":head(xy,sel,True),
                       "positive":positive_only(xy,sel),"logic":reasoning(xy,sel)}}


def review(records,data,frozen):
    # Outcomes accessed for the comparison only after sealing the full replay table.
    cache={}
    for arm in frozen["results"].values():
        for row in arm["rows"]:
            a=row["choice"]
            if a is None:
                continue
            key=row["observation"],a
            verdict=row["offline_public_cases"]
            need(verdict and all(type(x) is bool for x in verdict) and
                 cache.setdefault(key,verdict)==verdict,"grade agreement")
    by_method={name:Counter() for name in records[0]["methods"]}
    cases=Counter()
    status=[]
    used=set()
    for r in records:
        m=r["methods"]
        rules=m["logic"]["feasible"]
        options=m["logic"]["identified_actions"]
        case="+".join(r["mask"])
        tag="rules="+str(len(rules))
        cases[tag]+=1
        cases["nonzero_offdiagonal"]+=int(m["edge"]["true_c"]!=0)
        changed=m["edge"]["choices"]!=m["cut"]["choices"]
        if changed:
            cases["change_"+tag]+=1
        for j,sel in enumerate(data[2:]):
            choices=options[j]
            cases["target_"+str(j)+"_identified"]+=int(len(choices)==1)
            if m["edge"]["choices"][j] and not m["cut"]["choices"][j]:
                cases["edge_win_"+tag]+=1
                cases["edge_win_target_identified"]+=int(len(choices)==1)
            for name,fit in m.items():
                out=by_method[name]
                a=fit["choices"][j]
                if a is None:
                    out["abstain"]+=1
                    out["identified_misses"]+=int(len(choices)==1)
                    continue
                out["attempt"]+=1
                out["outside_feasible"]+=int(a not in choices)
                out["ambiguous_attempt"]+=int(len(choices)>1)
                out["nonunique_rule_attempt"]+=int(len(rules)>1)
                key=(sel["observation"],a)
                if key not in cache:
                    out["unknown"]+=1
                else:
                    out["public_pass" if all(cache[key]) else "public_fail"]+=1
                    used.add(key)
        status.append({"case":case,"n_rules":len(rules),"change":changed,
                       "choices":{k:"".join(a or "-" for a in fit["choices"]) for k,fit in m.items()}})
    return {"method_counts":by_method,"diagnostics":cases,
            "historical_public_lookup":[[h,a,cache[h,a]] for h,a in sorted(used)],
            "picks_by_mask":status}


def main(root,data_path):
    data,probes,frozen=load(root,data_path)
    pairs=list(combinations(A,2))
    records=[replay(p,data,probes) for p in product(pairs,repeat=2)]
    need(len({tuple(z["mask"]) for z in records})==len(records)==36,"full table")
    seal=digest(records)
    summary=review(records,data,frozen)
    need(seal==digest(records),"frozen choices")
    return {"schema":"hepta.interval-pairs-retrospective.v1",
            "source_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
            "pins":PINS,"design":data,"historical_fit_lookup":probes,"records":records,
            "sealed_before_grade_lookup":seal,"summary":summary,
            "counts":{"historical_fit_tasks":2,"historical_select_tasks":2,
                      "masks":36,"observations_per_mask":4,"exact_two_by_two_solves":72,
                      "rational_candidate_scores":576,"logic_rule_candidates_checked":144,
                      "new_grades":0,"new_users":0,"native_forwards":0,"encoder_calls":0}}


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),default=str,sort_keys=True,indent=2))
