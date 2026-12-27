"""Past-round teacher calibration, single-bit feedback. Run with the pinned SDK source."""
import asyncio
from base64 import b64encode
from hashlib import sha256
import sys
from pathlib import Path
from time import perf_counter_ns as clock
import zlib
import numpy as np
from massive_online import fixed,streams,shadow,observe,rollback
from massive_capture import PANEL,TEXT,ROUTE,ACTION,SCALE,N,setup
from massive_data import KEYS,checked
from massive_panel import require,body,digest
from massive_prior import SECOND


class Past:
    """One per teacher. No answer, ID, request or archive score is accepted here."""
    def __init__(self,widths):
        self.count = [0]*len(widths)
        self.total = [np.zeros(w,dtype=np.int64) for w in widths]

    def pick(self,i,v):
        n = self.count[i]
        require(v.dtype==np.dtype("<i4") and v.shape==self.total[i].shape
                and v[0]==0 and n<=N,"vector")
        x = v if n<2 else n*v.astype(np.int64)-self.total[i]
        return int(np.argmax(x))

    def commit(self,j,a,b):
        self.total[0] += a
        self.count[0] += 1
        self.total[j+1] += b
        self.count[j+1] += 1


def draw(bank,engine,weights,tokens,domains,actions,menus,past,collect):
    def select(text,group):
        if group is None:
            k,title,names = 0,ROUTE,domains
        else:
            k,title,names = menus.index(group)+1,ACTION,[actions[j] for j in group]
        if len(names)==1:
            v = np.zeros(1,dtype="<i4")
        else:
            prompt = tokens(title,names,text)
            h = engine.prefill(bank.embeds(prompt))[-1].astype(np.float64)
            y = weights[:len(names)]@h
            require(np.isfinite(y).all() and np.max(abs(y))<16000,"logits")
            v = np.rint(SCALE*(y-y[0])).astype("<i4")
        collect.append(v)
        picked = past.pick(k,v)
        return picked if group is None else group[picked]
    return select


async def run_teacher(f,bank,engine,task,texts,learner,who):
    _,weights,tokens = setup(bank)
    past = Past([18]+list(map(len,task.groups)))
    pending = set()
    peak = 0
    updates = []
    vectors = {}
    hits = np.zeros((4,2),dtype=int)
    errors = np.zeros(4)
    async def example(i,guess):
        nonlocal peak,errors
        turn = learner.begin(who,i)
        pending.add(turn)
        peak = max(peak,len(pending))
        try:
            record = []
            policy = draw(bank,engine,weights,tokens,task.doc["domains"],task.doc["actions"],
                          task.groups,past,record)
            j,y = await observe(f,task.groups,texts[i],policy)
            require(i not in vectors and len(record)==2,"turn")
            a,b = record
            require(j==past.pick(0,a) and y==task.groups[j][past.pick(j+1,b)],"menu")
            vectors[i] = j,a,b
            # The judge alone has access to the answer. No domain truth bit leaves it.
            ok = bool(y==task.action[i])
            hits[task.peer[i]] += np.asarray(guess)==task.action[i]
            kind,r,l = learner.deliver(turn,j,y,route_ok=ok,complete=ok)
            require(kind==("complete" if ok else "reject") and r==l,"single bit")
            updates.append([i,*guess,j,y,int(ok),r])
            if r:
                errors = np.maximum(errors,learner.verify())
        finally:
            pending.remove(turn)
            learner.cancel(turn)
    t = clock()
    for rows in streams(task):
        pred = shadow(learner,rows)
        await asyncio.gather(*(example(i,g) for i,g in zip(rows,pred,strict=True)))
        require(not pending and not learner.pending,"settled")
        for i in rows:
            past.commit(*vectors[i])
    elapsed = clock()-t
    require(peak==4 and len(vectors)==N==len(updates) and past.count[0]==N,"coverage")
    return vectors,updates,dict(source=who,peak=peak,hits=hits.tolist(),elapsed_ns=elapsed,
            errors=errors.tolist(),events=digest(updates),accepted=sum(v[5] for v in updates),
            new=sum(v[-1] for v in updates),arrivals=past.count)


def audit(vectors,updates,cap,owner,summary):
    # The complete archive is consulted for calibration comparisons only after this run.
    n = 0
    routes = actions = 0
    detail = bytearray()
    for i in range(N):
        j,a,b = vectors[i]
        require(np.array_equal(cap.domain[i],a),"domain scores changed")
        if len(b)>1:
            n += 1
        for col in range(2):
            if j==owner[cap.choices[i,col]]:
                require(np.array_equal(cap.action[i,col,:len(b)],b),"intent scores changed")
                break
        else:
            actions += 1
        routes += int(j!=owner[cap.choices[i,1]])
        detail.extend(b.tobytes())
    summary.update(forwards=[N,n,N-n],rerouted=routes,absent_from_both=actions,
             order=[int(u[0]) for u in updates],observed=[int(u[4]) for u in updates],
             first=sha256(cap.domain[:N].astype("<i4").tobytes()).hexdigest(),
             details=b64encode(zlib.compress(bytes(detail),9)).decode("ascii"))
    return summary


async def execute(folder):
    from desk_capture import load_bank
    from open_teacher import import_fixture
    f = import_fixture()
    home = folder.parent
    task,archive,learner = fixed(folder,False)
    texts = checked(folder/"local_text93.json",TEXT)
    results = []
    for i,k in enumerate(KEYS):
        who = 1<<i
        model,device,_,pin = load_bank(k,str(home/("m80" if k=="m" else k)))
        require(pin==archive[k].record["source"],"checkpoint")
        learner.grant(who,learn=True,steps=False)
        lib = home/("biased.so" if k=="m" else "implementation/engine.so")
        with device(str(lib),model.shape,model) as engine:
            v,u,s = await run_teacher(f,model,engine,task,texts,learner,who)
            result = audit(v,u,archive[k],task.owner,s)
            results.append(result)
            print(k,s["forwards"],s["accepted"],s["new"],s["rerouted"],s["absent_from_both"],flush=True)
        del engine,model
    states = [digest([a.bits.tolist(),a.target.tolist()]) for a in (learner.route,learner.leaf)]
    return dict(panel=PANEL,prior=SECOND,results=results,states=states,revoked=rollback(learner))


if __name__=="__main__":
    folder = Path(sys.argv[1])
    raw = body(asyncio.run(execute(folder)))+b"\n"
    with (folder/"causal.json").open("xb") as f:
        f.write(raw)
    print(len(raw),sha256(raw).hexdigest(),flush=True)
