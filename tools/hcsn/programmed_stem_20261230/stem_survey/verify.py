"""Independent replay of integer certificates and physical weights, without solving an LP."""
from task import *
import base64,zlib,math
S=1<<24
def matrix(s,dtype,shape):
    return np.frombuffer(zlib.decompress(base64.b64decode(s,validate=True)),dtype).reshape(shape)
def lower(n,eta,X,y,p,c):
    # Explicit Python integers on every witness. NumPy int64 matrix multiplication
    # is used only after a magnitude bound rules out overflow.
    cap=max(map(abs,map(int,p)),default=0)
    assert abs(n)<1000 and cap<10000*S and len(y)<=70
    assert np.max(abs(y))<1000
    assert (int(n)+1000)*(cap*70+S)+cap*eta<2**63
    gain=sum(int(v)*int(k) for v,k in zip(p,y))-eta*cap
    residual=min(map(int,c*S-p@X))
    return gain+int(n)*residual
def check_year(year,entry,targets):
    n=entry['n']
    allw={}
    count=0
    for name,row in entry['arms'].items():
        z=INC[row['queries']]
        b=np.array(row['values'])
        assert not set(HOLD)&set(row['queries'])
        eta=row['eta']
        k=row['order']
        assert [x['order'] for x in row['rejections']]==list(range(1,k or 8))
        for witness in row['rejections']:
            cols=DEG<=witness['order']
            r=lower(n,eta,z[:,cols],b,np.array(witness['weights']),np.zeros(cols.sum(),int))
            assert r==witness['strict_gap_num'] and r>0
        if k is None:continue
        hs=np.array(row['histogram'])
        assert hs.min()>-1e-7 and abs(hs.sum()-n)<1e-6 and not hs[DEG>k].any()
        assert np.abs(z@hs-b).sum()<=eta+1e-6
        if row['integral']:
            rounded=np.rint(hs).astype(int)
            assert np.all(rounded>=0) and rounded.sum()==n and abs(z@rounded-b).sum()<=eta
        witness=matrix(row['duals'],'<i8',(len(HOLD),2,len(b)))
        verified=[]
        for q,(left,right) in zip(HOLD,witness):
            lo=-((-lower(n,eta,z,b,left,INC[q]))//S)
            hi=(-lower(n,eta,z,b,right,-INC[q]))//S
            assert lo<=hi
            verified.append([max(0,lo),min(n,hi)])
            count+=2
        assert verified==row['limits']
        if name!='one_ignored' and targets is not None:
            limits=np.array(verified)
            assert np.all((limits[:,0]<=targets)&(targets<=limits[:,1]))
        allw[name]=matrix(row['weights'],'<f4',(3,M))
    return count,allw
def run(evaluate):
    verify()
    for p,h in json.loads(Path('FREEZE.json').read_bytes()).items():assert digest(Path(p).read_bytes())==h
    decisions=json.loads(Path('DECISIONS.json').read_bytes())
    probes=json.loads(Path('PROBES.json').read_bytes())
    truth=json.loads(Path('TARGETS.json').read_bytes()) if evaluate else {}
    from learn import Physical
    physical=Physical()
    combined=np.zeros((3,M),dtype=np.float32)
    exact=[]
    count=0
    for lane,year in enumerate(YEARS):
        entry=decisions['years'][str(year)]
        valid=truth.get(str(year))
        num,weights=check_year(year,entry,valid)
        count+=num
        assert entry['rollback'] and entry['median_equals_clean']
        for name,w in weights.items():
            row=entry['arms'][name]
            pred=physical.score(w)
            expected=np.array(row['predictions']['physical'])
            assert np.array_equal(np.rint(pred[lane,HOLD]),expected)
            target=np.array(row['histogram'])
            assert abs(physical.decode(w)[lane]-target).max()<.001
        combined+=weights[entry['final']]
        exact.append(physical.score(weights[entry['final']])[lane])
    v=physical.score(combined)
    err=float(abs(v-np.stack(exact)).max())
    assert err<.01
    for i,y in enumerate(YEARS):
        src=decisions['years'][str(y)]
        r=src['arms'][src['final']]
        lim=np.array(r['limits'])
        ok=lim[:,0]==lim[:,1]
        assert np.array_equal(np.rint(v[i,HOLD])[ok],lim[ok,0])
    if evaluate:
        from score import score
        assert pack(score())==Path('RESULTS.json').read_bytes()
    print(dict(verified_integer_bounds=count,max_joint_logit_delta=err,targets_checked=evaluate))
if __name__=='__main__':run('--targets' in sys.argv)
