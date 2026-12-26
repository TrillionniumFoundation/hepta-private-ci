"""Bind three existing F32 endpoints to the historically pinned complete context."""
import sys
if sys.flags.optimize or not sys.flags.isolated or not sys.flags.no_site or len(sys.argv)!=1:
    raise SystemExit('requires isolated unoptimized no-site execution, no arguments')
from pathlib import Path
import copy,gzip,hashlib,io,json,math,os,struct,time,zipfile
R=Path('/workspace/scratch/4f65de059a71');O=Path(__file__).resolve().parent/'identity_v2'
O.mkdir(exist_ok=False)
cpu=time.process_time();wall=time.monotonic();pins=[];counts={'complete_model_JSON_parses':0,'safetensors_header_parses':0,'F32_to_F64_word_lifts':0,'complete_existing_endpoint_compositions':0,'complete_model_serializations':0,'Actor_calls':0,'head_calls':0,'DP_calls':0,'solver_calls':0,'new_parameter_candidates':0}
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def stable(p):
    a=p.stat();b=p.read_bytes();z=p.stat();need((a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_ino,z.st_size,z.st_mtime_ns),'stable input');return b
def checked(rel,digest):
    b=stable(R/rel);need(sha(b)==digest,'input sha '+rel);pins.append(dict(path=rel,bytes=len(b),sha256=digest));return b
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def put(name,b):
    p=O/name
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return dict(path=name,bytes=len(b),sha256=sha(b))
claim=put('CLAIM.json',canonical(dict(key='wsp4f65-b49-complete-model-context-identity-20261221-v2',source_sha256=sha(Path(__file__).read_bytes()),automatic_retry=False,scientific_forward_DP_authorized=False)))
result={'status':'FAILED_BEFORE_QUALIFICATION','completed':False,'claim':claim,'error':None}
try:
    raw=checked('neuron_audit/e6_alias_preflight/inputs/INPUTS_FROZEN.zip','eeebbd0138dba41d2e0d197e66aad6e896e48d393054e8dfa5ef460e8e2a7e67')
    binding_raw=checked('neuron_audit/e6_alias_preflight/inputs/INPUT_BYTES_BINDING.json','6353a26736c6a330261f4e5f63d76edf3869b9a2aa35056ad38ed9dc9546018e')
    local_path=b'/home/agent/wsp601614-research-20261220/value177/preparation_v1/INPUTS_FROZEN.zip'
    remote_path=b'/home/qq/.local/share/hepta-research/wsp601614-value177-20261220/original_preparation_v1/INPUTS_FROZEN.zip'
    need(binding_raw.count(local_path)==1 and sha(binding_raw.replace(local_path,remote_path))=='eb3bc9b9e79bd6a9e49538a7683a68e7eb6c2e516e2b0da89abc94e4b1f80020','only historical transport path differs')
    old_protocol=json.loads(checked('neuron_audit/e6_alias_preflight/PROTOCOL_FROZEN.json','04ad82755920656cfba966dccb1002d7e13cdac73c2535ed338daf0bbef93ab2'))
    need(old_protocol['local_inputs']['original_preparation_binding']['sha256']==sha(binding_raw),'previously frozen local identity')
    binding=json.loads(binding_raw)
    inv={x['name']:x for x in binding['inventory']}
    z=zipfile.ZipFile(io.BytesIO(raw))
    def member(name):
        b=z.read(name);p=inv[name];need(len(b)==p['bytes'] and sha(b)==p['sha256'],'member identity');pins.append(dict(archive=pins[0]['path'],member=name,bytes=len(b),sha256=sha(b)));return b
    template=json.loads(gzip.decompress(member('provenance/EXPOSED16_PARENT_TEMPLATE.json.gz')));counts['complete_model_JSON_parses']+=1
    arms=json.loads(member('provenance/EXPOSED128_ARMS_PREPARED.json'))
    hist_manifest=json.loads(member('provenance/EXPOSED128_INPUT_MANIFEST.json'))
    actor=member('original_source/joint_deploy.py')
    need(sha(actor)=='c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26','original Actor')
    nonnetwork={k:v for k,v in template.items() if k!='network'}
    nonsha=sha(canonical(nonnetwork));need(nonsha==arms['nonnetwork_canonical_sha256']=='1a1feb47e0c83daf9bce1b451c3934702e7e87c84de5e351e15dcf3fb6cec5aa','historical complete context')
    need(template['schema']=='joint-policy-v1' and template['family']=='renewal' and template['head_dimensions']==[85,48,4],'fixed complete model schema')
    verify=json.loads(checked('b49_matched_execution_preparation/execution_v1/verify/RESULT.json','71066484f1bd7681382c7a756b588d453552481d33e2401a8498f26db1bd90e8'))
    checked('b49_matched_execution_preparation/execution_v1/PARENT_RESULT.json','5e0f0eddf6031efb38e34b24c270676f7e12cd6786b701f3427509826986ce15')
    need(verify['scientific_completed'] and verify['full_three_arm_comparison_complete'] and not verify['deployment_eligible'],'retain actual matched rejection')
    specs={'w1':([48,85],0,16320),'b1':([48],16320,16512),'w2':([4,48],16512,17280),'b2':([4],17280,17296)}
    endpoints=[('baseline','b49_matched_execution_preparation/inputs/BP4.safetensors','1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134'),('direct','b49_matched_execution_preparation/execution_v1/direct/QUARANTINED_CANDIDATE.safetensors','3051cb7a8edf0ac070369265f08d6001af3ec27c622aa83a110a442b7c14cd87'),('bp','b49_matched_execution_preparation/execution_v1/bp/QUARANTINED_CANDIDATE.safetensors','e55f51ca29235e7f597d249b94bdc78279ec2f57fd2361a9774e4463c8fcb90f')]
    full=[];base=None
    for arm,path,digest in endpoints:
        b=checked(path,digest);need(len(b)==17592 and struct.unpack('<Q',b[:8])[0]==288,'F32 tensor extent')
        h=json.loads(b[8:296]);counts['safetensors_header_parses']+=1;need(set(h)=={'network.'+k for k in specs},'four tensors');network={}
        for k,(shape,lo,hi) in specs.items():
            need(h['network.'+k]==dict(data_offsets=[lo,hi],dtype='F32',shape=shape),'tensor schema')
            v=list(struct.unpack('<'+'f'*((hi-lo)//4),b[296+lo:296+hi]));need(all(math.isfinite(x) for x in v),'finite existing words');counts['F32_to_F64_word_lifts']+=len(v)
            network[k]=[v[i:i+shape[1]] for i in range(0,len(v),shape[1])] if len(shape)==2 else v
        if base is None:base=b
        else:need(all(a==c for i,(a,c) in enumerate(zip(base,b,strict=True)) if not (17384<=i<17576 or 17588<=i<17592)),'all non-B bytes unchanged')
        model=copy.deepcopy(nonnetwork);model['network']=network;counts['complete_existing_endpoint_compositions']+=1
        encoded=canonical(model);modelsha=sha(encoded)
        if arm=='baseline':
            old=arms['arms']['matched_bp4_f32'];need(old['sha256']==digest and modelsha==old['canonical_sha256']=='4f12b9d122529035a9b25f568e0a18111eb4f66d32f158cef5b7525beff1fd74','exact historical BP4 full model')
            need(any(v['path']=='inputs/models/matched_bp4_f32.safetensors' and v['sha256']==digest for v in hist_manifest['files']),'historical input manifest')
        need(sha(canonical({k:v for k,v in model.items() if k!='network'}))==nonsha,'each model same original context')
        artifact=put(arm+'_EXISTING_ENDPOINT_MODEL.json.gz',gzip.compress(encoded,compresslevel=9,mtime=0));counts['complete_model_serializations']+=1
        full.append(dict(arm=arm,source_safetensors_sha256=digest,canonical_complete_model_sha256=modelsha,nonnetwork_canonical_sha256=nonsha,artifact=artifact))
    z.close()
    for p in pins:
        if 'path' in p:need(sha(stable(R/p['path']))==p['sha256'],'input unchanged')
    result.update(status='PASS_HISTORICAL_BP4_COMPLETE_CONTEXT_AND_EXISTING_MATCHED_ENDPOINTS',completed=True,models=full,
      evaluation_laws_claimed_candidate_own=False,all177_worlds_exposed=True,deployment_admission=False,
      historical_B49_protection_rejections_retained=True,original_Actor_source_sha256=sha(actor),nonnetwork_canonical_sha256=nonsha)
except Exception as e:result['error']=type(e).__name__+': '+str(e)
finally:
    result.update(input_pins=pins,counts=counts,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall)
    put('RESULT.json',canonical(result));print(json.dumps({k:v for k,v in result.items() if k not in ('input_pins','models')},ensure_ascii=False))
if not result['completed']:raise SystemExit(1)
