"""Observed-trajectory selector. Copy alongside chooser_gate.py or set AV_PERIOD_DEPS.
No score, hidden permutation, unchosen price, generator or environment import here.
"""
from pathlib import Path
from hashlib import sha256
import json,os,sys,tempfile
ROOT=Path(__file__).resolve().parent
DEPS=Path(os.environ.get('AV_PERIOD_DEPS',ROOT)).resolve()
sys.path.insert(0,str(DEPS))
if sha256((DEPS/'chooser_gate.py').read_bytes()).hexdigest()!='1323cda0cc181a330c2e642e743a17ea049002f4cf5ffefa480bb46192d2ebf0':
    raise ValueError('chooser dependency')
import chooser_gate as g
Q,S=g.Q,g.S
need=g.need
D=32
ALL=(1<<D)-1
CAP=2
VERSION='av_period_1'
ZERO=(0,)*20


def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def pair_rows(mask):
    """One mutable HIA row for two lag candidates, two distinguishable output bits."""
    need(type(mask) is int and 0<mask<=ALL,'period set')
    return tuple((k,k+1,(S//4)*((mask>>k)&1),(S//2)*((mask>>(k+1))&1),0)
                 for k in range(0,D,2))+((0,)*5,)*4


def read_mask(rows):
    z=sum(((a//(S//4))+2*(b//(S//2)))<<(2*i)
          for i,(_,_,a,b,_) in enumerate(rows[:16]))
    need(pair_rows(z)==rows,'period coefficients')
    return z


def multiply(engine,rows,bits):
    inputs=tuple(Q*((bits>>i)&1) for i in range(D))
    y,r=engine.step(inputs,rows,ZERO)
    need(not any(r) and not any(y[16:]) and all(v%(Q//4)==0 for v in y),'exact HIA decoding')
    out=sum((v//(Q//4))<<(2*i) for i,v in enumerate(y[:16]))
    need(out==(bits&read_mask(rows)),'integer cross-check')
    return out


def rank_floor(p):
    # Lower bound for protected restart on a seven-icon ordering. No querying/simulation.
    return 2+sum(min(6-i,1+sum(z<x for z in p[i+1:])) for i,x in enumerate(p[:-1]))


def local_floor(parent):
    """Worst rank lower bound over the entire parent-centred transposition ball."""
    v=rank_floor(parent)
    for i in range(6):
        for j in range(i+1,7):
            p=list(parent)
            p[i],p[j]=p[j],p[i]
            v=min(v,rank_floor(p))
    return v


class PeriodSelector:
    """Old begin, next_query, observe, finish, hia_rows interface. Default HIA interpreter."""
    def __init__(self,parent,mode='bandit',rule='period',engine=None):
        need(mode in ('truth','bandit') and rule in ('period','point'),'selector profile')
        self.mode=mode
        self.rule=rule
        self.engine=g.h.CarryAssembly() if engine is None else engine
        self.parent=g.valid(parent)
        self._rows=pair_rows(ALL)
        self.past=self.age=self.misses=self.round=0
        self._running=None
        self.plan=None

    def hia_rows(self):return self._rows

    def _begin(self):
        known=(1<<self.age)-1
        mask=read_mask(self._rows)
        ones=multiply(self.engine,self._rows,self.past)
        forced=None
        if not (mask&~known) and ones in (0,mask):forced=int(bool(ones))
        prior=(self.past&1) if self.age else 1
        active=forced is not None and forced!=prior and self.misses<CAP
        bound=None
        if active and self.rule=='point':
            active=bool(forced)
            if active:
                bound=3 if self.mode=='truth' else local_floor(self.parent)-13
                active=bound>0
        arm=int(forced) if active else prior
        self.plan=dict(action=arm,prior=prior,forced=forced,override=bool(active),
            floor_if_local=bound,lag_mask=mask)
        self._running=g.launch(self.parent,arm)
        return arm

    def begin(self):
        need(self._running is None,'pending')
        return self._begin()

    def next_query(self):
        need(self._running is not None,'begin required')
        return self._running.next_query()

    def observe(self,bit):
        need(self._running is not None,'begin required')
        self._running.observe(bit)

    def finish(self):
        need(self._running is not None and self.next_query() is None,'incomplete trial')
        record=g.infer(self.parent,self.plan['action'],self._running,'bandit')
        need(not record['replayed_runs'] and not record['replayed_queries'],'counterfactual')
        need(self.mode!='truth' or not record['observed_flip'],'honesty violated')
        y=int(record['local'])
        known=(1<<self.age)-1
        match=ALL^((self.past^(ALL if y else 0))&known)
        alive=multiply(self.engine,self._rows,match)
        wrong=int(self.plan['override'] and self.plan['action']!=y)
        need(not wrong or not alive,'inconsistent vote')
        old=self._rows
        newrows=pair_rows(alive or ALL)
        result=dict(record,**{k:v for k,v in self.plan.items() if k!='action'},
                    reset=int(not alive),wrong=wrong,writes=sum(a!=b for a,b in zip(old,newrows)),
                    bits_changed=(self.plan['lag_mask']^(alive or ALL)).bit_count(),
                    row_edits=sum(u!=v for u,v in zip(self.parent,record['child'])),
                    after=alive or ALL,round=self.round)
        self.age=min(self.age+1,D) if alive else 1
        self.past=((self.past<<1)|y)&ALL if alive else y
        self.misses+=wrong
        self.round+=1
        self._rows=newrows
        self.parent=record['child']
        self._running=self.plan=None
        return result

    def snapshot(self):
        active=None if self._running is None else [r[2] for r in self._running.history]
        payload=dict(version=VERSION,parent=self.parent,profile=[self.mode,self.rule],
             rows=self._rows,past=self.past,age=self.age,misses=self.misses,
             generation=self.round,active=active)
        return dict(state=payload,sha256=sha256(pack(payload)).hexdigest())

    @classmethod
    def restore(cls,snapshot,engine=None,expected=None):
        need(type(snapshot) is dict and set(snapshot)=={'state','sha256'},'envelope')
        d=snapshot['state']
        token=sha256(pack(d)).hexdigest()
        need(token==snapshot['sha256'] and (expected is None or token==expected),'state identity')
        need(set(d)=={'version','parent','profile','rows','past','age','misses','generation','active'}
             and d['version']==VERSION,'profile')
        obj=cls(d['parent'],*d['profile'],engine=engine)
        age,misses,past,n=(d[k] for k in ('age','misses','past','generation'))
        need(all(type(i) is int for i in (age,misses,past,n)) and 0<=age<=min(n,D)
            and (age==0)==(n==0) and 0<=misses<=min(CAP,n) and 0<=past<(1<<age),'history')
        rows=tuple(tuple(q) for q in d['rows'])
        need(all(type(v) is int for q in rows for v in q),'coefficients')
        mask=read_mask(rows)
        if age<D:
            exact=sum(1<<(j-1) for j in range(1,D+1)
                      if j>=age or ((past^(past>>j))&((1<<(age-j))-1))==0)
            need(mask==exact,'short age mask')
        else:
            for j in range(1,D+1):
                if (mask>>(j-1))&1:need(((past^(past>>j))&((1<<(age-j))-1))==0,'lag implication')
        obj._rows=rows
        obj.age,obj.misses,obj.past,obj.round=age,misses,past,n
        if d['active'] is not None:
            bits=d['active']
            need(type(bits) is list and len(bits)<=40 and
                all(type(b) is int and b in (0,1) for b in bits),'prefix')
            obj.begin()
            for b in bits:obj.observe(b)
        need(pack(obj.snapshot())==pack(snapshot),'noncanonical state')
        return obj

    def save(self,path):
        """Atomic replace for a caller-owned path. Keep token independently for stale reads."""
        p=Path(path)
        item=self.snapshot()
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as stream:
            name=stream.name
            try:
                stream.write(pack(item))
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                Path(name).unlink(missing_ok=True)
                raise
        try:os.replace(name,p)
        finally:Path(name).unlink(missing_ok=True)
        return item['sha256']

    @classmethod
    def load(cls,path,engine=None,expected=None):
        return cls.restore(json.loads(Path(path).read_bytes()),engine,expected)
