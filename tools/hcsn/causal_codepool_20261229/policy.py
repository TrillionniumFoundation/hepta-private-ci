"""Direct evidence transfer for HIA comparison masks. No target fitting."""
from cohort import ROOT, ONLINE, load, save, check
from gate import load_model, TransferGate
from online import Candidates, Source, contexts, read, Native, sha
from controls import mixture, K
from field import Field
from stem import digest, Q, step
from scipy.special import softmax
import numpy as np

ARMS = ('reset','peer','local','combined')
METHODS = ('prior_count','suffix','borrow','online','static_prior','full_count',
           'full_suffix','full_borrow','full_online','static_k','static_mix',
           'static_key_mix',*ARMS,'fixed','single','direct','guarded')


def strengths(model,j):
    """Seven priors at the address and four suffix levels. k=2 is full_borrow."""
    source = model.source
    seen = model.base.seen[j]
    alpha = K[:,None]
    p = (seen+alpha*source.base[j])/(seen.sum()+alpha)
    support = 0
    for d,key in enumerate(contexts(model.tail,j),1):
        c = model.counts.get(key)
        ext = source.history.get(key)
        if c is None and ext is None:
            continue
        if c is None:
            c = np.zeros(6)
        if ext is None:
            donor = 0.
        else:
            support = max(support,int(ext.sum()))
            donor = 4*ext/(8+ext.sum())
        escape = 1+.5*d+np.count_nonzero(c)
        z = c+donor+escape*(alpha/2)*p
        p = z/z.sum(1,keepdims=True)
    return p,support


def source_files():
    parts = [read(tag) for tag in ('train','select','test')]
    check(len(set().union(*parts))==sum(map(len,parts))==100, 'source paths')
    return parts


def train():
    """Forward chaining. Each likelihood sees only older snapshots and its own past."""
    first,second,third = source_files()
    logits = np.zeros((32,7))
    exposures = np.zeros(32,dtype=int)
    probs,ids = [],[]
    for previous,evaluation in [(first,second),(first|second,third)]:
        donor = Source(previous)
        for rows in evaluation.values():
            model = Candidates(donor)
            visited = set()
            for _,j,y in rows:
                bank = model.predict(j)
                p,_ = strengths(model,j)
                check(abs(p[1]-bank[5]).max()<2e-14, 'source anchor')
                visited.add(j)
                obs = p[:,y]
                ll = np.log(obs)
                logits[j] += ll-ll.mean()
                probs.append(obs)
                ids.append(j)
                model.reveal(y)
            for j in visited:
                exposures[j] += 1
    check(len(ids)==9615,'source count')
    scores = logits/(len(second)+len(third))
    probs = np.asarray(probs)
    fixed_loss = -np.log(probs).mean(axis=0)
    key_mix=[]
    for j in range(32):
        sample = probs[np.array(ids)==j]
        key_mix.append(mixture(sample) if len(sample) else dict(weights=[1/7]*7,gap=0.,count=0,swaps=0))
    return dict(keys=K.tolist(),source_files=list(map(len,(first,second,third))),feedback=len(ids),
                exposures=exposures.tolist(),scores=scores.tolist(),pooled_nll=fixed_loss.tolist(),
                fixed=int(fixed_loss.argmin()),global_fit=mixture(probs),key_fit=key_mix)


