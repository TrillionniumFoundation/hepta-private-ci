"""Causal student policies over a read-only, four-tool SDK teaching fixture."""
from collections import Counter
from hashlib import sha256
from itertools import combinations,permutations
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
PIN = "7b1a0edd8f6e51e4d23aa25aa20d2d8af64a16f7"
VOCAB = ("order","product","name","payment")
SERVICES = ("get_order_details","get_product_details","get_user_details","calculate")
SEEDS = (621,622,623)
KINDS = ("both","first","second","empty")
TESTS = ("familiar","compose")


def need(test,label):
    if not test:
        raise ValueError(label)


def body(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def setup(path):
    origin = Path(path).resolve()
    lock = json.loads((HERE/"sdk_source.json").read_bytes())
    need(lock["source"]==PIN and len(lock["files"])==15,"source")
    for name,h in lock["files"].items():
        p = origin/name
        need(p.resolve()==p and p.is_relative_to(origin) and sha256(p.read_bytes()).hexdigest()==h,name)
    for name in ("prefix","stream_owner","moments","overlap","teachers","sdk_fixture","agent_sdk","host"):
        need(name not in sys.modules,"initialize only once in a clean interpreter")
    sys.path[:0] = [str(origin/"circuit_transfer"),str(origin)]
    import stream_owner as owner
    import prefix
    need(Path(prefix.__file__).resolve()==origin/"prefix.py" and
         Path(owner.__file__).resolve()==origin/"stream_owner.py","imports")
    return owner,prefix


def tasks(panel,rename=SERVICES):
    need(panel in ("fit",*TESTS),"panel")
    names = dict(zip(VOCAB,rename,strict=True))
    for k in ((3,4) if panel=="compose" else (1,2)):
        for keys in combinations(VOCAB,k):
            for noise in (("", "help","confirm","yes") if panel=="fit" else ("status",)):
                cues = tuple(sorted((*keys,noise) if noise else keys))
                yield cues,tuple(names[s] for s in keys)


def demos(orders,rename=SERVICES):
    return [(x,y[::-1] if rev else y) for rev in orders for x,y in tasks("fit",rename)]


def observe(owner,entries):
    total = np.zeros((2,65,81),dtype=np.int64)
    for cues,actions in entries:
        events = [dict(kind="user",cues=list(cues))]
        for label in actions:
            events.append(dict(kind="assistant",action=label,parallel=False))
            events.append(dict(kind="tool"))
        events += [dict(kind="assistant",action="reply",parallel=False),dict(kind="end",success=True)]
        _,z = owner.accumulate("retail",[dict(seq=i,**v) for i,v in enumerate(events)])
        total += z
    return total


def points(prefix,entries):
    cues = prefix.CUES
    x = np.array([[k in v for k in cues]+[1] for v,_ in entries],np.float64).reshape(-1,len(cues)+1)
    y = np.array([[j in actions for j in SERVICES] for _,actions in entries],np.float64).reshape(-1,4)
    return x,y


def direct(x,y):
    return np.linalg.solve(x.T@x+4*np.eye(x.shape[1]),x.T@y)


def iterative(x,y):
    a = x.T@x+4*np.eye(x.shape[1])
    r = x.T@y
    z = np.zeros_like(r)
    p = r.copy()
    norm = (r*r).sum(axis=0)
    for _ in range(4*len(a)):
        live = norm>1e-24
        if not live.any():
            break
        ap = a@p
        alpha = np.divide(norm,(p*ap).sum(axis=0),where=live,out=np.zeros_like(norm))
        z += p*alpha
        r -= ap*alpha
        new = (r*r).sum(axis=0)
        p = r+p*np.divide(new,norm,where=live,out=np.zeros_like(new))
        norm = new
    need(np.max(np.abs(a@z-x.T@y))<1e-9,"conjugate gradient")
    return z


def sigmoid(z):
    return np.exp(-np.logaddexp(0.,-z))


def forward(theta,x):
    if len(theta)==1:
        return (x@theta[0],)
    u,v,b = theta
    h = np.maximum(0,x@u)
    return h@v+b,h


def gradient(theta,x,y):
    values = forward(theta,x)
    delta = (sigmoid(values[0])-y)/y.size
    if len(theta)==1:
        return [x.T@delta]
    h = values[1]
    return [x.T@((delta@theta[1].T)*(h>0)),h.T@delta,delta.sum(axis=0)]


def initialize(d,k,hidden,seed):
    rng = np.random.default_rng(seed)
    if not hidden:
        return [rng.normal(0,1/d**.5,(d,k))]
    return [rng.normal(0,(2/d)**.5,(d,16)),rng.normal(0,.25,(16,k)),np.zeros(k)]


def train(x,y,hidden,seed):
    theta = initialize(x.shape[1],y.shape[1],hidden,seed)
    m,v = ([np.zeros_like(a) for a in theta] for _ in range(2))
    for t in range(1,513):
        grad = gradient(theta,x,y)
        for a,s,r,g in zip(theta,m,v,grad):
            s *= .9
            s += .1*g
            r *= .999
            r += .001*g*g
            a -= .02*(s/(1-.9**t))/(np.sqrt(r/(1-.999**t))+1e-8)
    return theta

def association(x,y):
    found = []
    for j in range(4):
        ids = np.flatnonzero((x[:,:-1]==y[:,j,None]).all(axis=0))
        found.append(int(ids[0]) if len(ids)==1 and np.any(y[:,j]) else None)
    return found


class Stepper:
    def __init__(self,prefix,weights,kind):
        self.prefix = prefix
        self.weights = weights
        self.kind = kind

    def __call__(self,cues,done):
        events = self.prefix.Prefix()
        events.observe_user(" ".join(cues))
        names = self.prefix.ACTIONS["retail"]
        for tool in done:
            events.observe_action(names.index(tool),False)
        role = "tool" if done else "user"
        v = np.asarray((*events.before(role),1),np.int64)
        scores = self.weights["after_"+role]@v
        indices = list(range(len(names)))
        if self.kind=="masked":
            indices = [i for i in indices if names[i]=="reply" or
                       (names[i] in SERVICES and names[i] not in done)]
        best = max(scores[i] for i in indices)
        winners = [names[i] for i in indices if scores[i]==best]
        if (self.kind=="unique" and len(winners)!=1):
            return None
        return winners[0]


class SetPolicy:
    def __init__(self,prefix,predict):
        self.cues = prefix.CUES
        self.order = sorted(range(4),key=lambda j:prefix.ACTIONS["retail"].index(SERVICES[j]))
        self.predict = predict

    def __call__(self,cues,done):
        x = np.array([k in cues for k in self.cues]+[1],np.float64)
        pick = self.predict(x)
        if pick is None:
            return None
        return next((SERVICES[j] for j in self.order if pick[j] and SERVICES[j] not in done),"reply")


def solved(x,y,method):
    w = method(x,y)
    return w,dict(loss=float(np.square(x@w-y).mean()),
                  objective=float(np.square(x@w-y).sum()+4*np.square(w).sum()),
                  error=int(np.sum((x@w>=.5)!=y)))


def models(owner,prefix,entries,total,rename=SERVICES,neural=True):
    def policy(f):
        return SetPolicy(prefix,f)
    actions = {}
    diagnostics = {}
    weights = {n:np.asarray(w,np.int64) for n,w in owner.heads(total).items()}
    for how in ("unique","firstmax","masked"):
        actions[how] = Stepper(prefix,weights,how)
    actions["all"] = policy(lambda v:[True]*4)
    oracle = [prefix.CUES.index(VOCAB[rename.index(name)]) for name in SERVICES]
    actions["known"] = policy(lambda v:v[oracle])
    if not entries:
        actions["association"] = policy(lambda v:None)
        return actions,{}
    x,y = points(prefix,entries)
    ids = association(x,y)
    actions["association"] = policy(lambda v:None if None in ids else v[ids])
    diagnostics["positions"] = ids
    w,diagnostics["ridge"] = solved(x,y,direct)
    z,diagnostics["cg"] = solved(x,y,iterative)
    need(np.max(np.abs(w-z))<1e-10,"matched loss")
    for key,coef in (("ridge",w),("cg",z)):
        actions[key] = policy(lambda v,b=coef:v@b>=.5)
    if neural:
        for hidden in (False,True):
            for seed in SEEDS:
                tag = ("relu" if hidden else "logistic")+str(seed)
                net = train(x,y,hidden,seed)
                logits = forward(net,x)[0]
                diagnostics[tag] = dict(loss=float((np.logaddexp(0,logits)-y*logits).mean()),
                                        error=int(np.sum((logits>=0)!=y)))
                actions[tag] = policy(lambda v,n=net:forward(n,v)[0]>=0)
    return actions,diagnostics


class Episode:
    def __init__(self,policy,cues):
        self.policy,self.cues = policy,cues
        self.done = []
        self.end = None

    def choose(self):
        need(self.end is None,"already ended")
        label = self.policy(self.cues,tuple(self.done))
        if label=="reply":
            self.end = "reply"
        elif label is None:
            self.end = "abstain"
        elif label not in SERVICES:
            self.end = "invalid"
        elif len(self.done)>=4:
            self.end = "limit"
        else:
            self.done.append(label)
            return label
        # The host always returns a final answer. Only an unforced reply is eligible.
        return "reply"

    def result(self,goal,verified):
        got = tuple(self.done)
        hit = int(verified and self.end=="reply")
        need(not verified or sorted(goal)==sorted(got),"terminal set")
        return [hit,int(verified),len(got),int(len(set(got))!=len(got)),int(bool(set(got)-set(goal))),
                int(bool(set(goal)-set(got))),int(len(got)>len(goal)),int(len(got)<len(goal)),
                int(self.end=="abstain"),int(self.end=="limit"),int(self.end=="invalid"),
                int(hit and got==goal),int(hit and got==goal[::-1])]


FIELDS = ("complete","host_match","calls","repeat","outside_goal","missing","more","fewer",
          "abstain","limit","invalid","forward","reverse")


def summarize(obs):
    return [sum(v) for v in zip(*obs,strict=True)]


def evaluate(actions,rename=SERVICES):
    rows = {}
    for panel in TESTS:
        out = {}
        for name,policy in actions.items():
            history = []
            obs = []
            for cues,goal in tasks(panel,rename):
                session = Episode(policy,cues)
                while session.choose()!="reply":
                    pass
                z = session.result(goal,sorted(session.done)==sorted(goal))
                obs.append(z)
                history.append([session.done,session.end,z])
            out[name] = [summarize(obs),sha256(body(history)).hexdigest()]
        rows[panel] = out
    return rows


def main(owner,prefix):
    results = {}
    parts = [observe(owner,demos([r])) for r in (0,1)]
    for mode,orders in zip(KINDS,((0,1),(0,),(1,),())):
        entries = demos(orders)
        total = observe(owner,entries)
        need(np.array_equal(total,sum((parts[j] for j in orders),np.zeros_like(total))),"withdrawal")
        actions,diag = models(owner,prefix,entries,total)
        results[mode] = dict(tally=evaluate(actions),fit=diag,
                             head=sha256(total.astype("<i8").tobytes()).hexdigest())
    return dict(fields=list(FIELDS),results=results)


if __name__=="__main__":
    print(body(main(*setup(sys.argv[1]))).decode())
