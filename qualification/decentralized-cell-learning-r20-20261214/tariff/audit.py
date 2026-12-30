"""Standard-library independent check of the menus, charges and attainable count equations."""
import csv,hashlib,itertools,json
from fractions import Fraction as Q
from pathlib import Path
from envelope import run as envelope
from prices import run_prices
from stability import run_stability
from dominance import derive
D=Path(__file__).resolve().parent
V=D.parent/'views'
if not V.exists():V=D.parent/'cand_views20'
P=(0,1,2,5,10,20)
A=('wsp','words_now','words','average_now','average','joint_now','joint')
C=(318,513,1025,831,1343,830,1342)
R=(318,513,1025,959,1471,958,1470)
G=(318,959,1471,959,1471,1276,1788)
L=(318,831,1343,831,1343,1148,1660)
U=51200
KEYS=('n','hit','false_fire','net','units','paid_numerator')+A
ROUTES=('route','independent','no_history','muted','local_route')

def read(name):
    with (D/name).open()as f:
        return [{k:(v if k in ('domain','method')else int(v))for k,v in r.items()}for r in csv.DictReader(f)]

def require_totals(row,parts):
    assert all(row[k]==sum(q[k]for q in parts)for k in KEYS)

def cost(name):
    if name in ROUTES:return L if name=='local_route'else G
    return C if name=='local_fixed'or name.startswith('central_')else R

def validate_row(r):
    n=r['n'];q=cost(r['method']);p=r['price']
    assert n==sum(r[k]for k in A) and all(0<=r[k]<=n for k in A)
    assert r['units']==sum(r[k]*v for k,v in zip(A,q))
    assert r['net']==r['hit']-r['false_fire'] and 0<=r['hit']+r['false_fire']<=n
    assert r['paid_numerator']==U*r['net']-p*r['units']
    label=r['method'].removeprefix('raw_').removeprefix('central_')
    if label in A:assert r[label]==n

def chosen(scores,price,charge,allow=range(7)):
    return max(allow,key=lambda k:(scores[k]-Q(price*charge[k],U),-charge[k],-k))

def table(rec,price,name):
    n=sum(v['n']for v in rec['cells'])
    mass=[sum(v['sums'][k]for v in rec['cells'])for k in range(7)]
    avg=[Q(z,n)for z in mass]
    allow=dict(no_history=(0,1,3,5),independent=tuple(range(5))).get(name,range(7))
    if name in ('fixed','local_fixed'):
        return chosen(avg,price,cost(name))
    out=[]
    for cell in rec['cells']:
        mean=[(x+64*a)/(64+cell['n'])for x,a in zip(cell['sums'],avg)]
        rate=max(512*(mean[k]-mean[0])/(G[k]-G[0])for k in range(1,7))
        assert str(rate)==cell['break_even']
        k=chosen(mean,price,cost(name),allow)
        if name=='route':assert (k==0)==(Q(price,100)>=rate)
        out.append(k)
    return out

def solve(equations,n):
    # Exact reduced-row form. Return a basic solution with all free coordinates zero.
    z=[[Q(x)for x in r]for r in equations]
    i=0;piv=[]
    for col in range(n):
        j=next((k for k in range(i,len(z))if z[k][col]),None)
        if j is None:continue
        z[i],z[j]=z[j],z[i]
        z[i]=[x/z[i][col]for x in z[i]]
        for k in range(len(z)):
            if k!=i and z[k][col]:
                z[k]=[x-y*z[k][col]for x,y in zip(z[k],z[i])]
        piv.append(col);i+=1
    if any(r[-1]for r in z[i:]):return None,i
    x=[Q(0)]*n
    for j,k in enumerate(piv):x[k]=z[j][-1]
    return x,i

def counts(equations):
    # Any feasible nonnegative system has a basic feasible solution.
    x,rank=solve(equations,8)
    assert x is not None
    if min(x)>=0:return x
    for cols in itertools.combinations(range(8),rank):
        part=[[e[k]for k in cols]+[e[-1]]for e in equations]
        y,n=solve(part,rank)
        if y is not None and min(y)>=0:
            x=[Q(0)]*8
            for k,z in zip(cols,y):x[k]=z
            return x
    raise AssertionError('no consistent nonnegative cell counts')

def validate():
    meta=json.loads((D/'training.json').read_bytes())
    assert meta['arms']==list(A)
    for name,v in meta['pins'].items():assert hashlib.sha256((D/name).read_bytes()).hexdigest()==v
    totals=read('totals.csv');folds=read('folds.csv');bounds=read('bounds.csv')
    for r in totals+folds:validate_row(r)
    records={(r['price'],r['method'],r['domain']):r for r in totals}
    parts={(r['fold'],r['price'],r['method']):r for r in folds}
    assert len(records)==len(totals)==200 and len(parts)==len(folds)==800
    upper={(r['fold'],r['price']):r for r in bounds}
    assert len(upper)==len(bounds)==120 and len(meta['calibration'])==20
    for (p,k,s),r in records.items():
        if s!='all':continue
        if p==2:
            require_totals(r,[records[p,k,d]for d in ('airline','retail')])
        if p==2 or k in ('route','fixed','local_fixed'):
            require_totals(r,[parts[f,p,k]for f in range(20)])
        if k.startswith('central_'):
            other=records[p,k[8:],'all']
            assert all(r[q]==other[q]for q in ('hit','false_fire','net')+A)
    prior=json.loads((V/'words.json').read_bytes())
    for k in A:
        for p in P:
            row=records[p,'raw_'+k,'all']
            assert all(row[q]==prior['metrics']['all'][k][q]for q in ('hit','false_fire','net'))
    integer_witnesses=0
    for f,record in enumerate(meta['calibration']):
        assert f==record['fold'] and len(record['cells'])==8 and len(record['inner'])==3
        assert sum(x['n']for x in record['cells'])==sum(x['val']for x in record['inner'])
        assert all(abs(u)<=100 or abs(u)==100000 for u in record['threshold_cent'])
        assert all(abs(x)<=r['n']for r in record['cells']for x in r['sums'])
        equations=[]
        for p in P:
            q=upper[f,p];r=parts[f,p,'route']
            assert r['paid_numerator']<=q['route_upper']
            assert parts[f,p,'local_fixed']['paid_numerator']<=q['local_constant_upper']
            for name in ('fixed','local_fixed'):
                key=A[table(record,p,name)]
                assert parts[f,p,name][key]==r['n']
            for name in (ROUTES if p==2 else ('route',)):
                plan=table(record,p,name)
                for k in range(7):
                    equations.append([int(i==k)for i in plan]+[parts[f,p,name][A[k]]])
        x=counts(equations)
        assert all(sum(a*b for a,b in zip(x,e[:-1]))==e[-1]for e in equations)
        integer_witnesses+=int(all(u.denominator==1 for u in x))
    paired=json.loads((D/'paired.json').read_bytes())['comparisons']
    r=records[2,'route','all']
    for k,z in paired.items():
        b=records[2,k,'all']
        assert z['paid_delta_numerator']==r['paid_numerator']-b['paid_numerator']
        assert z['hit_delta']==r['hit']-b['hit'] and z['net_delta']==r['net']-b['net']
    assert envelope()==(D/'envelope.json').read_bytes()
    assert run_prices()==(D/'prices.json').read_bytes()
    assert run_stability()==(D/'stability.json').read_bytes()
    assert derive()==(D/'dominance.csv').read_bytes()
    print('Validated',len(records),'totals,',len(parts),'fold rows,',len(bounds),'oracle rows and',
          integer_witnesses,'folds with nonnegative integer menu-count witnesses.')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    validate()
