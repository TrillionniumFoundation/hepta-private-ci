"""Independently verify all small and large integer solutions, correction proposals, and route receipts."""
from pathlib import Path
import os,sys,json,hashlib,ast,lzma,zlib,base64
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np
import integer as it,certified as cert, digits,build
from collections import Counter
if not __debug__:raise RuntimeError('enable assertions')
ROOT=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def load(name):
    raw=(ROOT/name).read_bytes()
    if name.endswith('.xz'):raw=lzma.decompress(raw)
    return json.loads(raw)
def bits(w):return w.astype('<f8').tobytes().hex()
def value(h,shape):return np.frombuffer(bytes.fromhex(h),dtype='<f8').reshape(shape)
def receipt():
    f=load('FREEZE.json')
    src=(ROOT/'payload.py').read_bytes()
    assert sha(src)==f['payload_sha256'] and len(src)==f['payload_bytes']
    # Compression streams may vary across zlib revisions. Bind bytes and verify source contents independently.
    tree=ast.parse(src)
    values={v.targets[0].id:v.value for v in tree.body if isinstance(v,ast.Assign) and isinstance(v.targets[0],ast.Name)}
    blobs=ast.literal_eval(values['BLOBS'])
    assert tuple(blobs)==build.files and ast.literal_eval(values['PROTOCOL'])==f['protocol_sha256']
    assert f['protocol_sha256']==sha((ROOT/'PROTOCOL.json').read_bytes())
    launcher=(ROOT/'launcher.py').read_bytes()
    assert launcher.replace(b'__BLOBS__',json.dumps(blobs,separators=(',',':')).encode()).replace(b'__PROTO__',f['protocol_sha256'].encode())==src
    for key,(digest,blob) in blobs.items():
        uncompressed=zlib.decompress(base64.b64decode(blob,validate=True))
        assert sha(uncompressed)==digest and (ROOT/key).read_bytes()==uncompressed
    p=load('PROTOCOL.json')
    assert p['launcher']==sha(launcher)
    assert p['local_sha256']==sha((ROOT/'LOCAL.json.xz').read_bytes())
    r=load('ROUTER_PUBLIC.json')
    assert r['request_id']==f['request_id'] and r['state']=='COLLECTED' and r['provider']=='kaggle'
    assert r['provider_request_id']=='hc-87727cce789a5457d322433fd35057eac9da2c4d'
    assert r['intent']['source_sha256']==r['execution_source']['original_sha256']==f['payload_sha256']
    assert r['intent']['kaggle_private'] and not r['intent']['kaggle_internet']
    assert r['intent']['timeout']==600 and r['intent']['accelerator']=='cpu'
    assert r['execution_configuration']=={'network':'disabled','visibility':'private_notebook'}
    assert [e['stage'] for e in r['events'] if e['event']=='effect_intent_persisted']==['submit']
    assert not r['outputs']['missing_expected_artifacts']
    assert [e['stage'] for e in r['processes']]==['plan','execute','collect']
    for e in r['processes']:
        assert e['exit_code']==0 and e['request_digest']==r['digest']
        assert e['request_id']==r['request_id'] and e['provider_request_id']==r['provider_request_id']
    sub=r['receipts']['submit'];obs=r['receipts']['observation']
    assert obs['remote_state']=='COMPLETE' and obs['identity_verified'] and not obs['remote_effect_unknown']
    assert obs['input_digest']==sub['input_digest'] and obs['request_id']==r['provider_request_id']
    assert obs['kernel_id']==sub['kernel_id'] and obs['notebook_version']==1
    assert r['outcome']['compute_succeeded']
    assert {f['output'],'hepta-execution-manifest.json'}=={e['name'] for e in r['outputs']['files']}
    for e in r['outputs']['files']:
        raw=(ROOT/e['name']).read_bytes()
        assert len(raw)==e['bytes'] and sha(raw)==e['sha256']
    output=(ROOT/'ROUNDING.json.xz').read_bytes()
    m=load('hepta-execution-manifest.json')
    assert m['request_id']==r['provider_request_id']
    assert m['files']==[dict(bytes=len(output),path=f['output'],sha256=sha(output))]
    out=r['outputs']['logs']['stdout']
    log=(ROOT/'stdout.log').read_bytes()
    assert out['complete'] and not out['redacted'] and out['sha256']==sha(log)==out['provider_snapshot_sha256']
    lines=[json.loads(k['data']) for k in json.loads(log) if k['stream_name']=='stdout' and k['data'].strip()]
    line,=[v for v in lines if v.get('stage')=='rounding-digits']
    assert line['payload']==f['payload_sha256'] and line['protocol']==f['protocol_sha256']
    assert line['result']['sha256']==sha(output) and line['result']['size']==len(output)
    assert line['result']['duration']==load('ROUNDING.json.xz')['duration_seconds']
    return dict(kernel=obs['kernel_id'],notebook_version=1,provider_request_id=r['provider_request_id'],
                payload_sha256=sha(src),output_sha256=sha(output),bytes=len(output))
