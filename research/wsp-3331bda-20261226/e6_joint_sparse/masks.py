"""Exact restricted-support verification on the actual edited positions."""
from problem import *
from cardinality import dot,pack,flatten,header,vzero
from proof_read import base_data
import tempfile,subprocess

def mask_cpp():
    src=(PREV/'integer.cpp').read_text()
    edits=[
     ('L=5','L=7'),('(8<<A)','(32<<A)'),('v<=8*U','v<=32*U'),
     ('row[j]=bounded(-U,U)','row[j]=bounded(-3*U,3*U)'),
     ('(9*U)/4','3*U'),('initial)v=bounded(0,200*U)','initial)v=bounded(-200*U,200*U)'),
     ('I target;','I target;bool live[C];'),
     ('current+=sq(mag(h[a])+192);','''if(live[a])current+=sq(mag(h[a])+192);
        else {
            I w=old[a][neuron];
            current+=2*prod(w,h[a])-sq(w)+Z(300)*U;
            h[a]=w;
        }'''),
     ('+80;', '+160;'),
     ('+10000;','+30000;'),
     ('squared+=sq(bound);','if(live[a])squared+=sq(bound);'),
     ('degree=int(bounded(1,5));target=bounded(0,10*U);','''degree=int(bounded(1,L));target=bounded(-10*U,10*U);
            for(int a=0;a<C;a++)live[a]=bool(bounded(0,1));'''),
     ('if(!expand(0,0))return 3;','''for(int j=0;j<degree;j++)idx[j]=j;
            if(!expand(degree,0))return 3;''')]
    for a,b in edits:
        assert src.count(a)==1,a
        src=src.replace(a,b)
    return src

def build_mask(d):
    folder=Path(d)
    (folder/'masks.cpp').write_text(mask_cpp())
    exe=folder/'masks'
    subprocess.run(['g++','-O3','-std=c++17','-Wall','-Wextra','-Werror',
                    str(folder/'masks.cpp'),'-o',str(exe)],check=True)
    return exe

@lru_cache(maxsize=None)
def restricted(key,ids):
    X=reference(key)[0]
    rows=[[row[j]for j in ids] for row in X]
    basis=[]
    left=set(range(10))
    while left:
        def orth(i):
            v=rows[i].copy()
            for w in basis:
                a=dot(v,w)/dot(w,w)
                v=[x-a*y for x,y in zip(v,w,strict=True)]
            return v
        i=0 if 0 in left else max(sorted(left),key=lambda j:dot(orth(j),orth(j)))
        left.remove(i)
        v=orth(i)
        if dot(v,v)>0:basis.append(v)
        if len(basis)==len(ids):break
    assert len(basis)>0
    L=[]
    for v in basis:
        sq=dot(v,v)
        radius=F(isqrt(floor(sq*(1<<176))),1<<88)
        assert radius>0 and radius**2<=sq
        L.append([dot(row,v)/radius for row in rows])
    for v in rows:
        assert sum(dot(v,w)**2/dot(w,w) for w in basis)==dot(v,v)
    return [list(row)+[F()]*(86-len(basis))for row in zip(*L)],len(basis)

def fixes(key,ids,side,bias=False):
    c=initial(key)[0]
    z,r=gradient(c,ids,margin=1.5e-5)
    assert r.success
    ret=[]
    for j in np.where(r.multipliers>1.e-8)[0]:
        state=int(c.index[j])
        t=next(t for t,s in enumerate(STATES) if state==s)
        expected=int(TARGET[t])
        rival=-1
        for q in range(6):
            G=np.array([[0,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,-1],[0,0,0,1]])
            if np.array_equal(G[expected]-G[q],c.competition[j]):rival=q
        assert rival>=0
        ret.append([t,rival,round(float(r.multipliers[j])*1.e7),round(abs(float(forward(c,z)[1][state,3]))*1.e7)])
    if bias:
        ret.extend([[2,1,1000000,0],[6,1,1000000,0]])
    return ret

def witness(key,side,terms):
    info=base_data(key)[2]
    Y=[[F()for _ in range(4)]for _ in range(10)]
    gamma=F()
    for t,rival,mi,ti in terms:
        m=F(mi,10**7);b=F(ti,10**7)
        assert min(m,b)>=0
        state=STATES[t]
        _,_,legal,expected,_=info[state]
        assert legal[expected] and legal[rival] and legal[0] and legal[5]
        charge=F(15,10**6)
        if t==0:
            assert (expected,rival)==(3,5)
            assert side in (0,1)
            lo=F(side,4);hi=lo+F(1,4)
            a=tanh_bounds(lo/2)[0]
            slope=(tanh_bounds(hi/2)[0]-a)/(hi-lo)
            assert slope>0
            Y[t][2]+=m;Y[t][3]-=m*slope
            charge+=a-slope*lo
        else:
            assert expected in (4,5) and rival in (0,1,2,3)
            low,high=tanh_bounds(b/2)
            slope=(1-low**2)/2
            intercept=high-b*(1-high**2)/2
            Y[t][3]+=m*slope*(1 if expected==5 else -1)
            if rival:Y[t][rival-1]-=m
            charge-=intercept
        gamma+=m*charge
    assert sum(map(abs,flatten(Y)))<=10
    assert all(not x or round(x*U)for x in flatten(Y))
    return Y,gamma

