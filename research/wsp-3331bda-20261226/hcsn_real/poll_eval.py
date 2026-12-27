"""Replay each sealed T4 candidate with the unchanged Rust decoder and isolated recovery."""
from evaluate import *
LOCK='638002bffe1539be3963edaa80db288e65fe8e42f8eb900c8ca4e5eaaec60577'

def main(root):
    assert __debug__
    plan=json.loads(data(root/'train.json',LOCK))
    data(Path('POLL_PROTOCOL.zh.md'),plan['protocol'])
    for key,name in [('code','poll_seal.py'),('worker','poll_job.py'),('builder','poll_build.py')]:
        data(Path(name),plan[key])
    data(SOURCE,RUST)
    y,features=read('validation')
    engine=sha(Path('collect').read_bytes())
    report=dict(binary=engine,rust=RUST,loader=sha(Path('collect.rs').read_bytes()),applied=False,observations=len(y),
             code=sha(Path(__file__).read_bytes()),seal=LOCK,arms={})
    for i,f in enumerate(features):
        with TemporaryDirectory(dir=root) as td:
            def trial(path,filename):
                dest=Path(td)/filename
                a,ms=rust(path,dest)
                assert np.array_equal(a[:,:8],f[:,:8]) and np.array_equal(a[:,18:],f[:,18:])
                return a,ms
            old=parent(i)
            path=Path(td)/'shadow.hcsnq'
            ref={}
            keys=[k for k in sorted(plan['children']) if int(k[0])==i]
            assert len(keys)==18
            for key in keys:
                child=data(root/(key+'.hcsnq'),plan['children'][key]['digest'])
                assert old[:806]==child[:806] and len(old)==len(child)==1526
                path.write_bytes(old)
                try:
                    path.write_bytes(child)
                    assert path.read_bytes()==child
                    a,ms=trial(path,'out_'+key+'.bin')
                    W=np.frombuffer(child,'<f8',offset=806).reshape(9,10)
                    assert abs(f[:,:8]@W[:8]+W[8]-a[:,8:18]).max()<1.e-10
                    current=a[:,8:18].argmax(1)
                    start=key.split('_')[1]
                    if key.endswith('_adam_4096'):ref[start]=current
                    if not '_adam_' in key:assert start in ref
                    before=ref.get(start,current)
                    r=quality(a,y,f[:,8:18])
                    r.update(wall_ms=ms,vs_adam=int(sum(before!=current)),
                      recover_adam=int(sum((current==y)&(before!=y))),
                      lose_adam=int(sum((current!=y)&(before==y))))
                    if start not in ref:
                        for field in ('vs_adam','recover_adam','lose_adam'):r.pop(field)
                    assert path.read_bytes()==child
                finally:
                    path.write_bytes(old)
                    assert path.read_bytes()==old==parent(i)
                b,c=trial(path,'restored_'+key+'.bin')
                assert b.tobytes()==f.tobytes()
                r.update(restore_ms=c,restored=True)
                report['arms'][key]=r
                print(key,r['hits'],r['ce'],r.get('vs_adam'),flush=True)
    assert sha(Path('collect').read_bytes())==engine
    print(dump(root/'evaluation.json',report))
if __name__=='__main__':main(Path(sys.argv[1]))
