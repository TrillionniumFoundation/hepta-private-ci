"""Real quartet necessary conditions, native and independent Python big integers."""
from native import make_rows,Frozen,WorldBank,Path,sys,sha,bind,np,math,itertools,time,dump
from columns import costs
sys.path.insert(0,str(Path('quad_plan').resolve()))
from quad import Engine
LIB='48c8386c76bd2aefb34ddbdbb6400f1d3dc35d7a6fc847168b2d0ce035f682a7'
PINS={"quad.py":"114c2fba62de3115d99010bfdf3705fe54b9bfb82f8c973f8db1aeb1b07ce9d5","quadbuild.py":"0e80c60ea4f38d7ddbce3853cf118906f2c85e302073a45c17ec170ddaf8032e","quademit.py":"a4b6954e4cb71ae18edda071e64f5c96d290d713ce1a1ac7eb646515541f0e55","sources.json":"b64ec02f52d561aabbcebe99032ae811546dc03124211b8ef23fad51e4b1e06f","hia.json":"986c28f3af78be45b1ab53e75738943ad73e7cb9beda1bd078a49a4ed235d63f","quad.hia":"9280d7a8058dc74a7ed98b4ae98b9613417223ecee9a6002bfb7466a092d8881"}
def initialize(f,w,root):
    for n,h in PINS.items():bind(Path('quad_plan')/n,h)
    e=Engine(expected_binary=LIB)
    rows=list(make_rows(f,w,root))
    assert len(rows)==211
    return e,rows
def independent(rows):
    # Integer combinations in lexicographic order, no native rank/unrank.
    total=math.comb(101,4)
    mask=bytearray((total+7)//8)
    hits={}
    counters=[0]*len(rows)
    for pos,(i,j,k,l) in enumerate(itertools.combinations(range(101),4)):
        for ix,(q,r) in enumerate(rows):
            if q[i]+q[j]+q[k]+q[l]<r:
                counters[ix]+=1
                break
        else:
            mask[pos>>3]|=1<<(pos&7)
            hits[i,j,k,l]=pos
    assert pos+1==total
    return mask,hits,counters
def main(b,root):
    f=Frozen(b)
    w=WorldBank(f)
    start=time.process_time()
    e,rows=initialize(f,w,root)
    prep=time.process_time()-start
    data=[]
    for mode in ('guided','natural','extend'):
        t=time.process_time()
        if mode=='extend':
            init=e.prepare(rows[:155])
            before=init.certify()
            p=init.extend(rows[155:])
        else:p=e.prepare(rows,order=mode,dominance=mode=='guided')
        first=p.first()
        first_cpu=time.process_time()-t
        note,mask=p.enumerate()
        dt=time.process_time()-t
        if mode=='extend':assert before==init.certify()
        if mode=='guided':ref=mask
        assert mask==ref and first and list(first)==note.pop('example')
        note.update(mode=mode,cpu_s=dt,first_s=first_cpu)
        print(mode,note['remaining'],note['mask_sha256'],dt,flush=True)
        data.append(note)
    start=time.process_time()
    confirmed,hits,counters=independent(rows)
    elapsed=time.process_time()-start
    assert confirmed==ref and len(hits)==note['remaining'] and first==min(hits)
    assert list(hits)==list(p.survivors())
    with np.load(root/'sol.npz',allow_pickle=False) as z:
        assert tuple(map(int,z['S'])) in hits
    total=math.comb(101,4)
    assert total==sum(counters)+len(hits)
    hist={n:total-sum(counters[:n]) for n in [1,8,35,100,154,155,200,211]}
    out=dict(total=total,survivors=len(hits),prefix=hist,prep_s=prep,engine=data,
        python_s=elapsed,scan_retained=True,active=False,lib=LIB,source=sha(Path(__file__).read_bytes()))
    print(dump(Path('quartet.json'),out),hist,elapsed)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
