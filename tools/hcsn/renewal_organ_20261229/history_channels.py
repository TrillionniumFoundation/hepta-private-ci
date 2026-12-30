"""Construct Q24 pre-observation channels and check a uniform integer error certificate."""
from fractions import Fraction as F
from pathlib import Path
import json, sys
Q=1<<24
def transpose(a):return list(map(list,zip(*a)))
def multiply(a,b):return [[sum(x*y for x,y in zip(row,col))for col in transpose(b)]for row in a]
def scaled(a):return [[F(x,Q)for x in row]for row in a]
def invert(m):
    n=len(m)
    a=[row+[F(i==j)for j in range(n)]for i,row in enumerate(m)]
    for k in range(n):
        i=max(range(k,n),key=lambda j:abs(a[j][k]))
        assert a[i][k]
        a[i],a[k]=a[k],a[i]
        t=a[k][k]
        a[k]=[x/t for x in a[k]]
        for i in range(n):
            if i==k:continue
            r=a[i][k]
            a[i]=[x-r*y for x,y in zip(a[i],a[k])]
    return [row[n:] for row in a]
def err(row):return max(map(abs,row))
def quantmax(a):return max(err(row) for row in a)
def q(z):return (2*z.numerator*Q+z.denominator)//(2*z.denominator)
def rq(a):return [[q(x)for x in r]for r in a]
def roundq(z):return (z+Q//2)//Q
def read(C,p):return [roundq(sum(x*y for x,y in zip(row,p)))for row in C]
def certify(physical,D,T,beliefs,idx):
    assert quantmax(physical)<=Q
    C=physical
    P=multiply(D,C)
    errors=[]
    for i,row in enumerate(P):
        bound=max(abs(Q*T[i][j]-x)for j,x in enumerate(row))
        errors.append(1+(2*bound+sum(map(abs,D[i])))//(2*Q))
    peak=quantmax(D)
    guard=Q*max(sum(map(abs,row))for row in D)+Q//2
    assert guard<2**63
    tests=[]
    for p in beliefs:
        out=read(D,read(C,p))
        target=read(T,p)
        diff=[abs(x-y)for x,y in zip(out,target)]
        assert all(e<=b for e,b in zip(diff,errors))
        tests.append(max(diff))
    return dict(extra=idx,coeff_max=peak,signed32=peak<2**31,accumulator_max=guard,max_ticks=max(errors),per_target=errors,witness_ticks=tests)
def direct_plan(w):
    B=transpose(w['columns_B']);T=transpose(w['columns_T'])
    assert T[:6]==B[1:] and T[9:12]==T[12:15]
    row_indices=[6,7,8,9,10,11,15,16,17]
    C=B+[T[i] for i in row_indices]
    readouts=[C.index(z)for z in T]
    assert [C[i]for i in readouts]==T
    return {'take_rows':row_indices,'readout_indices':readouts,'max_ticks':0}
def compose(w):
    B=transpose(w['columns_B'])
    T=transpose(w['columns_T'])
    assert B[0]==[Q]*33 and len(B)==7 and len(T)==18
    pivots=[28,2,15,20,9,32,23]
    restricted=lambda m:[[row[j]for j in pivots]for row in m]
    base=scaled(B);targets=scaled(T)
    D=multiply(restricted(targets),invert(restricted(base)))
    R=[[x-y for x,y in zip(row,prior)]for row,prior in zip(targets,multiply(D,base))]
    tests=[[Q*int(i==j)for i in range(33)]for j in range(33)]+[w['u'],w['v']]
    stages=[];piv=[]
    while True:
        C=rq(base);E=rq(D)
        stages.append(certify(C,E,T,tests,len(piv)))
        peak=quantmax(R)
        if peak==0:break
        i,j=next((i,j)for i,row in enumerate(R)for j,x in enumerate(row)if abs(x)==peak)
        assert j not in pivots and all(j!=v[1] for v in piv)
        feature=[x/R[i][j]for x in R[i]]
        for k,row in enumerate(R):
            d=row[j];D[k].append(d)
            R[k]=[x-d*y for x,y in zip(row,feature)]
        base.append(feature);piv.append([i,j])
    assert len(piv)==9 and multiply(D,base)==targets
    return dict(Q=Q,base_columns=pivots,pivots=piv,rank_B=7,rank_BT=len(base),channels=C[7:],decoder=E,tests=stages,direct=direct_plan(w))
def witness_lower(w):
    obs=[]
    y=[]
    for p in [w['u'],w['v']]:
        assert sum(p)==Q and min(p)*1650>=Q
        mass=[sum(x*z for x,z in zip(row,p))for row in transpose(w['columns_A'])]
        rem=[a//Q for a in mass]
        order=sorted(range(len(mass)),key=lambda j:(-(mass[j]%Q),j))
        for j in order[:Q-sum(rem)]:rem[j]+=1
        obs.append(rem+read(transpose(w['columns_B']),p))
        y.append(read(transpose(w['columns_T']),p))
    assert obs[0]==obs[1] and len(obs[0])==43
    n=(max(abs(x-y0) for x,y0 in zip(*y))+1)//2
    assert n==69158
    return n
if __name__=='__main__':
    data=json.loads(Path(__file__).with_name('history_observation.json').read_bytes())['fit53']['quantized']
    out=compose(data)
    assert out['tests'][1]['max_ticks']==35185<witness_lower(data) and out['tests'][6]['max_ticks']==16
    assert all(x['signed32'] for x in out['tests'])
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x')as f:json.dump(out,f,separators=(',',':'));f.write('\n')
    print(json.dumps({'rank':out['rank_BT'],'pivots':out['pivots'],'stages':[[x['extra'],x['max_ticks'],x['coeff_max'],max(x['witness_ticks'])]for x in out['tests']]}))
