"""Verify retained request, exact source identities and result bytes without executing the payload."""
from pathlib import Path
import ast,base64,hashlib,io,json,tarfile,sys
if not __debug__:raise RuntimeError('Enable assertions')
root=Path(__file__).resolve().parent
read=lambda p:json.loads((root/p).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
def members(raw,names):
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:xz') as t:
        files={}
        for m in t:
            p=Path(m.name)
            assert m.isfile() and m.size<=64*1024*1024
            assert p.name and not p.is_absolute() and '..' not in p.parts
            assert p.as_posix()==m.name and m.name not in files
            assert names(p)
            files[m.name]=t.extractfile(m).read()
    return files
def verify_inputs(f):
    import build
    src=(root/'payload.py').read_bytes()
    assert len(src)==f['payload_bytes'] and sha(src)==f['payload_sha256']
    a={z.targets[0].id:z.value for z in ast.parse(src).body if isinstance(z,ast.Assign) and isinstance(z.targets[0],ast.Name)}
    value=lambda k:ast.literal_eval(a[k])
    payload=lambda k:base64.b64decode(value(k),validate=True)
    raw=payload('FROZEN')
    assert sha(raw)==value('INPUT_SHA')==f['source_archive_sha256']=='0a4e9410af0d083d3ccd6349123386c3a3bfadaee7247a6b5f02591221d6ba59'
    assert payload('DYNAMIC')==(root/'dynamic.py').read_bytes()
    assert payload('KERNEL')==(root/'kernel.c').read_bytes()
    assert payload('NUMERIC')==(root/'kernels.py').read_bytes()
    assert read('PROTOCOL.json')['prior_sha256']==sha((root/'LOCAL.json').read_bytes())
    assert payload('CASES')==(root/'cases.py').read_bytes()
    assert value('PROTOCOL')==f['protocol_sha256']==sha((root/'PROTOCOL.json').read_bytes())
    assert build.build(raw)==(src,f)
    initial=members(raw,lambda p:p.parts[0] not in ('outputs','shape_result.json'))
    assert len(initial)==22
    for row in json.loads(initial['INPUT_MANIFEST.json'])['files']:
        v=initial[row['path']]
        assert len(v)==row['bytes'] and sha(v)==row['sha256']

def read_archive(name):
    parts=sorted(root.glob(name+'.part*'))
    if parts:return b''.join(p.read_bytes() for p in parts)
    return (root/name).read_bytes()

def verify():
    f=read('FREEZE.json')
    verify_inputs(f)
    role=read('ROUTER_PUBLIC.json')
    assert role['state']=='COLLECTED' and role['provider']=='kaggle'
    assert role['provider_request_id']=='hc-d0c3f87e17300972fe2195795a5aba96c70b41c8'
    assert role['request_id']==f['request_id']=='hepta-operator-dynamic-cpu-4379-20261210-v1'
    assert role['execution_configuration']=={'network':'disabled','visibility':'private_notebook'}
    assert role['execution_source']['original_sha256']==f['payload_sha256']==role['intent']['source_sha256']
    assert role['intent']['accelerator']=='cpu' and role['intent']['timeout']==600
    assert not role['intent'].get('kaggle_model_sources') and not role['intent'].get('kaggle_internet')
    assert [v['stage'] for v in role['events'] if v['event']=='effect_intent_persisted']==['submit']
    receipt=role['receipts']['observation']
    assert receipt['remote_state']=='COMPLETE' and receipt['identity_verified'] and not receipt['remote_effect_unknown']
    assert receipt['kernel_id']==role['receipts']['submit']['kernel_id'] and receipt['notebook_version']==1
    assert receipt['request_id']==role['provider_request_id']
    assert receipt['input_digest']==role['receipts']['submit']['input_digest']
    assert [j['stage'] for j in role['processes']]==['plan','execute','collect']
    for j in role['processes']:
        assert j['exit_code']==0 and j['provider_request_id']==role['provider_request_id']
        assert j['request_id']==role['request_id'] and j['request_digest']==role['digest']
    archive='dynamic_evidence.tar.xz'
    assert {r['name'] for r in role['outputs']['files']}=={archive,'hepta-execution-manifest.json'}
    for r in role['outputs']['files']:
        b=read_archive(r['name'])
        assert len(b)==r['bytes'] and sha(b)==r['sha256']
    art=read_archive(archive)
    manifest=read('hepta-execution-manifest.json')
    assert manifest['request_id']==role['provider_request_id']
    assert manifest['files']==[dict(bytes=len(art),path=archive,sha256=sha(art))]
    log=role['outputs']['logs']['stdout']
    logbytes=(root/'stdout.log').read_bytes()
    assert log['complete'] and not log['redacted']
    assert sha(logbytes)==log['sha256']==log['provider_snapshot_sha256']
    values=[json.loads(row['data']) for row in json.loads(logbytes) if row['stream_name']=='stdout']
    assert len(values)==1
    info=values[0]
    assert info['archive_sha256']==sha(art) and info['archive_bytes']==len(art)
    assert info['runs']==1 and info['exit_code']==0
    assert not info['network_requested'] and not info['installed_dependencies'] and not info['new_user_rows']
    assert info['protocol']==f['protocol_sha256'] and info['original_inputs']==f['source_archive_sha256']
    assert info['wrapper_sha256']==f['payload_sha256']
    expected={'INDEX.json','TRACES.bin','INPUTS.json'}
    files=members(art,lambda p:p.as_posix() in expected)
    assert set(files)==expected
    import cases
    assert files['INPUTS.json']==cases.blob()
    index=json.loads(files['INDEX.json'])
    assert index['input_sha256']==sha(files['INPUTS.json'])
    assert index['trace_sha256']==sha(files['TRACES.bin']) and len(files['TRACES.bin'])==index['trace_bytes']
    assert index['source_sha256']==sha((root/'dynamic.py').read_bytes())
    assert index['cases_sha256']==sha((root/'cases.py').read_bytes())
    assert index['episodes']==33 and index['ticks_per_episode']==8 and index['ridge']==0.01 and index['unpenalized_bias']
    assert all(index[k]==v for k,v in info['summary'].items())
    runtime=index['runtime']
    assert runtime['torch_threads']==runtime['torch_interop_threads']==1 and runtime['device']=='cpu' and runtime['dtype']=='float64'
    assert len(index['tracks'])==32
    summary=dict(kernel=receipt['kernel_id'],files=len(files),runtime=runtime,archive_sha256=sha(art),
                 records=index['episodes']*index['ticks_per_episode'],tracks=len(index['tracks']),
                 trace_sha256=sha(files['TRACES.bin']),trace_bytes=len(files['TRACES.bin']))
    return files,summary
if __name__=='__main__':print(verify()[1])
