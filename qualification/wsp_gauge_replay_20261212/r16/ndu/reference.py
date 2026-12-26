"""Independent scalar conventions used for archived witnesses and label-blind new inputs."""
from circuit import *
def encode(x,w,mid):
    # Inversion is not used here. mid is the supplied integer source quote sum.
    z=x.z-x.z.sum(axis=1)[:,None]/7.
    pricing=np.array([(z[:,i]+z[:,-1-i])/2 for i in range(3)]).T
    sides=np.array([(z[:,-1-i]-z[:,i])/2 for i in range(3)]).T
    hour=2*np.pi*(x.mark%DAY)/DAY;phase=x.j*np.pi/2
    even=np.column_stack([pricing,x.code//2,x.post[:,0],np.log(np.maximum(x.post[:,2],1e-12)),x.cost,np.log1p(x.age),
           np.cos(hour),np.sin(hour),np.cos(2*hour),np.sin(2*hour),np.cos(phase),np.sin(phase)])
    odd=np.column_stack([sides,np.where(x.code%2,1.,-1.)])/w['r']
    even=np.maximum(-4,np.minimum(4,(even-w['mu'])/w['s']))
    E=[even]
    for a in (even,odd):E.extend([a[:,j]*a[:,l]/np.sqrt(18)for j in range(a.shape[1])for l in range(j,a.shape[1])])
    x.E=np.column_stack(E)
    x.base=np.column_stack([odd]+[odd[:,j]*even[:,l]/np.sqrt(18)for j in range(4)for l in range(14)])
    hist=np.zeros((x.n,7));depth=np.zeros(x.n,int)
    positions=np.argsort(x.mark)
    for i in positions:
        links=[]
        for h in range(1,9):
            t=x.mark[i]-h*900000
            if t//DAY!=x.mark[i]//DAY:break
            ids=np.where(x.mark==t)[0]
            if not len(ids):break
            assert len(ids)==1 and x.anchor[ids[0]]<x.anchor[i]
            links.append(10000.*(float(mid[i])-mid[ids[0]])/mid[ids[0]])
        depth[i]=len(links)
        for j,v in enumerate([1,2,4,8]):
            if len(links)<v:continue
            hist[i,j]=links[v-1]/(4*np.sqrt(v))
            if v>1:hist[i,j+3]=(v*links[0]-links[v-1])/(5*(v-1))
    x.H=np.column_stack([x.base,np.clip(hist,-4.,4.)]);x.depth=depth
    return x
def forward(x,w):
    def head(q,h):
        a=w[q+'_1'];return h[:,:a.shape[0]].dot(a)+w[q+'_0']
    p=np.maximum(.001,np.minimum(.999,head('gate',x.E)))
    even=head('even',x.E);odd=head('odd',x.H)
    tab=np.zeros((x.n,2),'i1');sides=np.zeros_like(tab);trigger=np.zeros_like(tab,bool)
    for j in range(4):
        h=x.j==j;e=x.E[h];o=x.H[h];b=even[h]+head(str(j)+'_mean',e)-.10-x.cost[h,None]
        d=odd[h]+head(str(j)+'_diff',o)
        penalty=(1.-p[h])*np.clip(head(str(j)+'_hole',e),-8.,0.)
        call=p[h]*(b+d)+penalty;put=p[h]*(b-d)+penalty
        win=np.maximum(call,put)>0
        trigger[h]=win;sides[h]=np.where(d>=0,1,-1)
        tab[h]=np.where(win&(p[h]>=.9),sides[h],0)
    return tab,p[:,0]>=.9,sides,trigger
def walk(x,tables):
    tape=np.zeros((len(tables),len(x.time)),np.int8);rights=np.full((len(tables),x.hr),2)
    for i,pos in enumerate(x.ix):
        if i:assert x.ix[i-1]<pos
        idx=pos//4;r=rights[:,idx];a=np.zeros(len(tables),'i1')
        for n in (1,2):
            rows=r==n;a[rows]=tables[rows,i,n-1]
        tape[:,pos]=a;rights[:,idx]-=(a!=0)
    assert rights.min()>=0
    return tape
def restored():
    s=get('seal.json');w={}
    with np.load(O/'readouts.npz',allow_pickle=False)as f:
        for key in f.files:
            n,q=key.split('__');w.setdefault(n,{})[q]=f[key]
    assert list(w)==s['weight_arms']
    return w
def tables(x,W):
    s=get('seal.json');dist=get('mixtures.json');w=parent();L=library(w)
    tabs={n:forward(x,coef)[0]for n,coef in W.items()}
    for n in ('finite','strict_pool','memory','balanced'):
        rec=dist[n]
        t=np.stack([forward(x,compile_weights(w,L,i))[0]for i in rec['ids']])
        v=np.einsum('k,kir->ir',rec['p'],t)
        for q in (.5,.75):tabs['vote_'+n+'_'+str(q)]=np.where(abs(v)>q,np.sign(v),0)
    tabs.update(wait=np.zeros((x.n,2)),call_only=np.maximum(tabs[s['primary']],0),put_only=np.minimum(tabs[s['primary']],0))
    assert list(tabs)==s['arms']
    return np.stack(list(tabs.values())).astype('i1')
def literal(x,y,A,fee):
    # [strategy,day,lag,measure]. Iterate events and accumulate by UTC day directly.
    out=np.zeros((len(A),len(x.days),3,4))
    for h,day in enumerate(x.h):
        col=int(np.searchsorted(x.days,day));cash=np.zeros((len(A),3));holes=np.zeros_like(cash)
        lower=np.zeros_like(cash);upper=np.zeros_like(cash)
        for j in reversed(range(4)):
            i=4*h+j;a=A[:,i,None];b,s=y[i].T
            executed=a!=0;missing=executed&~np.isfinite(b)
            reward=np.where(executed&~missing,b*a-s-fee,0.)
            cash+=reward;holes+=missing
            lower=np.where(missing,-4.,np.minimum(4,np.maximum(-4,(15*lower)/16+reward)))
            upper=np.where(missing,4.,np.minimum(4,np.maximum(-4,(15*upper)/16+reward)))
        out[:,col]+=np.stack([cash,lower,upper,holes],axis=2)
    return out
