"""Append verified actual formatting receipts to the unchanged 202-file overlay."""
from pathlib import Path
import hashlib
import json

H = Path(__file__).resolve().parent
OUT = H/'publication_tree'
P = 'qualification/wsp_research_continuation_20261220_v92_6016'
mp = H/'PUBLICATION_MAP.private.json'
entries = json.loads(mp.read_text())
assert len(entries) == 202
for e in entries:
    b=(OUT/e['path']).read_bytes()
    assert (len(b),hashlib.sha256(b).hexdigest())==(e['bytes'],e['sha256'])
raw=(H/'format_actual/RESULT.json').read_bytes()
assert len(raw)==92392 and hashlib.sha256(raw).hexdigest()=='ec031779ade4e99c74ecebd7a26a6bb9c80668a7362f877d788c192a7d747338'
j=json.loads(raw)
assert j['completed'] and j['publication_bytes_unchanged'] and j['scientific_model_or_solver_calls']==0
assert len(j['commands'])==6 and all(x['exit_code']==0 for x in j['commands'])
assert j['commands'][-1]['argv']==['/home/qian-qi/.cargo/bin/just','fmt']
assert {e['path']:(e['bytes'],e['sha256']) for e in entries}=={e['path']:(e['bytes'],e['sha256']) for e in j['input_manifest']['files'] if e['role']=='publication'}
ctl=json.loads((H/'format_actual/CONTROL_RECEIPTS.private.json').read_text())
assert ctl['status']['state']=='succeeded' and ctl['status']['exit_code']==0 and not ctl['status']['timed_out']
validation={'schema':'hepta-wsp-v92-actual-format-root-validation-v1',
 'actual_job_id':'1a29e2e2307-d253-b026','actual_result_bytes':len(raw),
 'actual_result_sha256':hashlib.sha256(raw).hexdigest(),
 'all_202_frozen_files_bound_to_actual_input':True,'all_6_commands_exit_zero':True,
 'authoritative_process_exit_code':0,'actual_command':'just fmt',
 'publication_bytes_unchanged':True,'full_repository_checkout':False,
 'scope':j['scope_note'],'scientific_calls':0,
 'post_command_additions':'Only actual receipts, their preparation/validation sources and final inventory; the 202 frozen files remain exact.'}
vp=H/'format_actual/ROOT_VALIDATION.json'
vp.write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n')

def add(path,name):
    raw=path.read_bytes();target=P+'/'+name
    assert target not in {e['path'] for e in entries}
    dest=OUT/target;dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb') as f:f.write(raw)
    entries.append({'path':target,'source':str(path),'bytes':len(raw),
     'sha256':hashlib.sha256(raw).hexdigest(),
     'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()})

for n in ('RESULT.json','ROOT_VALIDATION.json','FORMAT_FREEZE.json'):
    add(H/'format_actual'/n,'format_actual/'+n)
for n in ('format_publication_once.py','prepare_format_fixture_v1.py','append_format_receipts.py'):
    add(H/n,'format_actual/'+n)
manifest={'schema':'hepta-wsp-v92-final-publication-inventory-v1',
 'base_commit':'0165888e00d3cd32848626a44a520ab24be93874',
 'base_tree':'dd10f9ba803ac5118b2b842be0f1873cdb50116e',
 'public_repository':True,'private_original_archives_published':False,
 'frozen_overlay_files':202,'files_excluding_this_manifest':len(entries),
 'bytes_excluding_this_manifest':sum(e['bytes'] for e in entries),
 'files':[{k:v for k,v in e.items() if k!='source'} for e in sorted(entries,key=lambda x:x['path'])],
 'scientific_rerun':False}
f=H/'FINAL_PUBLICATION_MANIFEST.json';f.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
add(f,'FINAL_PUBLICATION_MANIFEST.json')
mp.write_text(json.dumps(entries,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'files':len(entries),'bytes':sum(e['bytes'] for e in entries),
 'final_manifest_sha256':hashlib.sha256(f.read_bytes()).hexdigest()}))
