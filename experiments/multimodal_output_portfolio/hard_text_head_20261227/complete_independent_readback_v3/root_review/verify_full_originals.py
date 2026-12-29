"""Root verification of complete independent readback, using preserved bytes."""
from pathlib import Path
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import zipfile

B=Path(__file__).resolve().parents[1]; O=Path(__file__).resolve().parent
P=B/'repo_audit_missing_text_actual_readonly_v3'; R=P/'full_readback_originals'
checks=0
def check(v,name):
    global checks
    if not v:raise ValueError(name)
    checks+=1
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(p):return json.loads(p.read_bytes())
def rational(v):return F(int(v['numerator']),int(v['denominator']))
def payload(p):
    d=read(p);return d.get('structuredContent') or json.loads(next(x['text'] for x in d['content'] if x['type']=='text'))
h=read(P/'FINAL_HANDOFF.json'); idx=read(P/'PUBLICATION_INDEX.json')
for ref in idx['entries']:
    check(pin(Path(ref['path']).read_bytes())=={k:ref[k] for k in ('bytes','sha256')},ref['path'])
packed=Path(h['local_gzip']['path']).read_bytes()
check(pin(packed)=={k:h['local_gzip'][k] for k in ('bytes','sha256')},'complete transport gzip')
archive=gzip.decompress(packed)
check(pin(archive)==h['audit_archive']['archive_record'],'decompressed original full ZIP')
mf=read(R/'FILE_MANIFEST.json');check(not mf['inventory_errors'],'whole member inventory')
expected=dict(mf['files']);expected['FILE_MANIFEST.json']=pin((R/'FILE_MANIFEST.json').read_bytes())
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    check(len(z.namelist())==len(set(z.namelist()))==86,'86 unique original members')
    check(set(z.namelist())==set(expected),'complete ZIP inventory')
    for name,ref in expected.items():
        raw=z.read(name)
        check(pin(raw)==ref,'whole SHA/CRC/EOF '+name)
        check(raw==(R/name).read_bytes(),'full local original '+name)
check((R/'originals/science/RESULT.json').read_bytes()==(B/'root_missing_text_actual_v2/originals/RESULT.original.json').read_bytes(),'original scientific result independently same bytes')
result=read(R/'READBACK_RESULT.json')
check(result['passed'] and result['checks_passed']==11211,'independent full review passed')
check(result['original_G_status']=='FAILED' and result['original_G_relabelled'] is False,'old scientific failure preserved')
check(result['claims']['models_rebuilt']==result['claims']['new_scoring']==result['claims']['new_target_source_reads']==0,'read-only scope')
status=payload(O/'AUDIT_STATUS_ROOT_TOOL.original.json');logs=payload(O/'AUDIT_LOGS_ROOT_TOOL.original.json')
check(status['job_id']==logs['job_id']==result['audit_normal_job_id']=='1a2b5ea8c4c-d253-39f7c','original audit normal binding')
check(status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'],'audit complete normal')
for stream,count in [('stdout',990),('stderr',0)]:
    d=logs[stream];raw=bytes.fromhex(d['bytes_hex'])
    check(d['offset']==0 and d['next_offset']==d['size']==len(raw)==count and d['eof'],'audit complete '+stream)
    check(raw==(P/('NORMAL_'+stream.upper()+'.original')).read_bytes(),'audit original '+stream)
    check(status['log_bytes'][stream]=={'seen':count,'stored':count} and status['log_synced'][stream] and not status['log_truncated'][stream],'audit durable '+stream)
owners=read(R/'COMPLETE_OWNER_WORD_REVIEW.json')
for name,v in owners['candidates'].items():
    check(v['parameter_words']==829287 and v['changed_words']==9714 and len(v['blocks'])==23,'full owner '+name)
    for block,record in owners['baseline_blocks'].items():
        if block not in ('head_w0','head_b0'):
            check(v['blocks'][block]['raw_sha256']==record['raw_sha256'],'fixed block '+name+'/'+block)
payoff=read(R/'EXACT_SAVED_PAYOFF_REVIEW.json')
check(len(payoff['same_owner_static_dominance'])==42,'all 42 exact dynamic paths')
for r in payoff['same_owner_static_dominance']:
    check(rational(r['exact_net_gap'])<=rational(r['max_bound'])<=-F(1,2000),'exact same-owner path dominance')
objectives=read(R/'OBJECTIVE_REVIEW.json')['objectives']
check(objectives==h['actual_objectives'],'independent objective words')
for v in objectives.values():
    for name in ('external_ce','recursive_ndu'):
        check(v[name].hex()==v[name+'_word'],'objective F64 word')
check(objectives['shared_dynamic']['recursive_ndu']>objectives['base_dynamic']['recursive_ndu'],'actual generation gain')
check(objectives['shared_dynamic']['recursive_ndu']<objectives['shared_static']['recursive_ndu'],'same-owner dynamic below static')
out={'schema':'ndu.root-complete-head-readback-review.v1','passed':True,'checks':checks,
     'publication_index_files':len(idx['entries']),'archive_members':86,'original_audit_checks':11211,
     'scope_counts':h['scope_counts'],'objective_words':objectives,'new_scientific_calls':0,
     'same_owner_strictly_dominated_paths':42,'old_G_status':'FAILED','new_population_gain_claimed':False,
     'whole_graph_IEEE_bound':False,'training_rows':[8,9],
     'archive':pin(archive),'transport':pin(packed),'audit_normal_job_id':status['job_id']}
(O/'ROOT_FULL_REVIEW.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='objective_words'},sort_keys=True))
