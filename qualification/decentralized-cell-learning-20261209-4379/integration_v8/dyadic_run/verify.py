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
            assert m.isfile() and m.size<=1024*1024
            assert p.name and not p.is_absolute() and '..' not in p.parts
            assert p.as_posix()==m.name and m.name not in files
            assert names(p)
            files[m.name]=t.extractfile(m).read()
    return files
def verify_inputs(f):
    src=(root/'payload.py').read_bytes()
    assert len(src)==f['payload_bytes'] and sha(src)==f['payload_sha256']
    a={z.targets[0].id:z.value for z in ast.parse(src).body if isinstance(z,ast.Assign) and isinstance(z.targets[0],ast.Name)}
    value=lambda k:ast.literal_eval(a[k])
    payload=lambda k:base64.b64decode(value(k),validate=True)
    archive=payload('INPUTS')
    probe=payload('PROBE')
    assert sha(archive)==value('INPUT_SHA')==f['input_sha256']=='0a4e9410af0d083d3ccd6349123386c3a3bfadaee7247a6b5f02591221d6ba59'
    assert sha(probe)==value('PROBE_SHA')==f['shape_sha256']=='e28f3ba73f31943b81d3828fac9cf29e547fd4b1b745b23c7f8da0c2c8765983'
    assert value('PROTOCOL_SHA')==f['protocol_sha256']=='41d55447130baeea96ceb3efdb43b47385d91ae963837d7558074a93724b1b47'
    base=(root/'launcher.py').read_bytes()
    assert sha(base)==f['launcher_sha256']
    assert src==base.replace(b'__FROZEN_INPUTS__',base64.b64encode(archive)).replace(b'__FROZEN_PROBE__',base64.b64encode(probe))
    initial=members(archive,lambda p:p.parts[0] not in ('outputs','shape_result.json'))
    assert len(initial)==22
    for row in json.loads(initial['INPUT_MANIFEST.json'])['files']:
        v=initial[row['path']]
        assert len(v)==row['bytes'] and sha(v)==row['sha256']
    for k,b in [('shape.py',f['shape_sha256']),('PROTOCOL.json',f['protocol_sha256'])]:
        path=root.parent/'dyadic'/k
        if path.is_file():assert sha(path.read_bytes())==b

def verify():
    f=read('FREEZE.json')
    verify_inputs(f)
    role=read('ROUTER_PUBLIC.json')
    assert role['state']=='COLLECTED' and role['provider']=='kaggle'
    assert role['provider_request_id']=='hc-f56bfd1a2bdf08383dd137e276e8ae49db2bb116'
    assert role['request_id']==f['request_id']=='hepta-operator-shape-cpu-4379-20261210-v1'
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
    archive='shape_evidence.tar.xz'
    assert {r['name'] for r in role['outputs']['files']}=={archive,'hepta-execution-manifest.json'}
    for r in role['outputs']['files']:
        b=(root/r['name']).read_bytes()
        assert len(b)==r['bytes'] and sha(b)==r['sha256']
    art=(root/archive).read_bytes()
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
    assert info['launch_count']==1 and info['returncode']==0
    for k in ['shape_sha256','input_sha256','protocol_sha256']:assert info[k]==f[k]
    assert info['wrapper_sha256']==f['payload_sha256']
    files=members(art,lambda p:p.as_posix()=='shape_result.json' or p.parts[0]=='outputs')
    assert len(files)==info['file_count']
    probe=json.loads(files['shape_result.json'])
    assert info['shape_result_sha256']==sha(files['shape_result.json'])
    assert probe['implemented_source_sha256']==f['shape_sha256']
    assert probe['unit_fixture_only'] and probe['runtime']==info['runtime']
    runtime=probe['runtime']
    assert runtime['torch_threads']==runtime['torch_interop_threads']==1 and runtime['device']=='cpu' and runtime['dtype']=='float64'
    assert probe['dyadic_control']['returncode']==info['control_exit']
    if 'outputs/RESULT.json' in files:
        result=json.loads(files['outputs/RESULT.json'])
        assert result['v3_gate_passed']==info['gate'] and result['v2_result_unchanged']==info['v2']
        assert result['runtime']==runtime
        assert not result['new_task_episodes'] and not result['production_adoption_claimed']
    summary=dict(kernel=receipt['kernel_id'],files=len(files),gate=info['gate'],v2=info['v2'],
                 runtime=runtime,archive_sha256=sha(art),shape_result_sha256=sha(files['shape_result.json']))
    return files,summary
if __name__=='__main__':
    if sys.argv[1:] not in ([],['--extract']):raise RuntimeError('Use --extract for optional local files')
    files,summary=verify()
    if sys.argv[1:]:
        dest=root/'recovered'
        assert not dest.is_symlink()
        for name,v in files.items():
            p=dest/name
            assert not p.is_symlink() and p.resolve().is_relative_to(dest.resolve())
            p.parent.mkdir(parents=True,exist_ok=True)
            if p.exists():assert p.read_bytes()==v
            else:
                with p.open('xb') as f:f.write(v)
    print(summary)
