"""Exact finite horizon control with an external acceptance constraint and paid reads."""
import base64
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
N, Q, OPEN = 256, 1 << 20, 128
HORIZONS = (16,64,256,1024,4096)
PRIORS = (6,9,10)
HITS = (28,40,45,50,60,72)
MAXIMUM = 28*4096*Q


def ensure(ok,reason):
    if not ok:
        raise ValueError(reason)


def gates():
    # Divide integer scores (+28,-36) by 36. Factors share denominator 144.
    gate = np.zeros((N+1,N+1),dtype=np.uint8)
    for t in range(N+1):
        lower,upper = 0,t+1
        while lower<upper:
            s = (lower+upper)//2
            evidence = sum((144+7*k)**s*(144-9*k)**(t-s) for k in (1,2,4,8,12))
            if evidence>=200*144**t:
                upper = s
            else:
                lower = s+1
        gate[t,lower:t+1] = 1
    return gate


def native(folder):
    path = (folder/"fund_step.so").resolve(strict=True)
    pin = json.loads((HERE/"fund_build.json").read_bytes())["modules"]["fund_step"]["shared_sha256"]
    ensure(sha256(path.read_bytes()).hexdigest()==pin,"binary")
    fn = ct.CDLL(str(path)).fund_step
    fn.argtypes = [ct.c_uint64]*6
    fn.restype = ct.c_uint64
    for args in [(0,0,1,0,1,0),(0,0,2,1,1,0),(0,0,1,273,1,0),
                 (0,0,1,1,4097,0),(0,0,1,1,1,3),(MAXIMUM+1,0,1,1,1,0),
                 (0,MAXIMUM+1,1,1,1,0)]:
        ensure(fn(*args)==4*MAXIMUM+3,"bounds")
    return fn


def solve(kernel,a,h,gate):
    policy = np.zeros_like(gate)
    full = np.zeros_like(gate)
    denom = 1
    exact = [0]*(N+2)
    rounded = exact.copy()
    max_error = 0.
    switches = 0
    for t in range(N,-1,-1):
        d = 16+t
        next_denom = d*denom
        e,q = [],[]
        for s in range(t+1):
            hit = a+s
            miss = d-hit
            mode = 1 if gate[t,s] else 2 if t==N else 0
            if mode==1:
                raw = h*(64*hit-36*d)*denom
                integer = h*(64*hit-36*d)*Q//d
            elif mode==2:
                raw = integer = 0
            else:
                raw = hit*exact[s+1]+miss*exact[s]-4*next_denom
                integer = (hit*rounded[s+1]+miss*rounded[s])//d-4*Q
            expected = max(0,integer)
            action = (1 if mode==1 else 2) if expected else 0
            word = kernel(rounded[s+1],rounded[s],hit,d,h,mode)
            ensure(word==4*expected+action,"wrong native action or value")
            policy[t,s] = word&3
            full[t,s] = 1 if gate[t,s] else 2 if t<N else 0
            exact_value = max(0,raw)
            difference = Q*exact_value - (word>>2)*next_denom
            ensure(0<=difference<=(N-t+1)*next_denom,"roundoff envelope")
            switches += int((exact_value>0)!=(action>0))
            max_error = max(max_error,difference/(Q*next_denom))
            e.append(exact_value)
            q.append(word>>2)
        exact,rounded,denom = e,q,next_denom
    value = max(0,exact[0]-OPEN*denom)
    fund = rounded[0]>OPEN*Q
    return policy,full,fund,dict(optimum=value/denom,integer_lower=max(0,rounded[0]/Q-OPEN),
                    root_before_opening=exact[0]/denom,max_value_error=max_error,
                    state_action_mismatches=switches,open=fund)


def propagate(policy,a,h,opened=True,p=None):
    # Forward occupancy uses no backward values. fixed p is unknown to the controller.
    if not opened:
        return dict(paid_reads=0.,adopt=0.,net=0.,gross=0.)
    reach = np.array([1.])
    accepted = draws = gross = stopped = 0.
    for t in range(N+1):
        actions = policy[t,:t+1]
        prob = ((np.arange(t+1)+a)/(16+t) if p is None else np.full(t+1,p))
        yes = reach*(actions==1)
        accepted += float(yes.sum())
        stopped += float(reach[actions==0].sum())
        gross += float(yes@(h*(64*prob-36)))
        go = reach*(actions==2)
        draws += float(go.sum())
        reach = np.r_[go*(1-prob),0] + np.r_[0,go*prob]
    ensure(abs(accepted+stopped-1)<1e-11 and not reach.any(),"probability conservation")
    return dict(paid_reads=draws,adopt=accepted,net=gross-OPEN-4*draws,gross=gross)


def run(folder):
    kernel = native(folder)
    gate = gates()
    result,device = {},[]
    for a in PRIORS:
        for h in HORIZONS:
            policy,full,fund,meta = solve(kernel,a,h,gate)
            always = propagate(full,a,h)
            naive = always["net"]>0
            if a==9:
                device.extend([policy if fund else np.zeros_like(policy),full,
                               full if naive else np.zeros_like(policy)])
            actual = propagate(policy,a,h,fund)
            ensure(meta["integer_lower"]<=actual["net"]+1e-8<=meta["optimum"]+2e-8,
                   "unattained or impossible")
            ensure(meta["optimum"]-actual["net"]<=(N+1)/Q+1e-8,"loss")
            ensure(meta["optimum"]>=max(0,always["net"])-1e-8,"baseline")
            fixed = {}
            for num in HITS:
                p = num/80
                group = dict(abandon=propagate(policy,a,h,fund,p),
                             forced=propagate(full,a,h,True,p),
                             fixed=propagate(full,a,h,naive,p))
                if p<=9/16:
                    ensure(max(v["adopt"] for v in group.values())<=.025+1e-12,"type I")
                fixed[str(num)] = group
            result[f"{a}_{h}"] = dict(meta=meta,abandon=actual,forced=always,
                                       fixed=propagate(full,a,h,naive),by_hit_count=fixed)
    raw = np.stack(device).tobytes()
    return (dict(grid=result,native_states=len(result)*(N+1)*(N+2)//2,
                 horizon=list(HORIZONS),device_table_sha256=sha256(raw).hexdigest(),
                 gate_digest=sha256(gate.tobytes()).hexdigest(),bound_nscores=(N+1)/Q),
            base64.b64encode(zlib.compress(raw,9)).decode())


if __name__=="__main__":
    out,encoded = run(Path(sys.argv[1]))
    if len(sys.argv)==3:
        template = (HERE/"fund_device.py").read_text()
        script = template.replace("@TABLE@",encoded).replace("@SHA@",out["device_table_sha256"])
        Path(sys.argv[2]).write_text(script)
    print(json.dumps(out,sort_keys=True,indent=2,allow_nan=False))
