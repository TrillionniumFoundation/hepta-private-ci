"""Validate every integer triple by native HIA, plus partial-mask negative controls."""
from exact import *
import time
LIB='35870c69327805f869a3543a8f3c6482b6303f0c969cd52b90465e93ec18a6a7'
DIR=Path('triple_cover')
PINS={"cover.py":"3fb29c5ce6b700f16f5c8403a88a139f69bed5d25a79e2e88ee60ddba5a29417","build.py":"716515ad5c7ac7001b6e800f760c95f10590275abc86e80b754c563f8b7d6b0f","emit.py":"4a69741a4a1e6118721008387101fba280f3c6e1e25b0cc3ca427a673a71a2d1","hia.json":"32c76e3d01ead75fc186b7e54d2acf893d45b96739da3ff0c4ede6e71bc9bd1c"}
def make_rows(f,w,root):
    b,A,r,t,loc,mask,new=costs(f)
    assert all(w.kept[i] for i,c in loc)
    raw=bind(root/'cuts.bin','357ba05440c01d7c78e9cca80d346e424df3cd59c44a565738b2660a7dbcf468')
    z=np.frombuffer(raw,dtype='<f8').reshape(-1,len(r))
    assert (z>=0).all() and np.isfinite(z).all()
    assert len(new)==101 and len(mask)==46
    for d in z:
        left={int(i):round(float(d[i])*2**54) for i in np.flatnonzero(d>0)}
        test=exact_upper(f,left,mask.tolist(),loc,F(1,2**36))
        if test is not None:
            rr,q=test
            yield [q[i] for i in new],rr
def main(b,root):
    f=Frozen(b)
    w=WorldBank(f)
    for n,p in PINS.items():bind(DIR/n,p)
    bind(DIR/'triples.so',LIB)
    sys.path.insert(0,str(DIR.resolve()))
    from cover import Engine
    e=Engine(expected_binary=LIB)
    clock=time.process_time_ns
    n=math.comb(101,3)
    t=clock()
    rows=list(make_rows(f,w,root))
    prep=(clock()-t)/1e6
    table=[]
    live=list(itertools.combinations(range(101),3))
    bitmap=bytearray(n)
    start=0
    elapsed=0
    for end in sorted(set([1,8,35,100,154,155,len(rows)])):
        if end>len(rows):continue
        t=clock()
        for q,r in rows[start:end]:
            live=[(i,j,k) for i,j,k in live if q[i]+q[j]+q[k]>=r]
        elapsed+=(clock()-t)/1e6
        expected=bytearray([1])*n
        for i,j,k in live:
            offset=n-math.comb(101-i,3)+math.comb(100-i,2)-math.comb(101-j,2)+k-j-1
            expected[offset]=0
        start=end
        t=clock()
        rec,got=e.enumerate(rows[:end])
        rec['native_ms']=(clock()-t)/1e6
        assert got==expected and rec['remaining']==len(live)
        rec.pop('example')
        rec['python_incremental_ms']=elapsed
        table.append(rec)
        print(end,len(live),rec['native_ms'],flush=True)
    assert table[-1]['complete'] and not table[0]['complete']
    assert all(sha((DIR/n).read_bytes())==p for n,p in PINS.items())
    result=dict(lib=LIB,prefix=table,host_prepare_ms=prep,code=sha(Path(__file__).read_bytes()),
        bit_max=max(z.bit_length() for q,r in rows for z in q+[r]),active=False)
    print(dump(Path('native.json'),result))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
