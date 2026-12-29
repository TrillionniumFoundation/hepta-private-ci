"""Independent post-run verifier. No import of the frozen proposer."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

GOAL = 1e-10
H = (1,6,24)
EXPERTS = "last mean144 day week fourweek level own shared ar var leader fast".split()
ARMS = "I0 I1 frozen reset cold fixed fixed1 search0 search1".split()
M = ("M0","M1")
GRID = [(0.,0.),(1.,0.),(0.,1.),(1.,1.),(.5,.5)]


def require(x,msg):
    if not x:
        raise ValueError(msg)


def sha(b):
    return sha256(b).hexdigest()


def exact_bytes(d):
    return (json.dumps(d,separators=(",",":"),sort_keys=True,allow_nan=False)+"\n").encode()


def mean(a):
    return math.fsum(a)/len(a)


def clipped(x):
    return max(.0625,min(.9375,x))


def label(x,u,s):
    v = (x-u)/s
    return .5+.5*v/(1.+abs(v))


def load(p):
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= 13000000,"artifact")
    return p.read_bytes()


def public_check(r):
    require(r["full_model_runs"] == 0 and not r["independent_external_issuer"] and
            not r["online"] and set(r["tasks"]) == {"server","mentions"}, "scope")
    passed = []
    budget = defaultdict(int)
    for section, task in r["tasks"].items():
        s, events = task["scores"], task["counts"]
        require(set(s)==set(EXPERTS)|{m+"."+a for m in M for a in [*ARMS,"static"]},"arms")
        for name,v in s.items():
            for k in ("full","after","first"):
                require(abs(mean(v[k][:3])-v[k][3]) < 1e-14,"mean")
            for i in range(4):
                calc = (32*v["first"][i]+124*v["after"][i])/156
                require(abs(calc-v["full"][i]) < 1e-14,"periods")
        for name,counts in events.items():
            active = int(not name.endswith(".frozen"))
            require(len(counts)==3,"counts")
            for row in counts:
                for k,v in row.items():
                    require(type(v) is int and v>=0,"effort")
                    budget[k] += v
                require(row["writes"] == active*152 and row["probe_rows"] == active*608 and
                        row["probe_scores"] == 588*active and row["probe_reads"] == 604*active
                        and row["discarded_at_anchor"] == 16*active and
                        row["unused_terminal"] == 4*active and row["anchor_scores"] == 4 and
                        row["raw_revisits"] == 19,"effort mismatch")
        def better(a,b):
            return all(x+GOAL<y for x,y in zip(s[a]["full"],s[b]["full"],strict=True))
        gate = task["gates"]
        ok = better("M1.I1","M0.I0")
        require(gate["joint"] is ok,"parent")
        for m in M:
            block = gate[m]
            name = m+".I1"
            retained = task["old_tasks"][name]
            for key, ref in (("retention","held"), ("original_retention","original_physical")):
                good = all(x<=y*1.02+1e-15 for x,y in zip(retained["current"],retained[ref],strict=True))
                require(block[key] == good,"memory")
                ok &= good
            tests = {a:better(name,m+"."+a) for a in [*ARMS,"static"] if a!="I1"}
            short = {a:s[name]["first"][3]+GOAL<s[m+"."+a]["first"][3]
                     for a in ("I0","search1","frozen")}
            require(block["simple"] == {k:better(name,k) for k in EXPERTS} and
                    block["comparisons"] == tests and block["early"] == short
                    and block["primary"] is all(tests.values()),"wins")
            ok &= all(tests.values()) and all(short.values())
        require(gate["qualifies"] is ok,"task")
        passed.append(ok)
    require(r["complete_exchange"] is all(passed),"overall")
    return dict(budget=dict(budget),joint_pass=all(passed))


def selected(stats):
    a,b,c,d,e = stats[:5]
    det = a*c-b*b
    require(det>0,"regularization")
    candidates = [(0.,e/c),(1.,(e-b)/c),(d/a,0.),((d-b)/a,1.),
                  ((c*d-b*e)/det,(a*e-b*d)/det)]
    for x,y in candidates:
        x,y = min(1.,max(0.,x)),min(1.,max(0.,y))
        gx,gy = a*x+b*y-d,b*x+c*y-e
        if all(t>=-1e-11 for t in (-x*gx,(1-x)*gx,-y*gy,(1-y)*gy)):
            return (x,y)
    raise ValueError("no KKT witness")


def stats0():
    return [1/128,0.,1/128,1/512,1/512]+[0.]*5


def learn(stats,q,y):
    dx,dy = q[1]-q[0],q[2]-q[0]
    r = y-q[0]
    for i,v in enumerate((dx*dx,dx*dy,dy*dy,dx*r,dy*r)):
        stats[i] += v
    for i,v in enumerate([*q,q[0]+.5*(dx+dy)]):
        stats[5+i] += (clipped(v)-y)**2


def old_rows(old,energy,meta):
    stream = load(old/"stream"/"sealed.bin")
    issued = load(old/"ISSUED.json")
    require(sha(issued)==meta["old_issued"],"source receipt")
    report = json.loads(issued)
    require(sha(stream)==report["receipt"]["stream"],"sealed stream")
    energy_bytes = load(energy/"0.csv")
    require(sha(energy_bytes)==meta["old_sources"][0]["sha256"],"appliances")
    truth = energy_bytes.splitlines()
    physical_peak = 0.
    pos = next(csv.reader([truth[0].decode("utf-8-sig")])).index("Appliances")
    anchors = []
    for j in range(31,628,32):
        sample = []
        oldstate = load(old/"stream"/("anchor_"+str(j)+".bin"))
        require(sha(oldstate)==report["retention"]["anchors"][str(j)],"old physical anchor")
        require(len(oldstate)==4*(12*2049+15),"old anchor sizes")
        for i,h in enumerate(H):
            rec = struct.unpack_from("<117d",stream,2912*j+72+936*i)
            y = float(next(csv.reader([truth[4032+25*j+h].decode("ascii")]))[pos])
            features = [v-.5 for v in rec[81:93]]+list(rec[24:40])+list(rec[64:72])
            z = [v-mean(rec[81:93]) for v in rec[81:93]]+list(rec[24:32])
            offset = 9+i
            hidd = struct.unpack_from("<1024f",oldstate,4*1024*offset)
            row = struct.unpack_from("<1025f",oldstate,4*(12*1024+1025*offset))
            val, = struct.unpack_from("<f",oldstate,4*(12*2049+5*i+3))
            require(clipped(val)==rec[111],"readout")
            error = abs(math.sumprod(hidd,row[:1024])+row[1024]-val)
            require(error<1e-5,"readout numerical bound")
            physical_peak = max(error,physical_peak)
            sample.append((features,z,label(y,rec[0],rec[1]),rec[111]))
        anchors.append(sample)
    return anchors,physical_peak


def verify(records, task, rows, cp, prior):
    gaps = defaultdict(list)
    def align(a,b,key,tol=3e-12):
        e = abs(a-b)
        require(e<=tol,key)
        gaps[key].append(e)
    require(len(records)==156,"packet count")
    headers = rows.splitlines()
    require(headers[0]==b"timestamp,value","input")
    times,obs = [],[]
    for row in headers[1:15863]:
        s,v = row.decode("ascii").split(",")
        stamp = datetime.fromisoformat(s)
        require(not times or (stamp-times[-1]).total_seconds()==300,"clock")
        times.append(stamp)
        obs.append(float(v))
    signal = [(x+y)/2 for x,y in zip(obs[::2],obs[1::2],strict=True)]
    chain,prefix = sha256(),sha256()
    measured = defaultdict(list)
    state = {}
    shadows = {}
    for m in M:
        for a in ARMS:
            for i in range(3):
                k = 0 if a in ("search0","I0") else 1
                role = "search1" if a.startswith("search") else "I1"
                stats = list(cp["rules"][k][role][i]) if a not in ("cold","fixed","frozen") else stats0()
                hold = selected(stats) if a=="fixed1" else (.25,.25)
                state[m,a,i] = [stats,[0.]*20,hold]
    ema = {(m,i):[0.]*8 for m in M for i in range(3)}
    last_err = {}
    pos = 0
    for j, packet in enumerate(records):
        t = 4032+j*25
        for row in headers[pos+1:2*t+1]:
            prefix.update(row+b"\n")
        pos = 2*t
        event = json.loads(packet)
        require(event[:4] == [j,t,prefix.hexdigest(),chain.hexdigest()],"order")
        chain.update(sha256(packet).digest())
        u,s,p,logs,digest = event[4]
        h = signal[t-4032:t]
        avg = mean(h)
        align(u,avg,"mean")
        align(s,math.sqrt(math.fsum((x-avg)**2 for x in h)/4032+1e-8),"scale")
        raw = [signal[t+k-1] for k in H]
        targets = [label(q,u,s) for q in raw]
        require(set(p)==set(task["scores"]),"coverage")
        for key,values in p.items():
            require(len(values)==3 and all(clipped(x)==x for x in values),"prediction domain")
            errors = [(x-y)**2 for x,y in zip(values,targets)]
            restore = [(u+s*(2*x-1)/(1-abs(2*x-1))-v)**2 for x,v in zip(values,raw)]
            measured[key].append(errors+restore)
        for i,k in enumerate(H):
            x = [p[expert][i] for expert in EXPERTS]
            short = mean(h[-144:])
            week = mean([h[k-1-r*1008] for r in range(1,5)])
            simple = [h[-1],short,h[k-145],h[k-1009],week,week+short-u]
            for value,source in zip(x,simple):
                align(value,clipped(label(source,u,s)),"simple")
            for m,model in zip(M,cp["models"],strict=True):
                row = model[i]
                credit = math.sumprod(row[:12],x)
                history = ema[m,i]
                err = last_err.get((m,i),0.)
                for c,new in enumerate([x[0]-.5,x[3]-credit,x[7]-credit,err]):
                    b = max(-1.,min(1.,2*new))
                    for l,q in ((c,.5),(c+4,.125)):
                        history[l] += q*(b-history[l])
                last_err[m,i] = 0. if j%32==31 else targets[i]-credit
                b = .5+math.sumprod(row[:20],[v-.5 for v in x]+history)
                z = [v-mean(x) for v in x]+history
                for a in ARMS:
                    stats,w,gain = state[m,a,i]
                    if a=="reset" and j and j%32==0:
                        stats = list(cp["rules"][1]["I1"][i])
                        w = [0.]*20
                    key = m+"."+a
                    actual,*q = logs[key][i]
                    align(actual,b+math.sumprod(z,w),"rerender")
                    align(clipped(actual),p[key][i],"output")
                    require(len(q)==(4 if a!="frozen" and j%32 else 0),"probe release")
                    if q:
                        for val,prior_w in zip(q,shadows[m,a,i],strict=True):
                            align(val,b+math.sumprod(z,prior_w),"probe_render")
                        align(q[0]+q[3],q[1]+q[2],"affine")
                        align(actual,q[0]+gain[0]*(q[1]-q[0])+gain[1]*(q[2]-q[0]),"chosen")
                    if j%32==31 or a=="frozen":
                        continue
                    if q:
                        learn(stats,q,targets[i])
                    if a.startswith("search"):
                        gain = GRID[stats[5:].index(min(stats[5:]))]
                    elif a not in ("fixed","fixed1"):
                        gain = selected(stats)
                    residue = targets[i]-p[key][i]
                    d = [0.]*20
                    start = list(w)
                    for lo,hi,v in ((0,12,gain[0]),(12,20,gain[1])):
                        denom = 1+math.sumprod(z[lo:hi],z[lo:hi])
                        for t0 in range(lo,hi):
                            d[t0] = residue*z[t0]/denom
                            w[t0] = .875*w[t0] + v*d[t0]
                    shadows[m,a,i] = [[.875*a0+(x1 if qi<12 else x2)*d[qi]
                                       for qi,a0 in enumerate(start)] for x1,x2 in GRID[:4]]
                    state[m,a,i] = (stats,w,gain)
    require(chain.hexdigest()==task["receipt"]["chain"] and
            prefix.hexdigest() != task["receipt"]["prefix"],"terminal coverage")
    for row in headers[pos+1:15863]:
        prefix.update(row+b"\n")
    require(prefix.hexdigest()==task["receipt"]["prefix"],"terminal prefix")
    for (m,a,i),(stats,w,g) in state.items():
        key = m+"."+a
        transfer = task["terminal"][key][i]
        for x,y in zip(g,transfer["gain"],strict=True):
            align(x,y,"gain")
        require(sha(exact_bytes(stats))==transfer["improver"],"terminal credit")
        require(sha(exact_bytes(w))==transfer["model"],"terminal correction")
        row = cp["models"][M.index(m)][i]
        out = defaultdict(list)
        for anchor in prior:
            f,z,y,orig = anchor[i]
            held = .5+math.sumprod(row,f)
            out["held"].append((clipped(held)-y)**2)
            out["current"].append((clipped(held+math.sumprod(z,w))-y)**2)
            out["original_physical"].append((orig-y)**2)
        for method,v in out.items():
            align(mean(v),task["old_tasks"][key][method][i],"old_memory")
    for key,score in task["scores"].items():
        for phase,lst in (("full",measured[key]),("after",measured[key][32:]),("first",measured[key][:32])):
            for actual,orig in zip(zip(*lst),score[phase][:3]):
                align(mean(actual),orig,"loss")
        for v,saved in zip(list(zip(*measured[key]))[3:],score["rmse"],strict=True):
            align(math.sqrt(mean(v)),saved,"rmse",1e-8)
    return {k:dict(count=len(v),max_abs=max(v)) for k,v in gaps.items()}



def source_checkpoint_check(old,energy,cp):
    """Rebuild both transferred optimizer states solely from the historical physical predictions."""
    stream = load(old/"stream"/"sealed.bin")
    text = load(energy/"0.csv").splitlines()
    column = next(csv.reader([text[0].decode("utf-8-sig")])).index("Appliances")
    checked = 0
    peak = 0.
    distance = 0
    for i,h in enumerate(H):
        for policy in ("I1","search1"):
            state = stats0()
            w = [0.]*20
            previous = None
            for j in range(608):
                if j in (63,607):
                    k = int(j==607)
                    check = cp["rules"][k][policy][i]
                    gap = max(abs(v-u) for v,u in zip(state,check,strict=True))
                    peak = max(peak,gap)
                    require(gap<1e-10,"historical improvement state")
                    checked += len(state)
                record = struct.unpack_from("<117d",stream,2912*j+72+936*i)
                if j%32==31:
                    previous = None
                    continue
                base = record[111]
                x = record[81:93]
                z = [v-mean(x) for v in x]+list(record[24:32])
                p = clipped(base+math.sumprod(z,w))
                if previous is not None:
                    probes = [base+math.sumprod(z,row) for row in previous]
                future = float(next(csv.reader([text[4032+25*j+h].decode("ascii")]))[column])
                y = label(future,record[0],record[1])
                if previous is not None:
                    learn(state,probes,y)
                if policy=="I1":
                    g = selected(state)
                else:
                    g = GRID[state[5:].index(min(state[5:]))]
                candidate = []
                for a,b in [*GRID[:4],g]:
                    vec = []
                    for lo,hi,r in ((0,12,a),(12,20,b)):
                        den = 1+math.sumprod(z[lo:hi],z[lo:hi])
                        vec.extend(.875*w[k]+r*((y-p)*z[k]/den) for k in range(lo,hi))
                    candidate.append(vec)
                w = candidate[-1]
                previous = candidate[:4]
                distance += 4
    return dict(checked_scalars=checked, max_abs_gap=peak, old_probe_rows=distance)


def main():
    parser = argparse.ArgumentParser()
    for name in ("result","old","energy","future","private","docs"):
        parser.add_argument("--"+name,type=Path,required=(name=="result"))
    args = parser.parse_args()
    require(sha(load(args.result))=="4a892bdad9ef7ab8abb3a15125fbb142a72a67b19db132b39936c3a3dde13cb8","result pin")
    r = json.loads(load(args.result))
    out = public_check(r)
    out["result_digest"] = sha(load(args.result))
    if args.private:
        source = json.loads(load(args.docs/"INPUTS.json"))
        snapshot = load(args.private/"exchange.json")
        require(sha(snapshot)==r["checkpoint_sha256"],"version")
        mem,peak = old_rows(args.old,args.energy,source)
        out["physical_old"] = dict(rows=57,peak=peak)
        out["historical_improvers"] = source_checkpoint_check(args.old,args.energy,json.loads(snapshot))
        for name,task in r["tasks"].items():
            lines = load(args.private/(name+".sealed")).splitlines(keepends=True)
            tape = load(args.future/(name+".csv"))
            require(sha(tape)==source["tasks"][name]["sha256"],"source")
            out[name] = verify(lines,task,tape,json.loads(snapshot),mem)
    print(exact_bytes(out).decode(),end="")


if __name__=="__main__":
    main()