def support(ids):
    assert sorted(set(ids))==list(ids)
    mask=np.zeros(4324,bool)
    mask[ids]=True
    A=mask[:196].reshape(4,49).T
    B=mask[196:].reshape(48,86)
    return A,B

def exact0(yi,i,A):
    w=O[:,i]
    base=F()
    for a,(v,u)in enumerate(yi):
        q=F(w[a])
        base+=2*max(v*q,u*q)
        if A[a]:base+=max(v*v,u*u)
    return base

def suggest(key,i,Y,I,A,extra=30):
    if not I:return 0
    X=np.asarray(reference(key)[0],dtype=float)[:,I]
    Z=np.asarray(reference(key)[1],dtype=float)[:,i]
    y=np.array(Y,dtype=float)
    def score(u):
        h=np.tanh(Z+X@u);v=h@y
        g=((O[:,i]+v*A)@y.T*(1-h*h))@X
        return u@u-(2*O[:,i]+v*A)@v,2*(u-g)
    best=max(-minimize(score,x,jac=True,method='BFGS',options=dict(gtol=1.e-9)).fun
         for x in (np.zeros(len(I)),X[0]*.3,-X[0]*.3))
    return int(np.ceil(best*1.e6))+extra

def panel(key,i,Y,I,A,val):
    X,k=restricted(key,tuple(I))
    Z=reference(key)[1]
    tab=[]
    for row in X:tab+=pack(row)+[ceilroot(j*U*U)for j in range(1,8)]
    base=[floor(sum(F(w)**2 for w in O[:,a])*U)for a in range(48)]
    tab+=pack(flatten(Z))+pack(O[:,:48].flat)+base+pack(flatten(Y))
    tab+=[1,i,k,floor(val*U)]+list(map(int,A))+[0]
    return ' '.join(map(str,tab))+'\n'

def dropped(key,ids,side,bias,plan=None):
    terms=fixes(key,ids,side,bias) if plan is None else plan['terms']
    Y,gamma=witness(key,side,terms)
    Z=reference(key)[1]
    intervals=[vzero(Y,Z,i)for i in range(49)]
    if bias:
        assert 48 in ids
        check=[48]
    else:check=[int(j)for j in ids if key!='10' or j!=48]
    rows={}
    caps={}
    signs=[]
    for j in check:
        A,B=support(ids[ids!=j])
        total=RAD**2-2*gamma
        for i in range(49):
            mask=A[i]
            I=np.flatnonzero(B[i]).tolist()if i<48 else []
            if not I:
                total+=exact0(intervals[i],i,mask)
                continue
            label=str(i)+'-'+''.join(map(str,map(int,mask)))+'-'+','.join(map(str,I))
            if label not in rows:
                extra=70 if i==31 else 30
                k=suggest(key,i,Y,I,mask,extra) if plan is None else plan['caps'][label]
                v=F(k,10**6)
                rows[label]=(i,panel(key,i,Y,I,mask,v))
                caps[label]=k
            total+=F(caps[label],10**6)
        assert total<0,(key,side,bias,j,float(total))
        signs.append([j,floor(-total*10**9)])
    return dict(terms=terms,caps=caps,slack_nano=signs),rows


def prepare(key,ids,plan=None):
    groups={}
    tasks=[]
    for side in (0,1):
        checked=set()
        for bias in ([False,True]if key=='10' else [False]):
            name=str(side)+'_extra'+str(int(bias))
            rec,data=dropped(key,ids,side,bias,None if plan is None else plan[name])
            groups[name]=rec
            tasks.extend(data.values())
            for j,slack in rec['slack_nano']:
                assert j not in checked and slack>0
                checked.add(j)
        assert checked==set(ids)
    return groups,tasks


def assert_cover(d,alltasks,hdr):
    exe=build_mask(d)
    inp=hdr+'\n'.join(s for i,s in alltasks)
    out=subprocess.run([str(exe)],input=inp,text=True,stdout=subprocess.PIPE,check=True).stdout
    visits=peak=depth=0
    for j,((i,s),line)in enumerate(zip(alltasks,out.splitlines(),strict=True)):
        row,index,k,count,n,loc,lev,gap=list(map(int,line.split()))
        assert (row,index,count)==(j,i,1) and 1<=k<=7 and n>0 and gap>=0
        visits+=n;peak=max(peak,n);depth=max(depth,lev)
    return dict(integer_input=tag(inp),verdict=tag(out),kernel=tag(mask_cpp()),
                visited=visits,largest=peak,max_depth=depth,groups=len(alltasks))


def certificate(plan=None):
    source=json.loads((ROOT/'upper.json').read_bytes())
    results={};tasks=[]
    for key in ('627','10'):
        cfg=source['results'][key]
        x=decode(cfg['patch'])
        ids=np.flatnonzero(x)
        assert ids.tolist()==cfg['positions'] and verify(key,x)['accepted']
        rec,blocks=prepare(key,ids,None if plan is None else plan['results'][key])
        results[key]=rec
        tasks.extend(blocks)
    with tempfile.TemporaryDirectory(dir=ROOT)as d:
        verdict=assert_cover(d,tasks,header(len(tasks)))
    return dict(results=results,cover=verdict,
           files={p:digest(ROOT/p) for p in ('masks.py','upper.json','../e6_exact_min/integer.cpp')})


if __name__=='__main__':
    print(json.dumps(certificate(),indent=2,sort_keys=True))
