"""Verify the declared private Kaggle receipt, recompute Q24 twice and bind a row-stable matrix."""
from pathlib import Path
import ast,base64,zlib,struct,math,hashlib,json,tarfile,sys

sha=lambda b:hashlib.sha256(b).hexdigest()
canonical=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
if not __debug__:raise RuntimeError('Assertions must be enabled')
root=Path(__file__).resolve().parent
if len(sys.argv)>1:
    assert sys.argv[1:]==['confirm']
    root=root/'confirm'
read=lambda file:json.loads((root/file).read_bytes())
def vd(t,values):
    return sha(('hepta.neuron.shared-encoder.'+t+'.q24.v1').encode()+struct.pack('>Q',len(values))+struct.pack('>'+str(len(values))+'q',*values))
def exact(h):
    ratios=[n.as_integer_ratio() for n in h]
    den=max(b for a,b in ratios)
    x=[a*(den//b) for a,b in ratios]
    ss=sum(a*a for a in x)
    assert ss>0
    result=[]
    for a in x:
        sq=(a*a)<<48
        j=math.isqrt(sq//ss)
        gap=4*sq-ss*(2*j+1)**2
        q=j+int(gap>0 or gap==0 and j%2==1)
        result.append(-q if a<0 else q)
    return result
def run():
    frozen=read('FREEZE.json');panel=read('PANEL.json')
    assert sha((root/'PANEL.json').read_bytes())==frozen['panel_sha256']
    assert sha((root/'PROTOCOL.json').read_bytes())==frozen['protocol_sha256']
    if len(sys.argv)>1:
        n=72
        expected=('hepta-route-confirm-cpu-4379-20261210-v1','hc-e6b40952f34f4ed9e5b1f7748e5b6027a91e51d7',151000213,
            '172e267452c1ff01a01f7bfccacc0013062e7e4eb1ae5cc4ed625616fbc5cc62',
            '43406cb1a4ec280b074af8172e4315c95b9f276ceff354f0c0cbcc73c4ae00cd','qwen_route_confirm.tar.xz')
    else:
        n=48
        expected=('hepta-route-panel-cpu-4379-20261210-v1','hc-e2613c40790b952e1bd7174e20de01ffbb11e0c9',150997089,
            'ebf9b74354e29e9eeaf3773c12545f8824c3ea4fa5a45ef45fdf4fedbeef2c87',
            '4ad2c046a7ea09b6ef4b5f6026cf062accaa839ea4243c47bfa21043ee367670','qwen_route_panel.tar.xz')
    req,pid,kernel,digest,score_sha,archive_name=expected
    assert len(panel)==n
    assert sha((root/'score.py').read_bytes())==score_sha
    route=read('ROUTER_PUBLIC.json')
    assert route['derived_excerpt'] and route['issuer_signature'] is None
    assert route['provider']=='kaggle' and route['request_id']==frozen['request_id']==req
    assert route['provider_request_id']==pid and route['digest']==digest
    assert route['execution_configuration']=={'network':'disabled','visibility':'private_notebook'}
    assert route['intent']['kaggle_model_sources']==[frozen['model_source']]
    assert route['intent']['accelerator']=='cpu' and route['intent']['source_sha256']==frozen['source_sha256']
    assert route['execution_source']['original_sha256']==frozen['source_sha256']
    assert route['intent']['artifacts']==[archive_name]
    for job,name,status in zip(route['processes'],['plan','execute','collect'],['PLANNED','RUNNING','COLLECTED'],strict=True):
        assert job['stage']==name and job['router_state']==status
        assert job['exit_code']==0 and job['request_digest']==digest
        assert job['request_id']==req and job['provider_request_id']==pid
    assert {f['name'] for f in route['outputs']['files']}=={archive_name,'hepta-execution-manifest.json'}
    assert route['state']=='COLLECTED' and route['outcome']['compute_succeeded']
    assert route['outcome']['provider_terminal_state']=='COMPLETE'
    assert [e['stage'] for e in route['events'] if e['event']=='effect_intent_persisted']==['submit']
    receipt=route['receipts']['observation']
    assert receipt['remote_state']=='COMPLETE' and receipt['identity_verified'] and not receipt['remote_effect_unknown']
    assert receipt['kernel_id']==kernel and receipt['notebook_version']==1
    assert receipt['request_id']==route['provider_request_id']
    assert receipt['input_digest']==route['receipts']['submit']['input_digest']
    for row in route['outputs']['files']:
        path=row['name'];assert path in ('hepta-execution-manifest.json',archive_name)
        body=(root/path).read_bytes()
        assert len(body)==row['bytes'] and sha(body)==row['sha256']
    logs=route['outputs']['logs']['stdout'];raw=(root/'stdout.log').read_bytes()
    assert logs['complete'] and not logs['redacted']
    assert sha(raw)==logs['sha256']==logs['provider_snapshot_sha256']
    assert not route['outputs']['missing_expected_artifacts']
    manifest=read('hepta-execution-manifest.json')
    archive=root/archive_name
    assert manifest['request_id']==route['provider_request_id'] and manifest['files']==[dict(bytes=archive.stat().st_size,path=archive.name,sha256=sha(archive.read_bytes()))]
    with tarfile.open(archive) as tr:
        assert len(set(tr.getnames()))==len(tr.getnames())
        assert all(m.isfile() and m.size<512000 and Path(m.name).name==m.name for m in tr)
        files={m.name:tr.extractfile(m).read() for m in tr}
    data=lambda f:json.loads(files[f+'.json'])
    result=data('RESULT'); enc=data('ENCODER_IDENTITY'); rows=data('ROWS')
    assert result['ok'] and result['forward_attempts']==result['forward_completed']==result['row_count']==len(rows)==n
    assert result['model_loads']==1 and not any(result[k] for k in ('training_updates','user_episodes','new_task_utility_samples','network_enabled_by_task','package_install_attempts','downloaded_bytes','managed_weight_bytes_written','old_native_3072_head_used','authenticated_agentd_source','resource_limits_changed'))
    assert [json.loads(e['data']) for e in json.loads(raw) if e['stream_name']=='stdout']==[result]
    identity=enc['identity']
    assert identity['assets']==frozen['assets'] and identity['declared_model_source']==frozen['model_source']
    assert identity['dependencies']==result['dependencies_actual'] and dict(identity['dependencies'],python=identity['python'])==frozen['dependencies']
    assert identity['device']=='cpu' and identity['dtype']=='float32' and identity['attention']=='eager' and identity['deterministic_algorithms']
    assert identity['torch_threads']==identity['torch_interop_threads']==1
    assert identity['input_profile']==frozen['input_profile'] and identity['prompt_prefix']==frozen['prefix'] and identity['output_profile']==frozen['output_profile']
    assert sha(canonical(identity))==enc['encoder_digest']==result['encoder_digest']
    assert len(files['SOURCE.py'])==frozen['source_bytes']
    parsed=ast.parse(files['SOURCE.py'])
    assignments={a.targets[0].id:a.value for a in parsed.body if isinstance(a,ast.Assign) and isinstance(a.targets[0],ast.Name)}
    assert ast.literal_eval(assignments['PANEL'])==data('PANEL_CLOUD')
    assert ast.literal_eval(assignments['PANEL_HASH'])==frozen['inputs_sha256']
    metadata=ast.literal_eval(assignments['EXACT_HF_METADATA'])
    for key,raw_asset in metadata.items():
        a=zlib.decompress(base64.b64decode(raw_asset,validate=True))
        assert any(x['filename']==key and x['sha256']==sha(a) and x['bytes']==len(a) for x in frozen['assets'])
    assert sha(files['SOURCE.py'])==identity['source_sha256']==frozen['source_sha256']==result['source_sha256']
    assert result['verified_asset_count']==9
    tiny=data('SMALL_ASSET_VERIFICATION');w=data('MANAGED_WEIGHT')
    assert len(tiny)==8 and w['verified'] and w['stable_stat_before_after'] and all(z['verified'] for z in tiny)
    pins={x['filename']:(x['bytes_read'],x['actual_sha256']) for x in tiny}
    pins['model.safetensors']=(w['bytes_read'],w['sha256'])
    assert pins=={x['filename']:(x['bytes'],x['sha256']) for x in frozen['assets']}
    assert data('PANEL_CLOUD')==[v['body'] for v in panel]
    assert sha(canonical(data('PANEL_CLOUD')))==result['panel_sha256']==frozen['inputs_sha256']
    stream=files['LAST_TOKEN.f32le']
    assert len(stream)==n*4096 and sha(stream)==result['raw_sha256']
    output=bytearray();l2error=0
    for i,(v,r) in enumerate(zip(panel,rows,strict=True)):
        body=canonical(v['body'])
        assert sha(body)==v['key']==r['key']
        assert r['input_digest']==vd('input',[n<<16 for n in body])
        assert r['offset']==4096*i and r['no_truncation'] and 1<=len(r['token_ids'])<=160
        hrow=stream[i*4096:i*4096+4096]
        assert sha(hrow)==r['raw_sha256']
        h=struct.unpack('<1024f',hrow)
        assert all(map(math.isfinite,h))
        norm=math.sqrt(math.fsum(u*u for u in h))
        assert norm==r['l2_norm'] and norm>0
        q=[round(u/norm*(1<<24)) for u in h]
        assert exact(h)==q
        assert vd('feature',q)==r['feature_digest']
        l2error=max(l2error,math.sqrt(math.fsum((a/norm-b/(1<<24))**2 for a,b in zip(h,q))))
        output+=struct.pack('<1024i',*q)
    assert len({r['key'] for r in rows})==len({r['feature_digest'] for r in rows})==n
    v=dict(request_id=route['request_id'],provider_request=route['provider_request_id'],kernel_id=receipt['kernel_id'],notebook_version=receipt['notebook_version'],source_sha256=frozen['source_sha256'],archive_sha256=sha(archive.read_bytes()),raw_sha256=sha(stream),q24_sha256=sha(output),encoder_digest=result['encoder_digest'],keys=[r['key'] for r in rows],feature_digests=[r['feature_digest'] for r in rows],tokens=[len(r['token_ids']) for r in rows],asset_bytes_per_load=sum(n for n,h in pins.values()),Q24_coordinates_checked=n*1024,max_l2_error=l2error,model_loads=1,actual_forwards=n,training_in_cloud=False,new_user_rows=0,tokenizer_rerun=False,model_rerun=False,**{k:result[k] for k in ('model_load_seconds','forward_seconds','wall_seconds','prompt_tokens')})
    for name,blob in [('q24.bin',output),('VERIFIED.json',json.dumps(v,indent=2).encode())]:
        dst=root/name
        if dst.exists():assert dst.read_bytes()==blob
        else:dst.write_bytes(blob)
    print({k:a for k,a in v.items() if k not in ['tokens','keys','feature_digests']})
if __name__=='__main__':run()
