"""Read-only local public metadata/source audit. No candidate imports/calls."""
from pathlib import Path
import ast, hashlib, json

ROOT=Path(__file__).resolve().parent
checks=[]
def pin(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def load(p): return json.loads(p.read_bytes())
def check(name,ok,detail=None):
    checks.append({'name':name,'passed':bool(ok),'detail':detail})
def put(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as f:f.write(raw)
    if (ROOT/name).read_bytes()!=raw:raise ValueError('Own metadata write readback')
def unwrap(x):
    for _ in range(12):
        if type(x) is dict and x.get('status')=='fulfilled' and 'value' in x:
            x=x['value'];continue
        if type(x) is dict and type(x.get('content')) is list:
            ts=[c['text'] for c in x['content'] if c.get('type')=='text']
            if len(ts)==1:
                try:x=json.loads(ts[0]);continue
                except json.JSONDecodeError:pass
        return x
    raise ValueError('Bounded metadata wrapper depth')

def normal(label,paths,expected_exit):
    q,s,t,l=[unwrap(load(ROOT/p)) for p in paths]
    job=s['job'];jid=job['id']
    check(label+'.same_job',jid==t['job_id']==l['job_id'])
    check(label+'.same_key',job['idempotency_key']==q['idempotency_key'])
    check(label+'.same_executable_argv',job['executable']==q['executable'] and job['args']==q['args'])
    check(label+'.terminal',t['exit_code']==expected_exit and t['state']==('succeeded' if expected_exit==0 else 'failed') and t['terminal_publication_confirmed'] is True)
    check(label+'.complete',t['output_complete'] is True and t['output_durable'] is True and t['timed_out'] is False and t['cancelled'] is False and t['automatic_retry'] is False)
    streams={}
    for name in ('stdout','stderr'):
        row=l[name];raw=bytes.fromhex(row['bytes_hex']);n=len(raw)
        check(label+'.'+name+'.all_bytes',row['offset']==0 and row['size']==n and row['next_offset']==n and row['eof'] is True and row['text'].encode()==raw and t['log_bytes'][name]=={'seen':n,'stored':n})
        check(label+'.'+name+'.durable',t['log_synced'][name] is True and t['log_errors'][name] is None and t['log_truncated'][name] is False)
        streamdir=ROOT/'normal_streams';streamdir.mkdir(exist_ok=True)
        with (streamdir/(label+'.'+name+'.original')).open('xb') as f:f.write(raw)
        streams[name]=pin(raw)
    return {'job_id':jid,'key':q['idempotency_key'],'request_paths':paths,'exit_code':t['exit_code'],'streams':streams,'created_unix_ms':job['created_unix_ms'],'terminal_status_observed_unix_ms':t['at_unix_ms'],'observation_timestamp_is_not_claimed_exact_completion_time':True,'request':q}


s=ROOT/'S_v2_snapshot';mf=load(s/'frozen_source/SOURCE_MANIFEST.json')
check('V2_MF',pin((s/'frozen_source/SOURCE_MANIFEST.json').read_bytes())=={'bytes':1048,'sha256':'b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395'})
for r in load(ROOT/'S_V2_ORIGIN_INDEX.json')['files']:
    check('V2_snapshot.'+r['local'],pin((ROOT/r['local']).read_bytes())=={k:r[k] for k in ('bytes','sha256')})
changed=[]
for n,r in mf['files'].items():
    raw=(s/'frozen_source'/n).read_bytes()
    check('V2_member.'+n,pin(raw)==r)
    if n.endswith('.py'):ast.parse(raw,filename=n)
    if raw!=(ROOT/'S_snapshot/frozen_source'/n).read_bytes():changed.append(n)
check('V2_exact_changes',set(changed)=={'PROTOCOL.json','new7_s_common.py','new7_s_run.py','new7_s_readback.py','qualify_source_only.py'})
check('V2_membership',set(p.name for p in (s/'frozen_source').iterdir())==set(mf['files'])|{'SOURCE_MANIFEST.json'})
freeze=load(s/'SOURCE_FREEZE.json');q=load(s/'source_api_qualification_v1/RESULT.json')
check('V2_freeze',freeze['files']==mf['files'] and freeze['source_manifest']==pin((s/'frozen_source/SOURCE_MANIFEST.json').read_bytes()) and freeze['S_or_target_admission_run'] is False)
check('V2_qualification',q['passed'] is True and q['source_manifest_sha256']==freeze['source_manifest']['sha256'] and len(q['checks'])==5 and q['new_science_calls']==0 and q['new_target_or_public_data_reads']==0 and q['target_admission_generation_native_score_API_called'] is False and q['source_before_after_equal'] is True)
ret=q['proof_retention_qualification'];rb=load(ROOT/'new_GR_actual/FULL_ADMISSION/G_R_FROZEN_BINDINGS_v1__READBACK_BINDING.json');rs=load(ROOT/'new_GR_actual/R/RESULT.json')['study']
check('V2_actual_R_reference',ret['R_result_original']==rb['result'] and {k:ret['fixed_R_binding'][k] for k in ('bytes','sha256')}==pin((ROOT/'new_GR_actual/FULL_ADMISSION/G_R_FROZEN_BINDINGS_v1__READBACK_BINDING.json').read_bytes()))
check('V2_qualified_boundaries',ret['complete_raw_proofs_round_tripped']==14 and ret['old_combined_proof_projection_rejected'] is True and ret['separate_index_projection_passed'] is True and ret['new_target_public_payload_model_codec_native_score_calls']==0)
episodes=['P17_01','P17_02','P17_03','P17_04','P37_101','P37_102','P37_103'];expected=[]
for e in episodes:
    for n in ('joint','direct'):
        old=rs['rows'][e][n]['readback'];out=ret['complete_proof_outputs'][e][n];expected.append(old)
        check('V2_proof_original_pin.'+e+'.'+n,all(out[k]==old[k] for k in ('bytes','sha256')))
check('V2_all14_proof_inputs',ret['proof_metadata_inputs']==expected)
records={}
for lab,stem in [('S_v2_freeze','newS_v2_freeze'),('S_v2_source_qualification','newS_v2_qual')]:
    records[lab]=normal(lab,['S_v2_snapshot/normal/'+stem+x for x in ('_request.json','_start.json','_result_0.json','_result_1.json')],0)
check('V2_qual_argv',records['S_v2_source_qualification']['request']['args'][3:5]==['--source-sha',freeze['source_manifest']['sha256']])
report={'schema':'repo-audit.new7-existing-S-v2-delta.v1','passed':all(x['passed'] for x in checks),'checks':checks,'source_AST_count':8,'normals':{k:{f:v for f,v in r.items() if f!='request'} for k,r in records.items()},'candidate_calls_or_imports_by_this_auditor':0,'H_Git_target_or_scientific_calls':0,'qualification_scope':'Five check groups, including already saved R proof metadata. No S scoring/native/targets.','actual_R_proof_bodies_locally_read':False,'capacity_closed_scope':'14 proof round trips and index as demonstrated by exact successful qualification; entire future S result remains protected by unchanged limits.'}
put('V2_DELTA_METADATA_REVIEW.json',report)
print(json.dumps({'passed':report['passed'],'checks':len(checks),'failed':[x for x in checks if not x['passed']],'normal':{k:{'job_id':r['job_id'],'streams':r['streams']} for k,r in records.items()}}))
