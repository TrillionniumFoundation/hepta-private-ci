"""Emit Hepta assembly for the five-action minimum with a bounded count sampler."""
from itertools import permutations
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent


def assembly():
    args = ",".join(f"{k}:u32" for k in ["text","image","audio","video","stop","rank"])
    out = ["hia-asm.v1 hepta.hia.program.v6 ndu_portfolio",
           f"fn allocate({args}) -> (u32) effects() entry(entry)",f"block entry({args})"]
    def op(name, value, dtype="u32"):
        out.append(f"  {name}:{dtype} = {value}")
        return name
    def const(i):
        return op("n"+str(i),'const() {"value":'+str(i)+'}')
    def cmp(name,a,b,kind="gt"):
        return op(name,f"compare.{kind}({a},{b})","bool")
    def sel(name,x,a,b):
        return op(name,f"select({x},{a},{b})")
    z = list(zip(["text","image","audio","video","stop"],map(const,range(5))))
    # Stable adjacent sorting, forgetting the two maxima.
    for p in range(3):
        for i in reversed(range(p,4)):
            key = f"p{p}i{i}"
            (a,u),(b,v) = z[i:i+2]
            swap = cmp(key,a,b)
            z[i] = sel("lo"+key,swap,b,a),sel("li"+key,swap,v,u)
            if p < 2:
                z[i+1] = sel("hi"+key,swap,a,b),sel("ri"+key,swap,u,v)
    (a,u),(b,v),(c,w) = z[:3]
    op("left",f"int.sub.wrap({b},{a})")
    op("right",f"int.sub.wrap({c},{b})")
    cmp("a_wins","right","left","le")
    const(13)
    const(14)
    const(15)
    cmp("common","rank","n4","le")
    cmp("first","rank","n13","lt")
    cmp("at13","rank","n13","eq")
    cmp("at14","rank","n14","eq")
    cmp("invalid","rank","n15")
    sel("s13","a_wins",u,v)
    sel("s15","a_wins",w,v)
    sel("top","at14",v,"s15")
    sel("middle","at13","s13","top")
    sel("extra","first",u,"middle")
    sel("action","common","rank","extra")
    sel("valid_or_sentinel","invalid","n13","action")
    out.extend(["  ret(valid_or_sentinel)","end"])
    return "\n".join(out)+"\n"


def expected(z, rank):
    if rank > 15:
        return 13
    if rank < 5:
        return rank
    i,j,k = sorted(range(5),key=z.__getitem__)[:3]
    return (([i]*9+[j,k]) if z[i]+z[k] <= 2*z[j] else ([i]*8+[j]*3))[rank-5]


def workload():
    x = 2**32-1
    inputs = list(permutations([0,1,3,4,x])) + list(permutations([0,2,3,4,x]))
    cases = [(list(z), 5+(i%11)) for i,z in enumerate(inputs)]
    for z in ([0]*5,[x]*5,[1,0,2,3,4],[x,0,x-1,x,x],[x-2,x-1,x,0,x-3],
              [4,0,1,1,1],[7,9,8,12,8],[2,3,2,2,1],[12,2,1,3,0],[2,9,10,7,0]):
        cases.extend((z,r) for r in [*range(17),x])
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,
                cases=[dict(function="allocate",arguments=z+[r],
                            expected=dict(status="returned",values=[expected(z,r)])) for z,r in cases])


def publish():
    (ROOT/"allocate.hia").write_text(assembly())
    policy = dict(schema="hepta.hia.agent.cost-policy.v1",expected_invocations="1260",
                  external_costs_complete=False,external_costs=dict(model_tokens=None,
                  model_wall_ns=None,discovery_wall_ns=None))
    objective = dict(schema="hepta.hia.agent.objective.v1",metric="latency_ns",
                     required_claims=["core_admission","encoding_check","lowering_refinement"],
                     allow_unchanged=True,min_improvement_ratio=0,require_net_benefit=False)
    for k,v in [("workload",workload()),("cost",policy),("objective",objective)]:
        (ROOT/(k+".json")).write_text(json.dumps(v,separators=(",",":"))+"\n")


if __name__ == "__main__":
    publish()