def analyze(record):
    inputs=load('MOMENTS.json')
    assert record['files']==load('PROTOCOL.json')['inputs']
    small=record['small']
    assert len(small)==144 and len(inputs)==16
    channels=sorted(next(iter(small.values()))['methods'])
    counters={k:Counter() for k in channels}
    for src in inputs:
        K=src['gram'];D=src['denominator']
        dig=it.wire(K,D)
        for reg in ['1e-1','1e-2','1e-3','1e-4','1e-5','1e-6','1e-7','1e-8','0']:
            idx=src['group']+'/'+str(src['n'])+'/'+reg
            z=small[idx]
            assert z['wire']==dig
            M=it.system(K,D,float(reg))
            oracle=it.bareiss(M);it.check_solution(M,oracle)
            assert bits(oracle[0])==z['canonical']
            assert sorted(z['methods'])==channels
            for k,method in z['methods'].items():
                w,step=cert.checked(K,D,float(reg),replay=method['trace'])
                assert step==method['step'] and bits(w)==method['checked']==z['canonical'] and method['correct']
                assert len(method['trace'])==(step+1 if step else 0)
                if float(reg)>0:
                    assert method['trace'][0]==method['plain']
                    assert bits(value(method['trace'][0],8)-value(method['trace'][1],8))==method['refined']
                c=counters[k]
                c['step_'+str(step)]+=1
                for name in ['plain','refined','checked']:
                    q=value(method[name],8)
                    assert np.isfinite(q).all()
                    same=(oracle[0].view('<u8')==q.view('<u8'))
                    c[name+'_same']+=int(same.sum())
                    c[name+'_heads']+=int(same.all())
    X,Y,T,t,digest=digits.load()
    assert record['large']['digest']==digest
    large={}
    fits=record['large']['fits']
    assert set(fits)=={'1e-2','1e-6'}
    for tag,fit in fits.items():
        r=float(tag)
        M,Q,zero=digits.integer_system(X,Y,r)
        answer=digits.exact(M)
        digits.validate(M,answer)
        assert bits(answer[0])==fit['canonical'] and list(zero)==fit['null_columns']
        methods={}
        for name,entry in fit['methods'].items():
            w=value(entry['weights'],(65,10))
            assert np.isfinite(w).all()
            score=digits.score(w,answer[0],X,Y,T,t,r)
            old=entry['score']
            for metric,x in score.items():
                if metric in ('correctly_rounded','holdout_correct','test_count'):assert old[metric]==x
                else:assert abs(x-old[metric])<=1e-12*(1+abs(x))
            if name.startswith('certified_'):
                test,step=digits.shortcut(X,Y,r,replay=entry['trace'])
                assert step==entry['step'] and len(entry['trace'])==(step+1 if step else 5)
                assert entry['trace'][0]==fit['methods'][name.replace('certified_','direct_')]['weights']
                assert entry['correct'] and bits(test)==bits(answer[0])==entry['weights']
            methods[name]=dict(score=old,step=entry.get('step'),iterations=entry.get('iterations'))
        timing=fit['timing']
        assert set(timing)==set(methods)|{'bareiss'}
        for name,u in timing.items():
            assert len(u['ns'])==5
            for j,label in enumerate(('wall_ms','cpu_ms')):
                assert sorted(v[j] for v in u['ns'])[2]*1e-6==u[label]
        large[tag]=dict(methods=methods,timing_ms={key:v['wall_ms'] for key,v in timing.items()})
    return dict(meta=record['meta'],small={k:dict(c) for k,c in counters.items()},large=large)
def main():
    summary=dict(receipt=receipt())
    a=load('LOCAL.json.xz');b=load('ROUNDING.json.xz')
    summary.update(local=analyze(a),remote=analyze(b))
    result={}
    for k in sorted(set(summary['local']['small'])&set(summary['remote']['small'])):
        result[k]={label:sum(a['small'][j]['methods'][k][label]==b['small'][j]['methods'][k][label] for j in a['small'])
                   for label in ('plain','refined','checked')}
        result[k]['large_direct']={tag:d['methods']['direct_'+k]['weights']==b['large']['fits'][tag]['methods']['direct_'+k]['weights']
                  for tag,d in a['large']['fits'].items()}
    summary['identical_heads']=result
    p=ROOT/'VALIDATION.json'
    if p.exists():assert load(p.name)==summary
    else:
        with p.open('x') as f:json.dump(summary,f,sort_keys=True,indent=2,allow_nan=False)
    print(summary['receipt'],result)
if __name__=='__main__':main()
