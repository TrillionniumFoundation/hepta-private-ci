"""Independent post-seal Decimal/Fraction reference; deployment never imports it."""
from decimal import Decimal, localcontext
from fractions import Fraction
import math
import struct

D = Decimal
SCALE = 10_000_000_000
PROFILE = tuple(Fraction.from_float(x) for x in (1.0, .02, .005, .1, 4.0, .03125))
ROOT_TOL = D("1e-70")
ENCLOSURE_SLACK = D("1e-60")

def dec(value):
    if isinstance(value, Fraction): return D(value.numerator)/D(value.denominator)
    if type(value) is float: return D.from_float(value)
    return D(value)

def loss(word):
    if type(word) is not str or len(word) != 16: raise ValueError("original F64 loss word")
    v = struct.unpack(">d", bytes.fromhex(word))[0]
    if not math.isfinite(v) or not 0 <= v <= 1: raise ValueError("bounded loss")
    return Fraction.from_float(v)

def logcosh(x):
    a = abs(x)
    return a + (1+(-2*a).exp()).ln()-D(2).ln()

def inverse(argument, roots):
    dt,rho,lam,_,M,_ = map(dec, PROFILE)
    low, high = -M, D(0)
    def residual(x): return (1+dt*rho)*x+dt*lam*logcosh(x)-argument
    if residual(low)>0 or residual(high)<0: raise ValueError("independent fixed profile root domain")
    for _ in range(280):
        mid = (low+high)/2
        if residual(mid) < 0: low = mid
        else: high = mid
    u = (low+high)/2; err = abs(residual(u))
    roots.append(dict(argument=str(argument), value=str(u), residual=str(err), iterations=280))
    if err > ROOT_TOL: raise ValueError("independent Decimal root residual")
    return u

def backup(values, counts, fee_ticks, roots):
    dt,_,_,beta,_,_ = map(dec, PROFILE)
    total = sum(counts)
    mean = sum((D(c)*v for c,v in zip(counts,values)), D(0))/D(total)
    variance = sum((D(c)*(v-mean)**2 for c,v in zip(counts,values)), D(0))/D(total)
    argument = mean-dt*dec(Fraction(fee_ticks,SCALE))-beta*dt*((1+variance/dt).sqrt()-1)
    return inverse(argument, roots)

def independent_law(bank, request):
    rows = [r for r in bank["rows"] if r["features"]["cell"] == request["features"]["cell"]
            and r["capture_id"] != request["capture_id"]]
    if not rows: raise ValueError("independent unsupported condition")
    images = [loss(r["loss_bits"]["image_mse"]) for r in rows]
    return sum(images, Fraction(0))/len(images), [
        tuple(loss(x) for x in r["loss_bits"]["video_frame_mse"]) for r in rows], [r["capture_id"] for r in rows]

