"""Exercise five hypothetical terminal scores on the unchanged 0.1B worker, no host."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess,sys,json
from model import construct
from score import score
from series import canonical,HERE,sha
from dual import LIB

def check(repo,assets,so):
    if not __debug__:raise ValueError('assertions required')
    assert sha(so.read_bytes())==LIB
    source,ids=construct(repo,assets,'0.1B')
    ref=json.loads((HERE/'0.1B.json').read_bytes())
    labels=json.loads((HERE/'SERIES.json').read_bytes())['rows']
    a,b=ref['rows']
    x,y=map(lambda r:json.loads(r['record']),ref['rows'])
    assert all(r[k].encode() not in source for r in (a,b) for k in ('record','prompt'))
    probes=[]
    rejects=[]
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'model.py').write_bytes(source)
        env=dict(HOME=tmp,TMPDIR=tmp,HIA_LOCAL_ARTIFACT=str(so.resolve()),
                 OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
        ack=lambda i,v:'ACK '+str(i)*64+' '+str(v)
        points=score(x['scores_q24'][8],sum(labels[0]['bits']))
        def invoke(lines):
            return subprocess.run([sys.executable,'-I','-B','model.py'],cwd=tmp,env=env,
                text=True,input='\n'.join(lines)+'\n',capture_output=True,timeout=120)
        wrong=[('score+1',ack(1,points+1),'nonunique or invalid Brier ACK'),
               ('zero-receipt',ack(0,points),'authenticated event digest'),
               ('noncanonical',ack(1,'0'+str(points)),'Q32 terminal')]
        for name,bad,err in wrong:
            p=invoke([a['prompt'],bad])
            assert p.returncode>0 and p.stderr.rstrip().endswith('ValueError: '+err),p.stderr
            assert p.stdout.splitlines()==['READY',a['record']] and not (root/'numerical.json').exists()
            rejects.append(name)
        for i,candidate in enumerate(ref['bank']):
            v=score(x['scores_q24'][8],i)
            proc=subprocess.Popen([sys.executable,'-I','-B','model.py'],cwd=tmp,env=env,
                text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                def send(line):
                    proc.stdin.write(line+'\n')
                    proc.stdin.flush()
                    return proc.stdout.readline().rstrip()
                assert proc.stdout.readline()=='READY\n' and send(a['prompt'])==a['record']
                assert send(ack(1,v))=='ADVANCED'
                raw=send(b['prompt'])
                z=json.loads(raw)
                assert z['weights']==candidate['weights_sha256'] and z['heads']==candidate['seven_heads_sha256']
                for key in ('prediction_q24','before','hidden','state','alternate_q24'):assert z[key]==y[key]
                assert all(z['scores_q24'][j]==y['scores_q24'][j] for j in range(28) if j!=8)
                p=z['scores_q24'][8]
                assert send(ack(2,score(p,sum(labels[1]['bits']))))=='ADVANCED'
                assert send('CLOSE')=='DONE'
                assert proc.wait(timeout=60)==0 and not proc.stderr.read()
                log=root/'numerical.json'
                actual=json.loads(log.read_bytes())
                log.unlink()
                assert actual['selected']==i and actual['applied']==candidate['patch_sha256']
                assert actual['changed']==candidate['changed_f32']
                assert all(e['used']==208 for e in actual['events'])
                if i==sum(labels[0]['bits']):assert raw==b['record']
                probes.append(dict(hypothetical_s=i,terminal_q32=v,prediction_q24=p,applied=actual['applied'],
                        changed=actual['changed'],response=sha(raw.encode())))
            finally:
                if proc.poll() is None:proc.kill()
                proc.wait()
    assert len({r['response'] for r in probes})==5
    assert all(r['prediction_q24']<s['prediction_q24'] for r,s in zip(probes,probes[1:]))
    return dict(size='0.1B',experiment='pipe-only',worker=sha(source),real_host_receipt=False,
                synthetic_score_interventions=probes,negative_controls=rejects)

if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
