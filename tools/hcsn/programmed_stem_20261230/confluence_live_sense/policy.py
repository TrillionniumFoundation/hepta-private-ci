"""Read a frozen augmented image. No sample ID, label or personal identity input."""
from pathlib import Path
import numpy as np

from confluence_budget.budget import Budget, Reader, base, correction, SHAPE, digest
from confluence_sense.decode import Q, SENSORS, envelope, other_top
from confluence.reader import Readout

AUGMENTED = '01cb118d42207b26d78ad0f09fcd2b5bbea8dad931f02835b4694bd670558ce4'
CHILD = 'ddf21b373863cae1dde0688dd273f052e8d5e1f7373b415020ce466589af0484'
POLICIES = ('budget','prior','agree','tau','stable','fixed','margin','clarify','all')


def require(value):
    if not value:
        raise ValueError('invalid live sensor input')


def normalized(x):
    if (not isinstance(x,np.ndarray) or x.dtype.kind!='i' or x.shape!=(384,) or
            x.min() < -Q or x.max() > Q):
        return False
    z = x.astype('i8',copy=False)
    return (Q-12)**2 <= int(z @ z) <= (Q+12)**2


def distinct(a,b,step):
    v = a.astype('i8',copy=False)-b.astype('i8',copy=False)
    return np.einsum('ij,ij->i',v,v) > 384*step*step


def indexed(rows, selected):
    return tuple(a[ids] for a,ids in zip(rows,selected,strict=True))


def gaps(target, first, second):
    # rows are cases. Columns are pen, optical, voice.
    d = np.maximum(0,target)[:,None]
    one = np.stack([np.take_along_axis(x,d,axis=1)[:,0] for x in first],axis=1)
    two = np.stack([np.take_along_axis(x,d,axis=1)[:,0] for x in second],axis=1)
    return one,two


def choose(target,old,one,two,tau,policy):
    require(policy in POLICIES)
    eligible = target>=0
    ask = np.zeros_like(one,dtype=bool)
    if policy == 'prior':
        eligible &= old==target
    elif policy == 'agree':
        eligible &= (one>0).all(1)
    elif policy == 'tau':
        eligible &= (one>tau).all(1)
    elif policy == 'stable':
        eligible &= (two>0).all(1)
    elif policy == 'all':
        ask[:] = True
    elif policy == 'clarify':
        ask = two<=0
    elif policy in ('fixed','margin'):
        n = (two<=0).sum(1,keepdims=True)
        order = np.arange(3)[None,:] if policy=='fixed' else np.argsort(
            np.argsort(one,axis=1,kind='stable'),axis=1,kind='stable')
        ask = order<n
    return eligible, ask & eligible[:,None]


class Live:
    @classmethod
    def load(cls,path):
        return cls(Path(path).read_bytes())

    def __init__(self,data):
        require(type(data) is bytes and digest(data)==AUGMENTED)
        self.control = Readout(data,AUGMENTED)
        t = np.frombuffer(data,'u1').reshape(SHAPE)
        self.sensor = Budget(t)
        self.previous = Reader(base(t).tobytes())
        require(self.previous.digest == CHILD and self.sensor.parent_digest == CHILD)

    def evidence(self,i,x):
        before = self.previous.scores(i,x)
        now = self.sensor.scores(i,x)
        c,r,y = self.sensor.keys[i]
        low = []
        for j in range(0,len(x),16):
            z = x[j:j+16].astype('i8',copy=False)
            view = envelope(z,c,r)
            estimate,err = correction(z,self.sensor.params[i])
            low.append(np.maximum(view[3],view[0]+estimate-err))
        low = np.concatenate(low)
        runner = np.stack([np.partition(low[:,y==d],-2,axis=1)[:,-2] for d in range(10)],axis=1)
        rival = other_top(now[1,4])
        one = now[1,3]-rival
        two = runner-rival
        require((two<=one).all())
        return before,now,one,two

    def combine(self, observations, ids):
        pre = [x[0][:,:,idx] for x,idx in zip(observations,ids,strict=True)]
        aux = [x[1][:,:,idx] for x,idx in zip(observations,ids,strict=True)]
        old = self.previous.fuse_scores(pre)['shell']
        current = self.sensor.fuse_scores(aux)
        target = current['shell']
        require(np.all((old<0) | (target==old)))
        first = indexed([x[2] for x in observations],ids)
        second = indexed([x[3] for x in observations],ids)
        one,two = gaps(target,first,second)
        return target,old,one,two,current['shell_no']

    def result(self,status,digit=None,reason=None,ask=()):
        # Only offer, failure or idle, never confirm or issue.
        event = {'hypothesis':1,'unknown':16,'clarify':0}[status]
        state,effects = self.control.change(0,event)
        require(state in (0,1,5) and not any(effects[1:4]))
        return dict(status=status,digit=digit,reason=reason,ask=list(ask),
                    state=state,authority='DENY_ALL',external_actions=0)

    def begin(self,x,policy='clarify'):
        require(policy in POLICIES)
        def closed(status,digit=None,reason=None):
            return self.result(status,digit,reason), None
        if isinstance(x,np.ndarray) and x.shape==(3,1,384):
            x=x[:,0]
        if not (isinstance(x,np.ndarray) and x.shape==(3,384) and all(normalized(v) for v in x)):
            return closed('unknown',reason='invalid')
        evidence = [self.evidence(i,z[None]) for i,z in enumerate(x)]
        target,old,one,two,no = self.combine(evidence,[np.array([0])]*3)
        if target[0]<0:
            return closed('unknown',reason='refusal' if no[0] else 'uncertain')
        eligible,ask = choose(target,old,one,two,self.sensor.tau,policy)
        if not eligible[0]:
            return closed('unknown',reason='guard')
        d = int(target[0])
        requested = {SENSORS[i]:x[i].copy() for i in range(3) if ask[0,i]}
        if not requested:
            return closed('hypothesis',digit=d)

        def finish(answers):
            nonlocal requested
            entries,requested = requested,None
            if entries is None:
                return self.result('unknown',reason='closed')
            if not isinstance(answers,dict) or answers.keys()!=entries.keys():
                return self.result('unknown',reason='missing')
            for name,first in entries.items():
                i = SENSORS.index(name)
                other = answers[name]
                if not normalized(other):
                    return self.result('unknown',reason='invalid')
                if not distinct(first[None],other[None],self.sensor.steps[i])[0]:
                    return self.result('unknown',reason='near_duplicate')
                if self.evidence(i,other[None])[2][0,d] <= 0:
                    return self.result('unknown',reason='disagree')
            return self.result('hypothesis',digit=d)

        return self.result('clarify',ask=tuple(requested)),finish
