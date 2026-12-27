"""Use the fixed second seal and the same Rust loader as the original study."""
from evaluate import *
NEW='1c9217aed62aaa08e2cdc043d9479123a3e36f30f2158b82afd3f4822c1053a5'

def main(root):
    assert __debug__
    first=json.loads(data(Path('first/train.json'),SEAL))
    plan=json.loads(data(root/'train.json',NEW))
    data(Path('CE_PROTOCOL.zh.md'),plan['protocol'])
    for key,name in [('code','second_fit.py'),('fit','fit.py')]:data(Path(name),plan[key])
    data(SOURCE,RUST)
    y,features=read('validation')
    engine=sha(Path('collect').read_bytes())
    report=dict(binary=engine,rust=RUST,loader=sha(Path('collect.rs').read_bytes()),applied=False,observations=len(y),
             code=sha(Path(__file__).read_bytes()),fit=NEW,reference=SEAL,arms={})
    for i,f in enumerate(features):
        old=parent(i)
        with TemporaryDirectory(dir=root) as td:
            def trial(path,filename):
                dest=Path(td)/filename
                a,ms=rust(path,dest)
                assert np.array_equal(a[:,:8],f[:,:8]) and np.array_equal(a[:,18:],f[:,18:])
                return a,ms
            path=Path(td)/'shadow.hcsnq'
            before=None
            for arm in ('ce_adam4096','onehot_closed','diagonal','lda','newton'):
                key=str(i)+'_'+arm
                folder,z=(Path('first'),first) if key in first['arms'] else (root,plan)
                child=data(folder/(key+'.hcsnq'),z['arms'][key]['digest'])
                assert old[:806]==child[:806] and len(old)==len(child)==1526
                path.write_bytes(old)
                try:
                    path.write_bytes(child)
                    assert path.read_bytes()==child
                    a,ms=trial(path,'out_'+key+'.bin')
                    W=np.frombuffer(child,'<f8',offset=806).reshape(9,10)
                    assert abs(f[:,:8]@W[:8]+W[8]-a[:,8:18]).max()<1.e-10
                    current=a[:,8:18].argmax(1)
                    if before is None:before=current
                    r=quality(a,y,f[:,8:18])
                    r.update(wall_ms=ms,vs_adam=int(sum(before!=current)),
                      recover_adam=int(sum((current==y)&(before!=y))),
                      lose_adam=int(sum((current!=y)&(before==y))))
                    assert path.read_bytes()==child
                finally:
                    path.write_bytes(old)
                    assert path.read_bytes()==old==parent(i)
                b,c=trial(path,'restored_'+key+'.bin')
                assert b.tobytes()==f.tobytes()
                r.update(restore_ms=c,restored=True)
                report['arms'][key]=r
                print(key,r['hits'],r['ce'],r['vs_adam'],flush=True)
    assert sha(Path('collect').read_bytes())==engine
    print(dump(root/'evaluation.json',report))
if __name__=='__main__':main(Path(sys.argv[1]))
