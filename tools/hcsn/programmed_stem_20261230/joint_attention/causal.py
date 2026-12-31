"""A role projection, a causal attention head and an address-selecting ReLU MLP."""
import math
import numpy as np
from field import DT,C,EPS,rms,softmax,ASK,bank,h,check

WIDTH=61
ROLES=('role_age','role_flat','query','previous','no_value','no_key')


def norm(n):
    return np.float32(math.sqrt(n/WIDTH+float(EPS)))


def stats(values):
    items=list(values)
    assert all(a.dtype==DT and np.isfinite(a).all() for a in items)
    return dict(count=sum(a.size for a in items),bytes=sum(a.nbytes for a in items),
                nonzero=sum(int(np.count_nonzero(a)) for a in items),
                fingerprint=h(b''.join(a.tobytes() for a in items)))


class Net:
    def __init__(self,field,dense=False,borrow=False):
        g=self.g=field.g
        d=WIDTH
        axes=np.where(abs(g.source).max(0)>0)[0]
        self.src=axes
        s=len(axes)
        m=len(g.tags)+7
        self.dense=dense
        self.w=w={}
        w['embed']=np.eye(32,d,dtype=DT)
        w['role_in']=np.zeros((d,g.N),DT)
        w['role_in'][:32]=g.source.T*norm(1)
        w['role_out']=np.zeros((g.N,d),DT)
        w['role_out'][:,32]=1
        w['q']=np.zeros((d,1),DT)
        w['qb']=np.array([4],DT)
        w['k']=np.zeros((d,1),DT)
        w['k'][32]=16*norm(2)
        w['v']=np.zeros((d,s),DT)
        w['v'][axes,np.arange(s)]=norm(2)
        w['o']=np.zeros((s,d),DT)
        w['o'][np.arange(s),axes]=1
        w['slope']=np.array([8],DT)
        # Repeated coefficients are shared over all compatible addresses.
        src=(2*norm(m+1)*g.source[:,axes].T).astype(DT)
        tags=(norm(m+1)*g.codes[:g.L].T).astype(DT)
        slot=(norm(m+1)*bank.CODES.T).astype(DT)
        if dense:
            idx=np.arange(g.I)
            w['ff']=np.zeros((d,g.I),DT)
            w['ff'][axes]=src[:,idx//128%g.N]
            w['ff'][g.tags]=tags[:,idx//g.W]
            w['ff'][ASK]=slot[:,idx%128]
            w['bias']=np.full(g.I,-m-1,DT)
            w['ffout']=np.zeros((g.I,d),DT)
            w['ffout'][:,-C:]=field.content.reshape(g.I,C)
        else:
            w['src'],w['tags'],w['slot']=src,tags,slot
            w['bias']=np.array([-m-1],DT)
            out=field.content.reshape(g.I,C)
            w['ffout']=out if borrow else out.copy()

    @property
    def payload(self):
        return self.w['ffout'][:,-C:]

    def attention(self,x,arm,full):
        assert arm in ROLES
        w=self.w
        h=x@w['embed']
        h+=np.maximum(rms(h)@w['role_in'],0)@w['role_out']
        z=rms(h)
        tail=slice(None) if full else slice(-1,None)
        q=z[:,tail]@w['q']+w['qb']
        k=z@w['k']
        v=z@w['v']
        if arm in ('query','previous'):
            # Same Q,K tensor shapes, using the query's low bit for self-suppression.
            p=4*norm(len(self.g.tags)+7)
            q=z[:,tail,20:21]*p
            k=-z[:,:,20:21]*p
        if arm=='no_key':
            k.fill(0)
        if arm=='no_value':
            v.fill(0)
        scores=q@k.swapaxes(-2,-1)
        steps=np.arange(x.shape[1])
        lag=steps[tail,None]-steps[None,:]
        if arm=='previous':
            scores-=np.float32(48)*(lag>1)
        elif arm not in ('query','role_flat'):
            scores-=w['slope']*lag.astype(DT)
        if full:
            scores[:,lag<0]=-np.inf
        a=softmax(scores)
        return h[:,tail]+(a@v)@w['o']

    def forward(self,x,arm='role_age',full=False,skip=False):
        """Numerical path after input validation. full=True computes every time step."""
        g,w=self.g,self.w
        y=self.attention(x,arm,full)
        z=rms(y).reshape(-1,WIDTH)
        if self.dense:
            assert not skip
            hidden=z@w['ff']+w['bias']
            np.maximum(hidden,0,out=hidden)
            delta=hidden@w['ffout']
            return (y+delta.reshape(y.shape))[:,-1,-C:]
        a=z[:,self.src]@w['src']
        b=z[:,g.tags]@w['tags']
        c=z[:,ASK]@w['slot']
        if skip:
            assert not full
            # A certified sparse application of the same shared MLP. Resolve the
            # two best code components. A nonwinning code is inactive even at
            # the highest source score. Keep all N source ReLUs, including ties.
            i,j=b.argmax(1),c.argmax(1)
            u,v=np.partition(b,-2,axis=1)[:,-2:],np.partition(c,-2,axis=1)[:,-2:]
            bound=a.max(1)+np.maximum(u[:,0]+v[:,1],u[:,1]+v[:,0])+w['bias']
            if not np.all(bound<-.25):
                raise ValueError('outside certified address subset')
            relu=np.maximum((a+u[:,1,None])+v[:,1,None]+w['bias'],0)
            col=w['ffout'].reshape(g.L,g.N,128,C)[i,:,j,:]
            delta=np.einsum('bs,bsc->bc',relu,col)
        else:
            hidden=(b[:,:,None]+a[:,None,:])[:,:,:,None]+c[:,None,None,:]
            hidden+=w['bias']
            np.maximum(hidden,0,out=hidden)
            delta=hidden.reshape(-1,g.I)@w['ffout']
        return (y[:,:,-C:]+delta.reshape(len(x),-1,C))[:,-1]

    def __call__(self,x):
        check(self.g,x)
        return self.forward(x,skip=not self.dense)


def costs(g,dense):
    """Matrix MAC counts for a whole two-token forward. Skip optimization excluded."""
    d=WIDTH
    s=int((abs(g.source).max(0)>0).sum())
    t=len(g.tags)
    shared=2*(32*d+2*d*g.N+2*d+2*s*d)+4*(1+s)
    mlp=(2*2*d*g.I if dense else 2*(s*g.N+t*g.L+7*128+g.I*C))
    return dict(common=shared,mlp=mlp,total=shared+mlp)
