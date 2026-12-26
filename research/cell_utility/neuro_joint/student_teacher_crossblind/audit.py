"""Post-score rebuild from four position masks. No generator, interpreter or learner imports."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from math import prod
from pathlib import Path
from random import Random
import sys
from time import perf_counter_ns,process_time_ns

HERE=Path(__file__).parent
ROLES=("gpt","claude","o4","mix0","mix1","mix2","local0","local1","local2",
       "frozen0","frozen1","frozen2","untrained","untrained_local","first","certain","hand")
TERMS=("cancel","change","exchange","return")
MODES=("aligned","inverted","unregistered")
N=4096


def check(ok):
    if not ok:
        raise ArithmeticError("inconsistent sealed trial")


def draw(seed,i,t,peer,reverse,token):
    j=12*i+3*t+peer
    rng=Random(seed+b"/roster/v1/"+j.to_bytes(4,"big"))
    order=[0,1,2,3]
    rng.shuffle(order)
    rng.sample(range(5),3)
    status=[rng.getrandbits(1) for _ in range(4)]
    status[rng.randrange(2)]=int(token<2)
    both=sum(1<<slot for slot,item in enumerate(order) if item<2)
    active=sum(1<<slot for slot,item in enumerate(order) if status[item]^reverse)
    required=(token<2)^reverse
    goal=both&(active if required else ~active)
    return both&7,active&7,goal


def direction(old):
    # Maintain unnormalized probabilities, one pair for each independent observation.
    positive=negative=1
    for group,active in old:
        if group.bit_count()==1:
            if group&active:
                positive*=3
            else:
                negative*=3
        elif group&active==group:
            negative=0
        elif group&active==0:
            positive=0
    check(positive+negative>0)
    return positive,negative


def choice(pair,group,active,prior):
    to_yes,to_no=pair
    if prior>0:
        to_yes*=3
    if prior<0:
        to_no*=3
    if not group&active or not group&~active:
        return group
    if to_yes==to_no:
        return min(1<<i for i in range(3) if group>>i&1)
    return group&(active if to_yes>to_no else ~active)


def prediction(cue,profiles,own,members,group,active):
    personal=direction(own)
    combined=direction(members)
    zero=(1,1)
    decisive=combined if 0 in combined else zero
    weights=[r[cue] if cue<4 else 0 for r in profiles]
    priors=weights+weights[3:]+weights[3:]+[0,0,0,0,(cue<2)-(2<=cue<4)]
    contexts=[combined]*6+[personal]*3+[zero]*3+[combined,personal,zero,decisive,zero]
    return bytes(choice(pair,group,active,w) for pair,w in zip(contexts,priors,strict=True))


def groups(seed,profiles,actions):
    answers=sha256()
    inputs=sha256()
    counts=Counter()
    comparisons={k:Counter() for k in ("untrained","gpt","claude","o4","local","reversed")}
    checks=[]
    for condition,name in enumerate(MODES):
        hits=[Counter() for _ in ROLES]
        full=pair=0
        check(actions["width"]==64)
        for i in range(N):
            token=Random(seed+b"/service/v1/"+i.to_bytes(2,"big")).randrange(4)
            cue=4 if condition==2 else token
            if condition==0:
                counts[TERMS[token]]+=1
            totals=Counter()
            old=[[] for _ in range(3)]
            for t in range(4):
                shared=sum(old,[])
                for peer in range(3):
                    g,h,y=draw(seed,i,t,peer,condition==1,token)
                    estimated=prediction(cue,profiles,old[peer],shared,g,h)
                    full+=int(y<8)
                    pair+=int(y.bit_count()>1)
                    old[peer].append((g,h))
                    for j,z in enumerate(estimated):
                        success=int(z==y)
                        totals[ROLES[j]]+=success
                        hits[j]["all"]+=success
                        hits[j]["t"+str(t)]+=success
                        hits[j][TERMS[token]]+=success
                    key=(i//64,condition,t,i%64,peer)
                    checks.append((key,bytes([cue,g+(h<<3)]),estimated))
            teacher=sum(totals["mix"+str(k)] for k in range(3))
            if condition==0:
                for ref in ("gpt","claude","o4","untrained"):
                    comparisons[ref][teacher-3*totals[ref]]+=1
                comparisons["local"][teacher-sum(totals["local"+str(k)] for k in range(3))]+=1
            elif condition==1:
                comparisons["reversed"][teacher-3*totals["untrained"]]+=1
        yield name,(hits,full,pair)
    for _,view,pred in sorted(checks):
        answers.update(pred)
        inputs.update(view)
    check(answers.hexdigest()==actions["digest"] and inputs.hexdigest()==actions["stream"]["observations"])
    yield "summary",(counts,comparisons)


def verify(hist,record):
    check({str(k):v for k,v in hist.items()}==record["histogram"] and sum(hist.values())==N)
    check(F(record["average"])==F(sum(k*v for k,v in hist.items()),36*N))
    def sufficient(m):
        left=prod(pow((108+k)*1000000-36*m,v) for k,v in hist.items())
        return left>=120*108000000**N
    m=record["lower_grid"]
    check(-1000000<m<1000000 and sufficient(m) and not sufficient(m+1))
    check((m>0)==record["strictly_positive"])


def run():
    stamp=process_time_ns(),perf_counter_ns()
    read=lambda tag:(HERE/tag).read_bytes()
    packet=json.loads(read("results.json"))
    actions=json.loads(read("actions.json"))
    check(packet["reference"]==sha256(read("actions.json")).hexdigest())
    check(packet["action_digest"]==actions["digest"])
    for k,v in actions["files"].items():
        check(sha256(read(k)).hexdigest()==v)
    seed=read("seed.txt")
    check(sha256(seed).hexdigest()==actions["seed"])
    source=json.loads(read("trained.json"))["models"]
    profiles=[]
    for tag in ROLES[:6]:
        vote=[]
        for item in source[tag]["counts"]:
            value=item["positive"]-item["negative"]
            vote.append((value>0)-(value<0))
        check(vote==source[tag]["signs"])
        profiles.append(vote)
    for name,panel in groups(bytes.fromhex(seed.decode("ascii")),profiles,actions):
        if name=="summary":
            counts,series=panel
            check(counts==packet["groups"])
            for tag,hist in series.items():
                verify(hist,packet["comparisons"][tag])
            continue
        hits,total,pair=panel
        row=packet["panel"][name]
        check(F(row["ceiling"])==F(total,N*12) and row["two_targets"]==pair)
        for tag,h in zip(ROLES,hits,strict=True):
            check(row["methods"][tag]["hits"]==h["all"])
            check(F(row["methods"][tag]["net"])==F(h["all"],N*12)-F(2,25))
            check(all(row["turn_hits"][t][tag]==h["t"+str(t)] for t in range(4)))
            check(all(row["term_hits"][w][tag]==h[w] for w in TERMS))
    report=dict(action_digest=actions["digest"],observation=actions["stream"]["observations"],
              score=sha256(read("results.json")).hexdigest(),total=N*3*4*3*len(ROLES),
              groups=N,comparisons=6,verified_thresholds=True)
    return report,dict(total=[process_time_ns()-stamp[0],perf_counter_ns()-stamp[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,times=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(result,sort_keys=True,indent=2))
