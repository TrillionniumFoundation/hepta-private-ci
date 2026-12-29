"""A controlled score intervention on the standalone 0.1B CPU process, without Agentd."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,subprocess,json
from horizon import HERE,sha,score
from switch import construct,restore_required
from dual import LIB

def test(repo,assets,lib):
    if not __debug__:raise ValueError('assertions required')
    assert sha(lib.read_bytes())==LIB
    source,ids=construct(repo,assets,'0.1B')
    cases=json.loads((HERE/'0.1B.json').read_bytes())['rows']
    a,b,c=[r['prompt'] for r in cases]
    first,second,third=[r['record'] for r in cases]
    observed=json.loads((HERE/'SERIES.json').read_bytes())['rows']
    s,t,u=[sum(row['bits']) for row in observed]
    def point(text):return json.loads(text)['scores_q24'][8]
    def alt(text):return json.loads(text)['alternate_q24']
    def ack(i,result):return 'ACK '+str(i)*64+' '+str(result)
    start=[a,ack(1,score(point(first),s)),b]
    results=[]
    negative=[]
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'model.py').write_bytes(source)
        env=dict(HOME=tmp,TMPDIR=tmp,HIA_LOCAL_ARTIFACT=str(lib.resolve()),
                 OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
        def run(lines):
            return subprocess.run([sys.executable,'-I','-B','model.py'],cwd=tmp,env=env,
                input='\n'.join(lines)+'\n',capture_output=True,text=True,timeout=180)
        prefix=['READY',first,'ADVANCED',second]
        log=root/'numerical.json'
        value=score(point(second),t)
        for name,tail in [
            ('skipped_confirmation',[c]),('missing_confirmation',[]),
            ('repeated_digest',[ack(1,value),c]),('altered_score',[ack(2,value+1),c])]:
            r=run(start+tail)
            assert r.returncode>0 and r.stdout.splitlines()==prefix and not log.exists()
            negative.append(name)
        for count in (0,t):
            effective=score(point(second),count)
            parent=score(alt(second),count)
            restore=restore_required(effective,parent)
            assert restore==(count==t)
            expected=point(third) if restore else alt(third)
            r=run(start+[ack(2,effective),c,ack(3,score(expected,u)),'CLOSE'])
            assert r.returncode==0 and not r.stderr,r.stderr
            lines=r.stdout.splitlines()
            assert lines[:5]==prefix+['ADVANCED'] and lines[6:]==['ADVANCED','DONE']
            view=json.loads(lines[5])
            assert (lines[5]==third)==restore
            keep=json.loads(first if restore else second)
            assert view['weights']==keep['weights'] and view['heads']==keep['heads']
            assert point(lines[5])==expected and view['generation']==3
            base=json.loads(third)
            for key in ('state','hidden','before','prediction_q24'):assert base[key]==view[key]
            assert all(base['scores_q24'][j]==view['scores_q24'][j] for j in range(28) if j!=8)
            data=json.loads(log.read_bytes())
            log.unlink()
            event='2'*64
            assert data['restored']==restore
            assert data['trigger']==dict(event=event,parent_utility_q32=parent,
                    sealed_heads=keep['heads'],sealed_weights=keep['weights'])
            results.append(dict(count=count,event_score_q32=effective,baseline_q32=parent,restore=restore,
                                target=keep['weights'],third_prediction_q24=expected,third_response=sha(lines[5].encode())))
    for boundary in (0,1,1<<31,1<<32):assert not restore_required(boundary,boundary)
    return dict(size='0.1B',worker=sha(source),synthetic_acknowledgements=True,host=False,
                switched=results,confirmation_rejections=negative,scalar_ties_retained=4)

if __name__=='__main__':
    print(json.dumps(test(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
