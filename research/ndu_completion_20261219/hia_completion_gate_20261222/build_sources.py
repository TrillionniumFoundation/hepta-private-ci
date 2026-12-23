"""Build one explicit HIA completion gate and a fixed 512-case reference workload."""
import json
from pathlib import Path

def reference(action, missing, ready, steps, budget, reserve):
    if not (0 <= action <= 15 and 0 <= missing <= 15 and 0 <= ready <= 7):
        return 0
    if not ready & 1 or budget < reserve:
        return 0
    a = {i for i in range(4) if action & (1 << i)}
    m = {i for i in range(4) if missing & (1 << i)}
    if not a:
        return int(not m)
    if not a <= m or steps < 1 or not ready & 2:
        return 0
    return int(not (m-a) or (steps >= 2 and bool(ready & 4)))

def build():
    params = [dict(name=n, type=t) for n, t in
              [("action", "u32"), ("missing", "u32"), ("ready", "u32"),
               ("steps", "u32"), ("budget", "u64"), ("reserve", "u64")]]
    ops = []
    def emit(name, op, args, typ="bool", attrs=None):
        ops.append(dict(op=op, args=args, out=[dict(name=name, type=typ)],
                        attrs={} if attrs is None else attrs))
        return name
    for name, value in (("zero",0),("one",1),("two",2),("four",4),("seven",7),("fifteen",15)):
        emit(name, "const", [], "u32", dict(value=value))
    emit("valid_action","compare.le",["action","fifteen"])
    emit("valid_missing","compare.le",["missing","fifteen"])
    emit("valid_ready","compare.le",["ready","seven"])
    emit("valid_masks","bool.and",["valid_action","valid_missing"])
    emit("valid_input","bool.and",["valid_masks","valid_ready"])
    emit("covered_bits","bit.and",["action","missing"],"u32")
    emit("is_subset","compare.eq",["covered_bits","action"])
    emit("tail_bits","bit.xor",["action","missing"],"u32")
    emit("empty_action","compare.eq",["action","zero"])
    emit("empty_missing","compare.eq",["missing","zero"])
    emit("empty_tail","compare.eq",["tail_bits","zero"])
    emit("stop_complete","bool.and",["empty_action","empty_missing"])
    emit("has_step","compare.ge",["steps","one"])
    emit("has_two_steps","compare.ge",["steps","two"])
    for name, flag in (("commit","one"),("action_backend","two"),("tail_backend","four")):
        emit(name+"_bits","bit.and",["ready",flag],"u32")
        emit(name+"_ready","compare.ne",[name+"_bits","zero"])
    emit("tail_available","bool.or",["empty_tail","tail_backend_ready"])
    emit("tail_fits_steps","bool.or",["empty_tail","has_two_steps"])
    emit("nonempty_action","bool.not",["empty_action"])
    left="nonempty_action"
    for index, right in enumerate(("is_subset","has_step","action_backend_ready","tail_available","tail_fits_steps")):
        left=emit("generation_ok_"+str(index),"bool.and",[left,right])
    emit("route_complete","bool.or",["stop_complete",left])
    emit("funded","compare.ge",["budget","reserve"])
    left="valid_input"
    for index,right in enumerate(("commit_ready","funded","route_complete")):
        left=emit("admitted_"+str(index),"bool.and",[left,right])
    emit("answer","select",[left,"one","zero"],"u32")
    function=dict(name="completion_admit",params=params,returns=["u32"],effects=[],
                  entry="entry",blocks=[dict(id="entry",params=params,ops=ops,
                                             term=dict(op="ret",values=["answer"]))])
    core=dict(schema="hepta.hia.program.v6",module="ndu_completion_mask_v1",
              exports=["completion_admit"],functions=[function])
    cases=[]
    def case(*args):
        cases.append(dict(function="completion_admit",arguments=list(args),
                          expected=dict(status="returned",values=[reference(*args)])))
    for m in range(16):
        for a in range(16): case(a,m,7,2,100,100)
    for m in range(16):
        for ready in range(8): case(m,m,ready,1,0,0)
    maximum=(1<<64)-1
    for m in range(16):
        for steps in (0,1,2,(1<<32)-1): case(m & -m,m,7,steps,maximum,maximum)
    for m in range(16):
        case(m,m,7,1,0,1)
        case(m & -m,m,7,2,maximum-1,maximum)
    for outside in (16,31,255,(1<<32)-1):
        for a,m,r in ((outside,15,7),(15,outside,7),(0,0,outside),(0,outside,7)):
            case(a,m,r,2,1,1)
    for a in (1,3):
        for ready in range(8): case(a,15,ready,2,1,1)
    assert len(ops) == 40 and len(cases) == 512
    workload=dict(schema="hepta.hia.agent.workload.v1",cases=cases,
                  repetitions=1,warmup_iterations=0)
    return core,workload

if __name__ == "__main__":
    root=Path(__file__).resolve().parent
    core,workload=build()
    values={"completion_gate.hia.json":core,"WORKLOAD.json":workload,
            "OBJECTIVE.json":dict(schema="hepta.hia.agent.objective.v1",metric="artifact_bytes",
                                  required_claims=["core_admission","encoding_check","lowering_refinement"],
                                  allow_unchanged=True,min_improvement_ratio=0,require_net_benefit=False),
            "COST_POLICY.json":dict(schema="hepta.hia.agent.cost-policy.v1",
                                    external_costs=dict(model_tokens=None,model_wall_ns=None,discovery_wall_ns=None),
                                    external_costs_complete=False,expected_invocations="0")}
    for name,value in values.items():
        with (root/name).open("x") as stream:
            stream.write(json.dumps(value,sort_keys=True,separators=(",",":"))+"\n")
    print(json.dumps(dict(operations=len(core["functions"][0]["blocks"][0]["ops"]),
                         cases=len(workload["cases"]),native_invocations=0)))
