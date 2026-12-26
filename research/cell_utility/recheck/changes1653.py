"""Independent re-count of source transfers, pressure on routing and E6 price limits."""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import sys
from .changes1115 import HERE,changes,git,need

S=1<<64


def talk(data):
    need(data["order"]==["false_call","miss","balanced","perfect"])
    groups=data["groups"]
    totals=groups["all"]
    parts=[groups[k] for k in ("easy","hard")]
    for key in ("positions","calls","dialogues"):
        need(sum(p[key] for p in parts)==totals[key])
    values={}
    for name,r in totals["methods"].items():
        for j in (0,1,3):
            need(sum(p["methods"][name][j] for p in parts)==r[j])
        for sample in [totals,*parts]:
            pos=sample["calls"]
            neg=sample["positions"]-pos
            f,m,metric,good=sample["methods"][name]
            need(0<=f<=neg and 0<=m<=pos and 0<=good<=sample["dialogues"])
            score=1-(F(f,neg)+F(m,pos))/2
            need(abs(float(score)-metric)<2e-15)
            if sample is totals:
                values[name]=score
    need(len(values)==23 and totals["positions"]==230 and not data["changed_predictions"])
    top=max(values,key=values.get)
    return dict(best=top,best_balanced=str(values[top]),bp=str(values["bp"]),
                above_half=sum(v>F(1,2) for v in values.values()),
                above_55=sum(v>F(11,20) for v in values.values()))


def latency(data):
    n=data["development"]
    need(data["runs"]==15 and n==4608 and data["warmups"]==2)
    times={}
    for name,measure in data["per_pass_ns"].items():
        for k,d in measure.items():
            x=sorted(d)
            need(len(x)==15 and x[0]>0)
            q=[(3*x[1]+2*x[2])/5,x[7],(2*x[12]+3*x[13])/5]
            for v,w in zip(q,data["per_word_ns"][name][k],strict=True):
                need(isclose(v/n,w,rel_tol=1e-14))
            if k=="wall":
                times[name]=x[7]
    return dict(wall_ns=times,packed_over_one=times["native_one"]/times["numpy_one"],
                prepared_over_batch=times["native_ready"]/times["numpy_batch"])


def interval(record):
    # Integer interval numerators in 100*4*S units. Each summed
    # coordinate is in [column sum,column sum + at most four units].
    t=F(record["t"])
    samples=record["shards"]
    need(len(samples)==4 and -1<=t<=3)
    low=[0]*5
    high=[0]*5
    for row in samples:
        need(len(row)==5 and row[2]<=row[3])
        for j,(x,(l,h)) in enumerate(zip(row,((-3,1),(1,7),(0,1),(0,1),(0,4)))):
            need(type(x) is int and l*S<=x<=h*S)
            low[j]+=x
            high[j]+=x+(x<h*S)
        need(row[4]<=(3-t)*(row[2]+1))
    need(5*high[2]<=S<=5*low[3])
    def net(m,c,e):
        return F(100*m-c-500*e,400*S)-t/4
    return net(low[0],high[1],high[4]),net(high[0],low[1],low[4]),t


def pricing(packet,report):
    need(packet["scale"]==S and packet["shard_sizes"]==[32]*4 and not packet["production"])
    laws=packet["rows"]
    need(set(laws)=={"own","neutral","aligned","reversed"})
    methods=report["methods"]
    need(len(methods)==14 and not report["accepted_for_payment"])
    bounds=[]
    improving=[]
    for name,summary in methods.items():
        prices=[(interval(row[name]),interval(row["e6"])) for row in laws.values()]
        shared=max(x[2] for x,_ in prices)
        bound=max(x[1] for x,_ in prices)+F(1,100)
        conservative=min(a-(shared-t)/4-d for (a,_,t),(_,d,_) in prices)
        need(F(summary["mixture_advantage_upper"])==bound)
        need(F(summary["worst_gain_lower"])==conservative)
        need(summary["beats_base_on_all_mixtures"]==(conservative>0))
        if conservative>0:
            improving.append(name)
        bounds.append((bound,name))
    gain,best=max(bounds)
    return dict(positive_relative_to_e6=sorted(improving),upper_vs_stop=str(gain),method=best,
                thresholds=len(laws)*len(methods))


