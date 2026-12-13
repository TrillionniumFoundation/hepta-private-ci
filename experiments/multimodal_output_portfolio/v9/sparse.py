"""Separate training and online execution. Rust must acknowledge before each update."""
import media as m
from media import np, sys, Path, json
import timing
from mp1 import Trace, digest
from media_wire import encoded
import subprocess
import time


def train_model(x,y,reg):
    center = x.mean(0)
    scale = np.maximum(x.std(0), .035)
    z = (x-center)/scale
    gram = z.T @ z
    gram.flat[::len(gram)+1] += reg*len(z)
    bias = y.mean(0)
    return center,scale,np.linalg.solve(gram,z.T @ (y-bias)),bias


def predict(model,x):
    center,scale,weights,bias = model
    return (x-center)/scale @ weights + bias


def fit(train,dev,event,*,full_bank=False):
    # Only fitting and selection actors enter the saved readout and value models.
    actors,x,p,y,w = m.banks([train,dev],event)
    values,_,_ = m.costs(p,y,w)
    _,_,_,first,second = timing.policies(actors,x,p,values)
    same = [i for i,(j,k) in enumerate(m.PLANS) if j==first and k]
    fixed = m.PLANS.index((first,second))
    ids = actors<48
    critic = train_model(timing.design(x,p,2,first)[ids],
                         (values[:,same]-values[:,fixed,None])[ids],.12)
    weights = {}
    for t,obs in enumerate(x):
        frame = obs[ids,4:104]
        for j, target in enumerate(y):
            if t==1 and j!=first-1 and not full_bank:
                continue
            offset = (0,0,frame,np.tile(frame,(1,6)))[j]
            weights[t,j] = train_model(obs[ids],target[ids]-offset,.65)
    return first,critic,weights


class Live(Trace):
    """Synchronously compare the exact reply before returning control."""
    def __init__(self,proc,sid,latents):
        self.proc = proc
        self.received = []
        super().__init__(sid,0,digest(b"CREMA-D:v9:eta=1.5:fee=0.002:joint=.4"),latents)

    def _record(self,*args,**kwargs):
        super()._record(*args,**kwargs)
        self.proc.stdin.write(self._requests[-1]+"\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        got, expected = line.rstrip("\n"), self._responses[-1]
        if expected.startswith("MP1\tOK\tCHOOSE\t"):
            got, _, v = got.rpartition("\t")
            expected, _, score = expected.rpartition("\t")
            if float(v)!=float(score):
                raise ValueError("wrong score")
        if got!=expected:
            raise ValueError("wrong action, phase, identity or cost")
        self.received.append(line)


def visible(words,a,v,event,stage):
    k = (1,3,5)[stage]
    # Prefix slices only. Zero padding for the fixed batch interface is never scored.
    assert a.shape[1]==4*k and v.shape[1]==k
    return m.encode((words,np.pad(a,((0,0),(0,20-4*k),(0,0))),
                     np.pad(v,((0,0),(0,5-k),(0,0),(0,0)))),event)[stage]


def decode(model,obs,j):
    val = predict(model,obs)
    if j==0:
        val = np.exp(3*(val-val.max(1,keepdims=True)))
        return val / val.sum(1,keepdims=True)
    if j==2:
        val += obs[:,4:104]
    if j==3:
        val += np.tile(obs[:,4:104],(1,6))
    return np.rint(np.clip(val,0.,1.)*255)/255


def infer(model, event, words, audio, video, native, reader=visible, engine=None, *, readout="selected"):
    if readout not in ("selected","all"):
        raise ValueError("unknown readout")
    first,critic,weights = model
    assert audio.shape[1:]==(20,40) and video.shape[1:]==(5,10,10)
    calls = np.zeros((3,4),int)
    scores, paths, replies, final, digests = [], [], 0, [], []
    fallbacks = 0
    def choose(wire, values):
        nonlocal fallbacks
        if engine is None:
            return wire.choose(values)
        from hia_choice import select
        enabled = sum(wire.counts)<2
        pairs = [(x,0.) if enabled else None for x in values[1:]]
        winner,fallback = select(engine,wire,values[0],pairs)
        fallbacks += int(fallback)
        return winner
    start = time.perf_counter()
    with subprocess.Popen([native],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        for i,word in enumerate(words):
            def read(t):
                k = (1,3,5)[t]
                return reader([word],audio[i:i+1,:4*k],video[i:i+1,:k],event,t)
            def head(t,j):
                calls[t,j] += 1
                return decode(weights[t,j],z[t],j)
            def refresh(t,j):
                if readout=="all":
                    return [head(t,lane) for lane in range(4)][j]
                return head(t,j)
            def latents():
                return [digest(np.asarray(v,dtype="<f8").tobytes()) for v in curr]
            z = [read(0)]
            curr = [head(0,j) for j in range(4)]
            init = curr.copy()
            wire = Live(proc,i+1,latents())
            a = choose(wire,[float(j==first) for j in range(5)])
            assert a==first
            z.append(read(1))
            curr[a-1] = refresh(1,a-1)
            wire.refined(latents())
            z.append(read(2))
            inp = timing.design(z,[init,curr],2,first)
            diff = predict(critic,inp)[0]
            scores.append(diff)
            b = choose(wire,[-1.-max(diff), *(-diff)])
            assert b
            curr[b-1] = refresh(2,b-1)
            wire.refined(latents())
            assert choose(wire,[0.]*5)==0
            outputs = [encoded(j,r[0]) for j,r in enumerate(curr)]
            wire.emitted([digest(row) for row in outputs])
            assert wire.remaining==0
            wire.verify("".join(wire.received))
            replies += len(wire.received)
            digests.append(digest((wire.tsv()+"".join(wire.received)).encode()))
            paths.append((a,b))
            final.append(curr)
        proc.stdin.close()
        assert proc.wait(timeout=30)==0
    used = sum(int(calls[t,j])*weights[t,j][2].size for t,j in weights)
    dense = len(words)*sum(len(weights[t,first-1][0])*(4+960+100+600)
                           for t in range(3))
    return paths,np.asarray(scores),final,dict(hia_fallbacks=fallbacks,calls=calls.tolist(),commands=replies,
           linear_decoder_macs=used,all_heads_each_clock_macs=dense,
           elapsed_s=time.perf_counter()-start,transcript=digest("".join(digests).encode()))


def run(base,native):
    data,_ = m.load_cache(base)
    _,words,_,audio,video = data[-1]
    out = dict(binary=digest(Path(native).read_bytes()),n=len(words))
    for event in (True,False):
        model = fit(*data[:2],event)
        paths,score,final,report = infer(model,event,words,audio[:,:20],video[:,:5],native)
        # Only now use the full data for independent dense evaluation.
        a,x,p,y,w = m.banks(data,event)
        values,ages,_ = m.costs(p,y,w)
        choices,tables,test,_,_ = timing.policies(a,x,p,values)
        error = np.max(np.abs(score-tables["late"][test]))
        assert error < 1.e-10
        compare = np.zeros(4)
        for i,idx in enumerate(test):
            plan = choices["late"][idx]
            assert paths[i]==m.PLANS[plan]
            for j,age in enumerate(ages[plan]):
                compare[j] = max(compare[j],np.max(np.abs(p[age][j][idx]-final[i][j])))
        assert compare.max() < 1.e-10
        report.update(max_payload_error=compare.tolist(),max_critic_error=float(error),
                      schedules_equal=len(test),linear_mac_ratio=report["linear_decoder_macs"]/report["all_heads_each_clock_macs"])
        out["event" if event else "plain"] = report
    return out


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2]),allow_nan=False))
