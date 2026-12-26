from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from math import comb
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_uniform.run import HERE as BASIS,BASIS as PRIOR,lock as prior_lock,strict,save
from ..direct_flight_uniform.solve import mix,installed,size
from ..direct_flight_uniform.tree import setup
from ..direct_flight_margin.codec import width,pack,receive,confirm
from .automaton import compile_bank,compare,expand,refine,separate
from .wire import encode_bank,decode_bank


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","automaton.py","wire.py","test_codec.py",
         "../direct_flight_uniform/source.json","../direct_flight_uniform/results.json",
         "../direct_flight_uniform/run.py","../direct_flight_uniform/solve.py",
         "../direct_flight_uniform/tree.py","../direct_flight_margin/codec.py",
         "../direct_flight_obscured/results.json","../direct_flight/simulator.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def compact(p,paid,codes):
    original = compile_bank(p,paid,codes)
    raw = encode_bank(paid,*original)
    rows,roots,ack = decode_bank(raw,paid,len(codes))
    confirm(bytes([len(codes)]),ack)
    visits = compare(p,paid,codes,rows,roots)
    clipped = expand(p,paid,rows,roots)
    compare(p,paid,clipped,*original)
    distinctions = separate(rows,paid)
    s = len(rows)
    plain,counts = refine(p,paid,codes)
    check(len(original[0])==counts[-1]==s and sum(distinctions.values())==comb(s,2),"minimum")
    # At handoff the receiver needs only the current continuation index.
    for i in range(s):
        for b in (0,1):
            tx = pack(i,b,s)
            index,flag = receive(tx,s)
            confirm(tx,pack(index,flag,s))
            check((index,flag)==(i,b),"handoff")
    return dict(frame=raw.hex(),ack=ack.hex(),cold=len(raw)+len(ack),states=s,roots=roots,
                nodes=plain,rounds=counts,distinguish=distinctions,visits=visits,width=width(s)),clipped


def payoff(cold,slope):
    # Strictly greater worst-regret savings after k full batches iff
    # k*slope>cold. Record finite favorable ranges as well.
    if slope>0:
        return [max(1,strict(cold,slope)),None]
    if slope==0:
        return [1,None] if cold<0 else []
    end = -((-cold)//slope)-1
    return [1,end] if end>=1 else []


def transfer(paid,q,sol,prior,targets):
    weights = tuple(map(F,sol["weights"]))
    codes = installed(q,paid,sol)
    check(len(weights)==len(codes) and sum(weights)==1 and min(weights)>0,"mixture")
    p = setup(q,paid)[0]
    bank,restored = compact(p,paid,codes)
    each = []
    for code,reference in zip(codes,restored,strict=True):
        table,bits = compact(p,paid,[code])
        check(bits==(reference,),"one table")
        each.append(table)
    single = sum(w*t["cold"] for w,t in zip(weights,each,strict=True))
    moving = sum(w*2*(t["width"]-1) for w,t in zip(weights,each,strict=True))
    cold = bank["cold"]
    b = len(codes)
    chosen = 2*int(b>1)
    first = 2*(width(b)-1)
    change = 2*(width(bank["states"])-1)
    for i in range(b):
        for flag in (0,1):
            raw = pack(i,flag,b)
            confirm(raw,pack(*receive(raw,b),b))
    whole = 5+(size(p,paid)*b+7)//8  # four fixed bytes, one echo
    results = {}
    for key,row in targets.items():
        n,m,k,total,_ = row["terms"]
        reference = prior["targets"][key]
        regret,net,asks = mix((n,m,k,total),paid,restored,weights)
        check(save([regret,net,asks])==[reference[a] for a in ("regrets","increment","attempts")],
              "replay")
        delta = F(reference["delta"])
        original = reference["costs"]
        tariffs = dict(bank=(cold,first),selector=(cold,chosen),dedicated=(cold+16,9*chosen),
                       moving=(cold,first+(n-1)*change),one=(0,single),one_moving=(0,n*single+(n-1)*moving),
                       one_dedicated=(0,single+16),installed=(0,first),
                       bitmap=(original["cold_bank"],original["bundled"]),
                       joined_bitmap=(whole,original["bundled"]))
        wins = {label:payoff(cost,delta-recurring) for label,(cost,recurring) in tariffs.items()}
        results[key] = dict(delta=delta,changes=reference["costs"]["changing"],
                            charges=tariffs,wins=wins,paid_vs_hidden={})
    return dict(bank=bank,selected=each,targets=results,one=single,joined_bitmap=whole,
                original=prior["targets"][next(iter(targets))]["costs"]["cold_bank"])


def compare_rates(paid,hidden):
    for goal,row in paid["targets"].items():
        other = hidden["targets"][goal]
        for name,(cost,recurring) in row["charges"].items():
            previous,running = other["charges"][name]
            diff = cost-previous
            slope = row["delta"]-other["delta"]+running-recurring
            row["paid_vs_hidden"][name] = dict(cold_difference=diff,per_batch=slope,span=payoff(diff,slope))


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data,old = [json.loads((d/"results.json").read_bytes()) for d in (BASIS,PRIOR)]
    check(data["source"]==prior_lock() and data["prior"]==digest(old),"archive")
    out = dict(source=source,prior=digest(data),index=data["index"],tables={})
    targets = data["tables"]
    for token in sorted(targets,reverse=order=="1"):
        row = targets[token]
        q = tuple(row["terms"][:4])
        role,group,method = next(k.split("/") for k,v in data["index"].items() if v==token)
        control = old["tables"][old[role][group][method]]["hidden"]
        records = {}
        for name in sorted(row["transfer"],reverse=order=="1"):
            sol = row[name] if name!="prior" else dict(control,support=control["policies"])
            records[name] = transfer(name=="paid",q,sol,row["transfer"][name],targets)
        compare_rates(records["paid"],records["hidden"])
        out["tables"][token] = save(records)
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
