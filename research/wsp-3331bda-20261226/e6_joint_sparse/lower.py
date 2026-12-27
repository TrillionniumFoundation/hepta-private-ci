"""Global total support lower certificates with full real increments."""
from checker import *
from masks import witness
from math import comb

# Repair-logit cells. The leftmost cell also contains all negative values.
CELLS={'627':[(0,15),(15,20),(20,25),(25,50),(50,None)],
       '10':[(0,25),(25,50),(50,None)]}


def plane(key,limits,params):
    # Use the same three admissible score contracts as the restricted certificate.
    low,high=limits
    m=params['multipliers']
    assert all(isinstance(v,int) and v>=0 for v in m) and len(m)==8
    refs=[18,0,8.8,5.1,0,0,26,46]
    terms=[[t,r,v,round(u*10**5)]for t,r,v,u in zip([0,1,2,3,5,6,7,8],
            [5,0,1,3,0,0,3,2],m,refs,strict=True)]
    Y,gamma=witness(key,0,terms)
    a=F(low,100)
    wa=tanh_bounds(a/2)[0]
    if high is not None:
        b=F(high,100)
        slope=(tanh_bounds(b/2)[0]-wa)/(b-a)
        assert slope>0
    else:slope=F()
    # Replace the reference chord through zero by the new lower chord.
    Y[0][3]=-Y[0][2]*slope
    gamma+=Y[0][2]*(wa-a*slope)
    assert len(params['caps'])==48 and all(isinstance(v,int) for v in params['caps'])
    l=F(params['price'])
    assert 0<l<1
    seed,zero=baseline(Y,reference(key)[1],l)
    beta=[max(F(k,10**6),z) for k,z in zip(params['caps'],zero[:48],strict=True)]
    offset=RAD**2-2*gamma+sum(v for u,v in seed)-sum(F(w)**2 for w in O.flat)+sum(beta)+zero[-1]
    price_bounds={}
    for label,e in [('grid17',F(1525,10**8)),('grid18',F(2288,10**8)),('real',F(305,10**7))]:
        assert e+F(56,10**12)<F(1,2**15)-(F(2,2**int(label[-2:]))if label!='real'else 0)
        extra=sum(m)*F(1,10**7)*(e-F(15,10**6))
        answer=-(offset-2*extra)/l
        k=ceil(answer)
        price_bounds[label]=dict(bound=float(answer),minimum=k,
                    negative_slack_nano=floor(l*(answer-(k-1))*10**9))
    return Y,l,beta,price_bounds


def execute(exe,hdr,key,mode,params,limits,report=False):
    Y,l,beta,price_bounds=plane(key,limits,params)
    if report:print(key,limits,mode,[v['bound'] for v in price_bounds.values()],file=sys.stderr,flush=True)
    body,planned=content(key,Y,l,3,beta,mode)
    line=hdr+body
    result=subprocess.run([str(exe)],input=line,text=True,stdout=subprocess.PIPE,check=True).stdout
    boxes=depth=peak=support_count=0
    counts=[]
    for row,(i,k,ids,v)in zip(result.splitlines(),planned,strict=True):
        group,neuron,degree,n,b,total,d,g=map(int,row.split())
        assert (group,neuron,degree)==(0,i,k)
        assert n==(1 if mode else sum(comb(len(ids),j)for j in range(k+1)))
        assert b>=n>0 and total>0 and g>=0
        depth=max(depth,d);boxes+=b;peak=max(peak,total);support_count+=n
        if mode:counts.append(b)
    verdict=dict(cover=support_count,boxes=boxes,deepest=depth,largest=peak,
                 input=tag(line),output=tag(result))
    if mode:verdict['per_unit']=counts
    if report:print('verified',boxes,peak,depth,file=sys.stderr,flush=True)
    return price_bounds,verdict


def certificate(proposals,report=False):
    out={}
    with tempfile.TemporaryDirectory(dir=ROOT) as d:
        exe=build(d)
        hdr=header(1)
        for key,cells in CELLS.items():
            table=[]
            assert cells[0][0]==0 and cells[-1][1]is None
            assert all(a[1]==b[0] for a,b in zip(cells,cells[1:]))
            for limits,params in zip(cells,proposals[key],strict=True):
                price_bounds,small=execute(exe,hdr,key,False,params,limits,report)
                _,large=execute(exe,hdr,key,True,params,limits,report)
                table.append(dict(cell=list(limits),bounds=price_bounds,small=small,dense=large))
            out[key]=dict(table=table,minimum={t:min(v['bounds'][t]['minimum'] for v in table)
                                    for t in ('grid17','grid18','real')})
    return dict(results=out,kernel=tag(kernel()),
            files={p:digest(ROOT/p) for p in ('lower.py','masks.py','checker.py','planes.cpp','prices.json',
               '../e6_exact_min/cardinality.py','../e6_exact_min/integer.cpp',
               '../e6_exact_min/source.py','../e6_exact_min/prepare.py')})


if __name__=='__main__':
    params=json.loads((ROOT/'prices.json').read_bytes())
    print(json.dumps(certificate(params,True),indent=2,sort_keys=True))
