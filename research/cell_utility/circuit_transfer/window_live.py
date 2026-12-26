"""Coordinate synthetic CPU workers. Only the HIA pilot outputs grant a suffix request."""
from fractions import Fraction as F
from hashlib import sha256
import base64
import json
from pathlib import Path
from random import Random
import sys
import tempfile

import numpy as np

import admit_eval as e
import window_worker as w
import peer_menu
from window_worker import require,CASES,M,RUNS,LENGTH

HERE = Path(__file__).resolve().parent


def make(role,phase,rounds,hits):
    initial = b"" if not phase else hits[np.ix_(rounds,range(role,M,4))].astype("u1").tobytes()
    return dict(role=role,phase=phase,rounds=rounds,initial=base64.b64encode(initial).decode())


def script(packet):
    worker = (HERE/"window_worker.py").read_text()
    cmd = "print(json.dumps(execute("+repr(packet)+"),sort_keys=True,separators=(',',':')))"
    return (worker+"\n"+cmd+"\n").encode()


def save(path,data):
    if path.exists():
        require(path.read_bytes()==data)
    else:
        path.write_bytes(data)


def send(folder,phase,rounds,hits=None):
    for role in range(4):
        data = script(make(role,phase,rounds,hits))
        save(folder/f"task{phase}_{role}.py",data)


def read(folder,phase,rounds,hits=None):
    receipts = []
    data = np.zeros((3,LENGTH,M),np.int64)
    for role in range(4):
        request = make(role,phase,rounds,hits)
        prompt = script(request)
        require(prompt==(folder/f"task{phase}_{role}.py").read_bytes())
        msg = (folder/f"job{phase}_{role}.json").read_bytes()
        r = json.loads(msg)
        raw = base64.b64decode(r["result"],validate=True)
        require((r["role"],r["phase"])==(role,phase) and sha256(raw).hexdigest()==r["sha"])
        pairs = [(trial,i) for trial in rounds for i in range(role,M,4)]
        require(r["rows"]==len(pairs) and len(raw)==w.ROW.size*len(pairs))
        for p,vals in zip(pairs,w.ROW.iter_unpack(raw)):
            require(vals[:2]==p and max(vals[2:])<=(8176 if phase else 16))
            data[:,p[0],p[1]] = vals[2:]
        receipts.append(dict(role=role,phase=phase,inputs=sha256(prompt).hexdigest(),sent=len(prompt),
                      received=len(msg),packet=len(raw),digest=r["sha"],cpu_ns=r["cpu_ns"]))
    return data,receipts


def early(folder,kernel):
    data,receipts = read(folder,0,list(range(LENGTH)))
    # Derive the list from actual native outputs, compare after seeing those outputs.
    src = e.matrix(data[0])
    answer = np.frombuffer(e.run(kernel,src),np.uint8).reshape(LENGTH,16)
    go = np.flatnonzero(answer.any(axis=1)).tolist()
    require(np.array_equal(answer,e.compare(kernel,data[0])))
    return data,receipts,go


