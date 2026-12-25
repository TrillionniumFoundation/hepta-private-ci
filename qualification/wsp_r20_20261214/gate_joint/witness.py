"""Post hoc positive hourly intervention. Independent exact checks at the witnessed point."""
from dual import *
from itertools import product
G=F(15,16)
def exact(v):return F(float(v))
def clip(x):return min(4,max(-4,x))
def weights(spread):
    x,y,z=F(692,1000),F(265,100),F(190)
    a=1/z
    b=[F(0)]*7
    b[3]=a*y
    b[0],b[6]=[(1-a-b[3]+sign*a*x/4)/2 for sign in (-1,1)]
    if spread:
        b[:2]=[b[0]/10,9*b[0]/10]
        b[5:]=[9*b[6]/10,b[6]/10]
        b[2:5]=[3*b[3]/10,4*b[3]/10,3*b[3]/10]
    assert min(b)>=0 and sum(b)+a==1
    return b,a
def exact_path(d,z,b,a):
    ix=d['Y_ix']
    A=np.zeros(360,int)
    margin=F(4)
    for i,p in enumerate(softmax(z,axis=1)):
        s=int(ix[i])
        t=s%4
        r=2-int(np.abs(A[s-t:s]).sum())
        if not r:continue
        v=[exact(u)*G for u in d['V'][t]]
        dx=F(1,10)+exact(d['Y_cost'][i])
        w=list(map(exact,p))
        prob=[a*k/sum(w)+bp for k,bp in zip(w,b)]
        values=[v[r]]+[sum(q*clip(sign*m+v[r-1]-dx) for q,m in zip(prob,(-13,-6,-2,0,2,6,13))) for sign in (1,-1)]
        order=sorted(values,reverse=True)
        margin=min(margin,order[0]-order[1])
        A[s]=(0,1,-1)[values.index(order[0])]
    assert margin>0
    return margin,A
def full(q,s,ys):
    cash=[]
    day=[]
    hour=[]
    for A,pay in zip(q.reshape(3,40),ys.reshape(3,40,3,2)):
        values=[int(a)*exact(p[s[0],0])-exact(p[s[0],1])-s[1] if a else 0 for a,p in zip(A,pay)]
        cash.append(sum(values))
        def fold(r):
            u=F(0)
            for y in reversed(r):u=clip(y+G*u)
            return u
        day.append(fold(values))
        hour.append(sum(fold(values[i:i+4]) for i in range(0,40,4)))
    return cash,day,hour

def check(root):
    d,c,z=setup(root)
    ref=None
    arms={}
    for n in ['parent','source']:
        for tag,spread in [('ends',False),('spread',True)]:
            b,a=weights(spread)
            m,q=exact_path(d,z[n],b,a)
            t,A=tally(c,d,z[n],np.array(b,float),float(a),'counterexample','frozen')
            assert np.array_equal(A,q)
            if ref is None:ref=q[120:]
            assert np.array_equal(q[120:],ref)
            arms[n+'_'+tag]=dict(min_margin=float(m),nll=t['nll'],pair=t['pair'],hits=t['hits'])
    out={}
    for n,i in [('C',0),('F',120)]:
        p=ref[i:i+120]
        ys=d['Y_pay'][i+120:i+240]
        table=[full(p,s,ys) for s in product(range(3),(0,F(1,10),F(1,4),F(1,2)))]
        passes={}
        for j,key in [(1,'day'),(2,'hour')]:
            valid=lambda y:sum(y)>0
            deleted=lambda y:sum(y)-max(y)>0
            passes[key]=sum(valid(v[0]) and valid(v[j]) for v in table)
            passes[key+'_del']=sum(deleted(v[0]) and deleted(v[j]) for v in table)
        assert passes['hour']==12 and passes['day']<12 and passes['hour_del']<12
        out[n]=dict(call=int((p>0).sum()),put=int((p<0).sum()),passes=passes,
                    nominal=[float(sum(y)) for y in table[5]],
                    minima=[float(min(sum(v[j]) for v in table)) for j in range(3)])
    return dict(post_hoc=True,point=['173/250','53/20','190'],arms=arms,
                order=['cash','day','hour'],phases=out)
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(check(Path(sys.argv[1])),indent=1,allow_nan=False))