def local_update(slow,fast,e,op,tick):
    u = .5+.5*np.tanh(e/4)
    args = tuple(np.full_like(slow,k) for k in (3*Q//4,7*Q//32,Q//64,3*Q//8))
    args += (np.floor(5*Q/8*u).astype(np.int64),)
    return step(args,slow,fast) if op is None else op(args,slow,fast,0,tick)


class Stack:
    """One protected 28-row FP32 matrix with two frozen and two mutable heads."""
    def __init__(self,field,prior,op):
        self.op,self.H,self.dual = op,field.H,field.dual
        self.peer = np.asarray(prior['scores'])
        x = np.zeros((33,4,7))
        x[:32,1] = x[:32,3] = self.peer
        self.target = x
        self.initial = (x.reshape(33,28).T @ self.dual.T).astype('<f4')
        self.reset()

    def reset(self):
        self.w = self.initial.copy()
        self.expected = self.target.copy()
        self.slow = np.full((32,7),Q//2,dtype=np.int64)
        self.fast = self.slow.copy()
        self.pole = np.zeros((32,7))
        self.pending = None
        self.moves = self.t = 0
        self.peak = self.delta = 0.

    def predict(self,j,bank):
        check(self.pending is None and type(j) is int and 0<=j<32,'address or missing feedback')
        check(bank.shape==(7,6) and bank.min()>0 and abs(bank.sum(1)-1).max()<1e-12, 'bank')
        scores = (self.w @ self.H[j]).astype(float).reshape(4,7)
        self.peak = max(self.peak,float(np.max(abs(scores-self.expected[j]))))
        p = softmax(scores,axis=1) @ bank
        direct = softmax(self.expected[j,3]) @ bank
        self.delta = max(self.delta,float(abs(np.log(direct)-np.log(p[3])).max()))
        first = softmax(self.peer[j]+self.pole[j]) @ bank
        self.pending = j,bank.copy()
        return dict(zip(ARMS,p),fixed=(p[1]+p[2])/2,single=first,direct=direct)

    def reveal(self,y):
        check(self.pending is not None and type(y) is int and 0<=y<6,'observation')
        j,bank = self.pending
        ll = np.log(bank[:,y])
        e = ll-ll.mean()
        self.pole[j] = (43/96)*self.pole[j]+3*np.tanh(e/4)
        b,a = local_update(self.slow[j],self.fast[j],e,self.op,self.t)
        self.slow[j],self.fast[j] = b,a
        local = 12.8*((b+3*a)/(4*Q)-.5)
        self.expected[j,2:] = [local,self.peer[j]+local]
        old = self.w[14:].astype(float)
        residual = self.expected[j,2:].ravel() - old @ self.H[j].astype(float)
        updated = (old + np.outer(residual,self.dual[:,j])).astype('<f4')
        self.moves += int(np.any(updated!=self.w[14:]))
        self.w[14:] = updated
        self.t += 1
        self.pending = None

    def report(self):
        check(self.pending is None and np.array_equal(self.w[:14],self.initial[:14]), 'fixed rows')
        diff = abs(self.H.astype(float) @ self.w.astype(float).T - self.expected.reshape(33,28))
        check(max(self.peak,self.delta,diff.max())<2e-4,'readout mismatch')
        return dict(writes=self.t,changes=self.moves,peak=self.peak,direct=self.delta,
                    final=float(diff.max()),silent=float(diff[-1].max()),matrix=digest(self.w))


class Engine:
    """Only predict(j) can produce distributions. It cannot receive file names or labels."""
    def __init__(self,op):
        self.op = op
        self.fit = load(ROOT/'policy.json')
        self.mix = np.asarray(self.fit['global_fit']['weights'])
        self.key_mix = np.array([r['weights'] for r in self.fit['key_fit']])
        self.old,self.online = load_model(op)
        self.source = Source({k:v for part in source_files() for k,v in part.items()})
        self.stack = Stack(self.online,self.fit,op)

    def reset(self):
        self.online.reset()
        self.stack.reset()
        self.oldbank = Candidates(self.old,self.op)
        self.fullbank = Candidates(self.source,self.op)
        self.guard = TransferGate()
        self.full_state = np.tile(self.online.prior,(32,1))
        self.pending = None

    def predict(self,j):
        check(self.pending is None,'missing feedback')
        a = self.oldbank.predict(j)
        b = self.fullbank.predict(j)
        p,n = strengths(self.fullbank,j)
        check(abs(p[1]-b[5]).max()<2e-14,'anchor')
        dist = dict(prior_count=a[0],suffix=a[1],borrow=a[5],online=self.online.predict(j,a),
                    static_prior=self.source.base[j],full_count=b[3],full_suffix=b[4],
                    full_borrow=b[5],full_online=self.full_state[j]@b,
                    static_k=p[self.fit['fixed']],static_mix=self.mix@p,static_key_mix=self.key_mix[j]@p)
        dist.update(self.stack.predict(j,p))
        accept = bool(n and self.fit['exposures'][j])
        out,alpha,failed = self.guard.forecast(b[5],dist['combined'],float(accept))
        dist['guarded'] = out
        if not accept:
            check(np.array_equal(b[5],out),'unsupported drift')
        self.pending = j,b
        arr = np.stack([dist[k] for k in METHODS])
        check(arr.min()>0 and abs(arr.sum(1)-1).max()<1e-12, 'normalized')
        return arr,dict(supported=accept,alpha=alpha,failed=failed,cold=self.fullbank.base.seen[j].sum()==0)

    def reveal(self,y):
        check(self.pending is not None and type(y) is int and 0<=y<6,'missing proposal')
        j,b = self.pending
        u = self.full_state[j] * b[:,y]**self.online.eta
        self.full_state[j] = (1-self.online.share)*(u/u.sum())+self.online.share*self.online.prior
        self.guard.reveal(y)
        self.stack.reveal(y)
        self.online.reveal(y)
        self.oldbank.reveal(y)
        self.fullbank.reveal(y)
        self.pending = None


if __name__=='__main__':
    policy = train()
    print(policy['pooled_nll'],policy['global_fit'])
    save(ROOT/'policy.json',policy)