def check_replay(phase,rounds,initial,reference):
    # Independent prefix-sum replay for all local decisions and the normalized wire.
    size = 8176 if phase else 16
    widths = np.array([[36+int((j-(t-1)//2)%15<7) for t in range(1,225)] for j in range(M)])
    widths[:,1::2] = 73-widths[:,::2]
    require(np.all(widths.sum(1)==8176))
    lookup = [np.repeat(np.arange(1,225),widths[j]) for j in range(M)]
    require(np.all(widths.sum(0)-widths.min(0)<=512))
    for trial in rounds:
        scope,offset = CASES[trial//RUNS]
        bits = Random(2258192+trial).getrandbits(225)
        rates = [offset+(F(0) if scope=="fair" else
                 F(1 if bits&(1<<(0 if scope=="shared" else i)) else -1,250)) for i in range(225)]
        num = np.array([p.numerator for p in rates],np.uint64)
        den = np.array([p.denominator for p in rates],np.uint64)
        caps = np.array([((1<<64)//int(v))*int(v)-1 for v in den],np.uint64)
        for i in range(M):
            rng = Random(225819200+30*trial+2*i+phase)
            raw = rng.getrandbits(64*size).to_bytes(8*size,"little")
            u = np.frombuffer(raw,"<u8").copy()
            j = lookup[i] if phase else np.zeros(size,int)
            for bad in np.flatnonzero(u>caps[j]):
                while u[bad]>caps[j[bad]]:
                    u[bad] = rng.getrandbits(64)
            hit = u%den[j]<num[j]
            prior = np.r_[0,np.cumsum(hit[:-1],dtype=np.int64)]
            bias = 2*int(initial[trial,i])-16 if phase else 0
            reverse = 2*prior+bias<np.arange(size)
            expect = (hit.sum(),(hit!=reverse).sum(),reverse.sum())
            require(np.array_equal(reference[:,trial,i],expect))
    return size*len(rounds)*M


def pricing(wins,seen):
    ref = peer_menu.price(w.P,w.P)
    coverage = F(ref["completion"])
    check_q = F(ref["breakeven"])
    require(check_q==w.Q)
    slope = F(ref["gain"])/(w.P-w.Q)
    total = slope*(int(wins.sum())-w.Q*int(seen.sum()))/coverage
    bad = sum(int(int(a)<w.Q*int(n)) for a,n in zip(wins.flat,seen.flat))
    return dict(expected_arrivals=str(int(seen.sum())/coverage),conditional_support=str(total),
                negative_members=bad,slope=str(slope))


def finish(folder,kernel,tag):
    first,reports,live = early(folder,kernel)
    rest,other = read(folder,1,live,first[0])
    answers = np.zeros((LENGTH,16),np.uint8)
    p,y = first[0,live],(first[0]+rest[0])[live]
    answers[live] = e.compare(kernel,p,y)
    sequence = check_replay(0,list(range(LENGTH)),None,first)
    sequence += check_replay(1,live,first[0],rest)
    seen = np.full((LENGTH,M),16)
    seen[live] = 8192
    require(sequence==int(seen.sum()))
    cases = []
    for i,(scope,rate) in enumerate(CASES):
        take = slice(RUNS*i,RUNS*(i+1))
        aa = answers[take]
        total = (first+rest)[:,take]
        costs = pricing(total[1],seen[take])
        sign = 1 if rate>=F(1,2) else 2
        q = max(rate,1-rate)
        yes,no = int((aa[:,0]==sign).sum()),int((aa[:,0]==3-sign).sum())
        deployment = F(costs["slope"])*(yes*(q-w.Q)+no*(1-q-w.Q))/RUNS
        cases.append(dict(scope=scope,truth=str(rate),advance=int((seen[take,0]>16).sum()),
                       received=int(seen[take].sum()),normalized=int(total[0].sum()),
                       successful=int(total[1].sum()),flipped=int(total[2].sum()),training=costs,
                       all_target=int((aa==sign).all(1).sum()),any_target=int((aa==sign).any(1).sum()),
                       full=np.bincount(aa[:,0],minlength=3).tolist(),
                       future_support=str(deployment)))
    return dict(artifact=tag["artifact"],packets=reports+other,
                decisions=sha256(answers.tobytes()).hexdigest(),observations=sequence,
                continuing=len(live),logical=M*(LENGTH+len(live)*2),
                cases=cases,production=False)


def local(folder,hia,compiler):
    # Standalone reproducibility. Never contact the study machines.
    with tempfile.TemporaryDirectory() as tmp:
        kernel,tag = e.build(hia,compiler,Path(tmp))
        send(folder,0,list(range(LENGTH)))
        for phase in (0,1):
            if phase:
                first,_,live = early(folder,kernel)
                send(folder,1,live,first[0])
            for role in range(4):
                fields = make(role,phase,live if phase else list(range(LENGTH)),first[0] if phase else None)
                msg = json.dumps(w.execute(fields),sort_keys=True,separators=(",",":"))+"\n"
                save(folder/f"job{phase}_{role}.json",msg.encode())
        return finish(folder,kernel,tag)


if __name__=="__main__":
    mode = sys.argv[1]
    folder,hia,compiler = map(Path,sys.argv[2:])
    if mode=="pilot":
        send(folder,0,list(range(LENGTH)))
    elif mode=="replay":
        with tempfile.TemporaryDirectory() as temp:
            result = local(Path(temp),hia,compiler)
            print(json.dumps(result,sort_keys=True,separators=(",",":")))
    else:
        with tempfile.TemporaryDirectory() as temp:
            kernel,tag = e.build(hia,compiler,Path(temp))
            if mode=="advance":
                first,_,live = early(folder,kernel)
                print("authorized simulated continuations",len(live))
                send(folder,1,live,first[0])
            elif mode=="verify":
                print(json.dumps(finish(folder,kernel,tag),sort_keys=True,separators=(",",":")))
            else:
                raise ValueError("phase")
