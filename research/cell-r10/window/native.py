from pathlib import Path
import itertools,tempfile,struct,hashlib,csv,sys,json
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'hia'))
import kernel
from policy import choose,stream
def build(t):
    kernel.kernels.clear()
    q=(0,65535)
    kernel.port('swapgain',dict(high=q,low=q,room=(0,2**31-1)),False,
        lambda c,s,a,l,h,b,r:s(l(c('lt',b,h),c('lt',0,r)),1,0),
        lambda h,b,r:int(h>b and r>0))
    f=kernel.build(t,p)['swapgain']
    def accept(h,b,r):
        bit=f(int(h)+32768,int(b)+32768,int(r))
        assert bit in [0,1]
        return bit
    return accept
def verify(f):
    cases=0
    for n in range(1,6):
        actions=list(itertools.product((0,1),repeat=n))
        for scores in itertools.product((-1,0,1),repeat=n):
            val={a:sum(s*b for s,b in zip(scores,a))for a in actions}
            for b in actions:
                rows=list(zip(scores,b))
                feasible=[(sum(abs(x-y)for x,y in zip(a,b))//2,v-val[b]) for a,v in val.items()if sum(a)==sum(b)]
                for k in range(n//2+1):
                    y,m,g=choose(rows,k,f)
                    assert sum(y)==sum(b) and sum(x!=v for x,v in zip(y,b))==2*m and m<=k
                    assert val[tuple(y)]-val[b]==g==max(v for dist,v in feasible if dist<=k)
                    cases+=1
    return cases
if __name__=='__main__':
    with tempfile.TemporaryDirectory()as tmp:
        f=build(Path(tmp));cases=verify(f)
        rows=[r for r in csv.DictReader((p/'results.csv').open()) if r['seed']=='0']
        total=0
        for r in rows:
            data=list(struct.iter_unpack('<hB b B',(p/(r['model']+'.bin')).read_bytes()))
            y=bytearray();swaps=gross=0
            for out,m,g in stream((x[:2]for x in data),int(r['width']),int(r['divisor']),f):
                y.extend(out);swaps+=m;gross+=g
            assert hashlib.sha256(y).hexdigest()==r['trace']
            assert (swaps,gross)==(int(r['swaps']),int(r['improvement_q10000']))
            total+=len(data)
        print(cases,'small exact optima',len(rows),'native schedules',total,'actions')