def receiver(repo,ref,reported,paid):
    for name,digest in reported["files"].items():
        need(name.endswith(".rs") and name[:-3].isidentifier() and "/" not in name and ".." not in name)
        data=git(repo,"show",ref+":codex-rs/hepta-agentd/src/"+name)
        need(sha256(data).hexdigest()==digest)
    need(reported["previous_commit_count"]==1 and not paid["upgrade"])
    rows=[paid["primary"],*paid["strong"]]
    for row in rows:
        reads,loss,n=map(sum,zip(*row["by_city"].values()))
        need(n==13315 and row["reads"]==reads and row["squared"]==loss)
        need(abs(float(F(loss,n*2**48))-row["delta_brier"])<1e-14)
    return dict(rust=len(reported["files"]),host_passes=[r["passed"] for r in reported["tests"]],
                example_count=n,selected=paid["selected"],improved=sum(row["passed"] for row in rows))


def stability(fit,st,public):
    chosen=fit["masks"]["two"]
    n=st["draws"]
    need(n==2000 and chosen==public["selected"] and st["same"]==dict(
        (tuple(k),v) for k,v in st["common"])[tuple(chosen)])
    need(len(st["buckets"])==4)
    stable=[]
    for i,(mask,bucket) in enumerate(zip(chosen,st["buckets"])):
        counts={int(k):v for k,v in bucket["repeats"].items()}
        need(mask==bucket["chosen"] and sum(counts.values())==n)
        need(all(m&(1<<i) and m.bit_count()<=3 for m,k in counts.items() if k))
        for other,r in bucket["edges"].items():
            need(int(other)!=i and sum(v for m,v in counts.items() if m&(1<<int(other)))==r)
            if r==n:
                stable.append([int(other),i])
    return dict(fully_preserved=st["same"],draws=n,donor_recipient=stable,
                changed_single=[b["changed_single"] for b in st["buckets"]],
                minimum_drops=[b["breakdown"]["minimum"] for b in st["buckets"]])


def failover(fit,public,folder):
    for name,digest in (("circuit_failover","5a650e778deb0966d0556bf10e7cd13ddb1051aee103d3c951beecc6ba54f095"),
                        ("circuit_lottery","e50a96060333a4218c6c9407783724302bdde8358afd0a4d5e933d6765071893")):
        need(sha256((Path(folder)/(name+".py")).read_bytes()).hexdigest()==digest)
    sys.path.insert(0,str(Path(folder).resolve()))
    from circuit_failover import table,fixed
    from circuit_lottery import solve
    rows=[[int(x) for x in r] for r in fit["aggregate_loss"]]
    games=table(rows)
    home=sum(r[(1<<j)-1] for j,r in enumerate(rows))
    q=1<<48
    records=[]
    for b in range(9):
        gained=fixed(games,b)
        direct=min((sum(r[m-1] for r,m in zip(rows,ms)),list(ms)) for ms in games
                   if sum(m.bit_count() for m in ms)==b+4)
        frontier=public["held_frontier"][b]
        need(F(frontier["loss"])==F(direct[0],q) and frontier["masks"]==direct[1])
        mixed=solve(games,b)
        nominal=gained["nominal"]["gain"]
        robust=gained["robust"]["gain"]
        records.append(dict(budget=b,uninterrupted=str(F(nominal[0],q)),
            ordinary_worst=str(F(min(nominal),q)),protected=str(F(min(robust),q)),
            randomized=str(F(mixed["value"])/q),reservation=gained,certificate=mixed))
    return dict(records=records,base=str(F(home,q)),tasks=sum(fit["held"]),unit=q,
                evaluation=False,consumption=False,reward=False)


def main(hepta,chain,solver):
    refs=json.loads((HERE/"changes1653_refs.json").read_bytes())
    h,hd=changes(hepta,refs["hepta"],"83632a32")
    c,cd=changes(chain,refs["chain"],"9aec07c0")
    def pick(key,suffix):
        docs=hd if key in h else cd
        v,=[r for (k,n),r in docs.items() if k==key and n.endswith("/"+suffix)]
        return v
    host=pick("fe25283a","host_results.json")
    peer=pick("ee123f77","four_host.json")
    return dict(hepta=h,chain=c,talk=talk(pick("fe25283a","talk_results.json")),
        speed=latency(pick("6cd44d3a","word_cost_v1.json")),
        runtime=receiver(hepta,refs["hepta"]["905b3432"][1],pick("905b3432","host_selection.json"),
                         pick("905b3432","receipt_result.json")),
        stability=stability(host["fit"],pick("fe25283a","host_stability.json"),peer),
        prices=pricing(pick("50eb7406","e6_laws.json"),pick("7b8f8fb8","e6_price.json")),
        outage=failover(host["fit"],peer,solver))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2))