def terminal_values(image, count, image_point, videos, quantized):
    values = []
    for video in videos:
        y = -(image_point if image else Fraction(1))/2-(sum(video[:count],Fraction(0))+4-count)/8
        values.append(Fraction((y*SCALE).numerator//(y*SCALE).denominator,SCALE) if quantized else y)
    return values

def independent_rates(image, count, decision=True, copy=False):
    costs = {("image","initialize"):(254464,1,28,0), ("image","readout"):(58368,1,0,3136),
        ("video","initialize"):(729088,1,256,0), ("video","readout"):(229376,1,0,12288),
        ("video","advance"):(182272,1,64,0)}
    prices = (10,1000000,10000,10); rows = []
    for slot in range(8):
        actions = []
        if copy and slot == 1: actions.append((0,0,0,3136))
        elif image and not copy and slot < 2:
            actions.append(costs[("image","initialize" if slot == 0 else "readout")])
        if slot < 2*count:
            actions.append(costs[("video","initialize" if slot == 0 else ("readout" if slot%2 else "advance"))])
        rows.append(sum(sum(a*p for a,p in zip(c,prices)) for c in actions)+(1+len(actions))*100000)
    cleanup = 1+int(not (image or copy))+int(count<4)+int(decision)
    rows[-1] += (cleanup+1)*100000
    return rows

def fixed_value(terminals, rates, roots):
    value = backup([dec(y) for y in terminals], [1]*len(terminals), rates[-1], roots)
    for fee in reversed(rates[:-1]): value = backup([value],[1],fee,roots)
    return value

def parse_input(raw):
    rows = iter(line.split("\t") for line in raw.decode("ascii").splitlines())
    if next(rows) != ["HEPTA_STOCHASTIC_FINITE_NDU_V1"]: raise ValueError("sealed native input")
    bind = next(rows); profile = next(rows); header = next(rows)
    if bind[0]!="BIND" or profile[0]!="PROFILE" or header[0]!="GRAPH": raise ValueError("input records")
    if tuple(Fraction.from_float(struct.unpack(">d",bytes.fromhex(x))[0]) for x in profile[1:]) != PROFILE:
        raise ValueError("actual profile differs from independent frozen literal")
    layers,nodes,action_count,outcomes,initial,scale = map(int,header[1:])
    if initial!=0 or scale!=SCALE: raise ValueError("initial/scale")
    graph=[]; terminal={}; layer=[]
    for state in range(nodes):
        tag,index,lev,na=next(rows)
        if tag!="NODE" or int(index)!=state: raise ValueError("node order")
        layer.append(int(lev)); edges=[]
        if int(na)==0:
            tag,index,ticks=next(rows)
            if tag!="TERMINAL" or int(index)!=state: raise ValueError("terminal record")
            terminal[state]=Fraction(int(ticks),SCALE)
        for action in range(int(na)):
            tag,index,order,fee,no=next(rows); law=[]
            if (tag,int(index),int(order))!=("ACTION",state,action): raise ValueError("action order")
            for atom in range(int(no)):
                tag,index,order,order_atom,count,target=next(rows)
                if (tag,int(index),int(order),int(order_atom))!=("OUTCOME",state,action,atom):
                    raise ValueError("outcome order")
                law.append((int(count),int(target)))
            edges.append((int(fee),law))
        graph.append(edges)
    if (next(rows,None) is not None or max(layer)+1!=layers
            or sum(map(len,graph))!=action_count
            or sum(len(law) for edges in graph for _,law in edges)!=outcomes):
        raise ValueError("complete independent graph counts")
    return graph,terminal,layer

def graph_reference(input_raw, output_raw, roots):
    graph,terminal,layers=parse_input(input_raw)
    chosen={}; observed_states={}; observed_actions={}
    for raw in output_raw.decode("ascii").splitlines():
        row=raw.split("\t")
        if row[0]=="STATE":
            s=int(row[1]);chosen[s]=None if row[3]=="-" else int(row[3])
            observed_states[s]=tuple(D.from_float(float(x)) for x in row[4:])
        elif row[0]=="ACTION":
            observed_actions[(int(row[1]),int(row[2]))]=tuple(D.from_float(float(x)) for x in row[3:])
    optimal={}; policy={}; checks=[]; all_actions={}
    for s in range(len(graph)-1,-1,-1):
        if not graph[s]: optimal[s]=policy[s]=dec(terminal[s])
        else:
            values=[]
            for a,(fee,law) in enumerate(graph[s]):
                if any(layers[t] != layers[s]+1 for _,t in law): raise ValueError("next-layer graph")
                value=backup([optimal[t] for _,t in law],[n for n,_ in law],fee,roots)
                values.append(value);all_actions[(s,a)]=value
                lo,hi=observed_actions[(s,a)]
                checks.append(dict(kind="action",state=s,action=a,reference=str(value),
                                   lower=str(lo),upper=str(hi),passed=lo-ENCLOSURE_SLACK<=value<=hi+ENCLOSURE_SLACK))
            optimal[s]=max(values);fee,law=graph[s][chosen[s]]
            policy[s]=backup([policy[t] for _,t in law],[n for n,_ in law],fee,roots)
        lo,hi,pl,ph=observed_states[s]
        checks.append(dict(kind="state",state=s,reference=str(optimal[s]),policy=str(policy[s]),
            lower=str(lo),upper=str(hi),policy_lower=str(pl),policy_upper=str(ph),
            passed=lo-ENCLOSURE_SLACK<=optimal[s]<=hi+ENCLOSURE_SLACK
                and pl-ENCLOSURE_SLACK<=policy[s]<=ph+ENCLOSURE_SLACK))
    return dict(checks=checks, all_passed=all(x["passed"] for x in checks),
                root=str(optimal[0]), policy_root=str(policy[0]),
                root_action_values=[str(all_actions[(0,a)]) for a in range(len(graph[0]))])
