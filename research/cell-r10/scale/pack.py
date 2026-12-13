"""Construct exact HIA machine code and compact readout inputs in a disposable directory."""
import os,sys,json,hashlib,tempfile,shutil,subprocess,csv,struct,time
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
HERE=Path(__file__).resolve().parent
X=HERE.parent/'transfer'
sys.path.insert(0,str(X))
import native,learn,numpy as np
clock=time.perf_counter_ns
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()

def pack_model(m,border):
    # The exact native.make layout, with no dependence on sklearn during replay.
    nodes=[];params=[];roots=[]
    for (est,) in m._predictors:
        base=len(nodes);roots.append(base)
        for v in est.nodes:
            assert not v['is_categorical']
            if v['is_leaf']:
                nodes.append((-1,0,0));params.append(v['value'])
            else:
                nodes.append((v['feature_idx'],v['left']+base,v['right']+base))
                params.append(v['num_threshold'])
    return (struct.pack('<iiqd',len(roots),len(nodes),border,float(m._baseline_prediction[0,0]))+
            np.asarray(nodes,dtype='<i8').tobytes()+np.asarray(params,dtype='<f8').tobytes()+
            np.asarray(roots,dtype='<i8').tobytes())
def prepare(t,d):
    assert sys.byteorder=='little' and __debug__
    for row in (HERE/'inputs.sha256').read_text().splitlines():
        h,file=row.split()
        assert sha(HERE/file)==h,file
    files={}
    def save(name,payload):
        path=t/name
        path.write_bytes(payload)
        files[name]=dict(sha=sha(path),bytes=len(payload))
    timing={}
    # native.build normally writes source metadata in the transfer directory. Redirect all outputs.
    build=t/'compiled';build.mkdir()
    native.p=build
    shutil.copyfile(X/'walk.c',build/'walk.c')
    tick=clock()
    h,funcs=native.build(build)
    timing['compile_and_validate_ns']=clock()-tick
    for key in ('buy','compareedge'):
        assert sha(build/(key+'.hepta'))==sha(X/(key+'.hepta'))
        assert sha(build/(key+'.so'))==json.loads((X/'native.json').read_text())[key]['native']
    for key in ('buy','compareedge','walk'):
        save(key+'.so',(build/(key+'.so')).read_bytes())
    # Build the exact R9 handoff tool without writing to a checked-in directory.
    ref=t/'ownercode';ref.mkdir()
    for key in ['compile.py','requests.json']:
        shutil.copyfile(HERE/'ref9'/key,ref/key)
    tick=clock()
    subprocess.run([sys.executable,'-B','compile.py'],cwd=ref,env={**os.environ,'PYTHONPATH':str(HERE.parent/'hia')},stdout=subprocess.DEVNULL,check=True)
    timing['r9_compile_and_validate_ns']=clock()-tick
    save('score.so',(ref/'build/score.so').read_bytes())
    assert files['score.so']['sha']=='ab037a97cc7c3063b78eb204fe2e5d4a70dc99401e2f42005a13ec317d465d13'
    task={}
    for key in ('wiki','ins'):
        tick=clock()
        m,_,border,_=learn.train(d,key)
        timing[key+'_fit_ns']=clock()-tick
        pack=pack_model(m,border)
        save(key+'.tree',pack)
        test=learn.get(d,key+'test')
        overlap=set(learn.get(d,key+'train')['h'])
        predict=native.make(h,funcs,m)
        logits=predict(test['docs'])
        error=float(np.max(np.abs(logits-m.decision_function(test['docs']))))
        assert error<1e-10
        req=[];expected=[];purchases=hits=0
        audit=list(csv.DictReader((X/(key+'test-utility.csv')).read_text().splitlines()))
        for j,start in enumerate(learn.index(test)):
            if test['h'][j] in overlap:continue
            n=int(test['n'][j]);gap=int(test['x'][j,0])
            assert 1<=n<=32 and 0<=gap<=1000001
            docs=test['docs'][start:start+n].astype('<f8')
            assert np.isfinite(docs).all()
            req.append(struct.pack('<ii',gap,n)+docs.tobytes())
            paid=funcs['buy'](gap,border+1)
            assert paid==int(gap<=border)
            answer=int(np.argmax(logits[start:start+n]))if paid else 0
            ok=int(test['y'][start+answer])
            assert ok*50-paid==int(audit[len(expected)]['newfit'])
            expected.append(bytes([answer,paid,ok]))
            hits+=ok;purchases+=paid
        assert len(req)==len(audit)
        save(key+'.rows',b''.join(req));save(key+'.truth',b''.join(expected))
        task[key]=dict(n=len(req),hits=hits,paid=purchases,gap=border,error=error,
                    bytes_model=len(pack),response_sha=hashlib.sha256(b''.join(v[:2]for v in expected)).hexdigest(),
                    training_file=sha(d/(key+'train.npz')),test_file=sha(d/(key+'test.npz')))
    body=dict(timing=timing,files=files,tasks=task)
    (t/'build.json').write_text(json.dumps(body,indent=2,sort_keys=True)+'\n')
    print(task,timing)
if __name__=='__main__':
    prepare(*[Path(a).resolve()for a in sys.argv[1:3]])
