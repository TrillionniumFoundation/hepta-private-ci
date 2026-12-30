"""Independent linear-chain reconstruction. No root solve is duplicated per native node."""
from decimal import Decimal
from fractions import Fraction
from shared_capture_conditional_selector_v1.conditional_graph import FrozenGroup
from shared_capture_conditional_selector_v1.conditional_values import parse_group
from shared_capture_conditional_selector_qualification_v1 import qualification_reference as ref

def group_from_input(raw,keys):
    graph,terminal,layers=ref.parse_input(raw);head=raw.decode("ascii").splitlines()
    return FrozenGroup(raw,tuple(head[1].split("\t")[1:]),tuple(head[2].split("\t")[1:]),
        tuple(layers),tuple(tuple((fee,tuple(outcomes)) for fee,outcomes in edges) for edges in graph),
        tuple(int(terminal.get(s,Fraction(0))*ref.SCALE) for s in range(len(graph))),tuple(keys))

def trace(graph,terminal,layers,index):
    state=0;action=index;path=[];fees=[]
    while state not in terminal:
        fee,law=graph[state][action];fees.append(fee);path.append(state)
        if len(fees)>8 or any(layers[t]!=layers[state]+1 or c!=1 for c,t in law):
            raise ValueError("fixed eight generation layers and equal paired terminal counts")
        if all(t in terminal for _,t in law):return path,fees,[terminal[t] for _,t in law]
        if len(law)!=1:raise ValueError("no new internal observation")
        state=law[0][1];action=0
    raise ValueError("terminal law reached only through the final action")

def group_check(raw,out,keys,quantized,stages,rates,terminals):
    group=group_from_input(raw,keys);parsed=parse_group(out,group)
    graph,leaves,layers=ref.parse_input(raw);state_values={s:ref.dec(v) for s,v in leaves.items()}
    action_values={};checks=[]
    for index,key in enumerate(keys):
        path,actual_rates,actual_terms=trace(graph,leaves,layers,index)
        if len(path)!=8 or actual_rates!=rates[key] or actual_terms!=terminals[key]:
            raise ValueError("actual native graph equals independent eight-stage law/fees")
        for slot,s in enumerate(path):
            action_values[(s,index if s==0 else 0)]=stages[key][slot]
            if s:state_values[s]=stages[key][slot]
    selected={}
    for line in out.decode("ascii").splitlines():
        row=line.split("\t")
        if row[0]=="STATE":selected[int(row[1])]=None if row[3]=="-" else int(row[3])
    state_values[0]=max(quantized[k] for k in keys)
    policy_root=quantized[keys[selected[0]]]
    for line in out.decode("ascii").splitlines():
        row=line.split("\t")
        if row[0]=="ACTION":
            s,a=int(row[1]),int(row[2]);lo,hi=map(lambda x:Decimal.from_float(float(x)),row[3:])
            truth=action_values[(s,a)]
            checks.append(dict(kind="action",state=s,action=a,value=str(truth),lower=str(lo),upper=str(hi),
                passed=lo-ref.ENCLOSURE_SLACK<=truth<=hi+ref.ENCLOSURE_SLACK))
        elif row[0]=="STATE":
            s=int(row[1]);lo,hi,pl,ph=map(lambda x:Decimal.from_float(float(x)),row[4:])
            truth=state_values[s];policy=policy_root if s==0 else truth
            checks.append(dict(kind="state",state=s,value=str(truth),policy=str(policy),
                lower=str(lo),upper=str(hi),policy_lower=str(pl),policy_upper=str(ph),
                passed=lo-ref.ENCLOSURE_SLACK<=truth<=hi+ref.ENCLOSURE_SLACK
                    and pl-ref.ENCLOSURE_SLACK<=policy<=ph+ref.ENCLOSURE_SLACK))
    return dict(checks=checks,passed=all(c["passed"] for c in checks),work=parsed.native_work,
        input_sha256=parsed.input_sha256,output_sha256=parsed.output_sha256)
