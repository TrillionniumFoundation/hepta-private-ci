"""Recheck receipts and independent frozen vectors without claiming to rerun Rust."""
from run_dense import ROOT,H,sha,require,json,EXPECTED,PARENT,ATTACH,CLOCK,DENSE,BIND
from run import TESTS
from pathlib import Path
import tempfile,math,hashlib,shutil
from run_dense import attach


def verify():
    reg=H/'causal_integration_20261229/causal_registered.rs'
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)
        shutil.copyfile(reg,target/reg.name)
        attach(target)
        require((target/reg.name).read_bytes()==reg.read_bytes()+ATTACH,'installation')
    require(sha(reg)==PARENT and all(sha(ROOT/f)==v for f,v in EXPECTED.items()),'inputs')
    previous=json.loads((H/'causal_native_20261229/TESTS.json').read_bytes())
    current=json.loads((ROOT/'RESULTS.json').read_bytes())
    records=current['records']
    require(dict(previous,records=records)==current,'source')
    names=TESTS[:2]+[CLOCK]
    for k,n,z,tests in [('dense',1,348,[DENSE]),('clock',1,349,[CLOCK]),('clock_suite',350,0,names)]:
        r=records[k]
        require(r['tests']==['test '+t+' ... ok' for t in tests] and r['result'].startswith(
            f'test result: ok. {n} passed; 0 failed; 0 ignored; 0 measured; {z} filtered out;'),'summary')
    require(records['clock_suite']['files']==dict(previous['records']['timed_suite']['files'],
            **{'causal_reopen.rs':BIND}),'clock source set')
    specs=json.loads((ROOT/'vectors.json').read_bytes())
    errors=[]
    total=0
    for label,s,line in zip(['0.1B','0.5B','1B'],specs['models'],records['dense']['lines'],strict=True):
        tag,size,done,recovered,err,temporal,edit=line.split()
        require((tag,size,done,recovered)==('DENSE',label,'4','2') and size==s['size'],'counts')
        err,temporal,edit=map(float,(err,temporal,edit))
        require(0<=err<2e-4 and .01<temporal<2 and .01<edit<2,'effect')
        m=json.loads((H/'causal_stem_20261229/results'/size/'manifest.json').read_bytes())
        require(s['base']==m['sha256'] and s['size_bytes']==m['bytes'] and
            s['tensors']==[[name,count,h] for name,shape,count,h in m['tensors']],'model')
        require(len(s['targets'])==len(s['reset'])==len(s['unchanged'])==len(s['events'])==4,'events')
        for x,y in zip(s['events'],s['targets'],strict=True):
            require(len(x)==32 and len(y)==28 and max(map(abs,x))<=2**24 and
                    all(math.isfinite(v) and abs(v)<=8 for v in y),'domain')
        t=max(abs(x-y) for a,b in zip(s['targets'][:2],s['reset'][:2]) for x,y in zip(a,b))
        e=max(abs(a[8]-b[8]) for a,b in zip(s['targets'][2:],s['unchanged'][2:]))
        require(max(abs(t-temporal),abs(e-edit))<=err+1e-9,'effect outside measured error')
        errors.append(err)
        total+=m['bytes']
    require(specs['reference']['pairs']==1466368 and total==6404792656,'size')
    return dict(reran_rust=False,bytes=total,commits=12,recovered=6,scores=336,
            maximum_error=max(errors),clock_suite=350,actions=0)


if __name__=='__main__':print(json.dumps(verify()))
