"""Independent complete source identity successor review, no candidate calls."""
import ast, base64, hashlib, io, json, zipfile
from pathlib import Path
B=Path('/workspace/library-files/hepta_private_ci_29c21622_work');R=Path(__file__).parent
S=B/'runtime_hia/continuous_output_control_finite_colab_v1r1/source_package';D=B/'runtime_hia/continuous_output_control_finite_colab_v1r1_delivery'
O=B/'runtime_hia/continuous_output_control_finite_colab_v1/source_package';OD=B/'runtime_hia/continuous_output_control_finite_colab_v1_delivery'
OLD='ndu-continuous-output-control-finite-colab-29c21622-v1';NEW=OLD+'r1'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(p):return json.loads(p.read_bytes())
def tool(p):
    x=read(p);x=x.get('response',x);assert not x.get('isError');return json.loads(x['content'][0]['text'])
h=read(D/'HANDOFF.json');raw=(S/'SOURCE_MANIFEST.json').read_bytes();m=json.loads(raw)
assert pin(raw)==h['source_manifest']=={'bytes':13540,'sha256':'273c9fcbae0d318a696c0e4051edb4701a48387f9f951e23250fa65436db45e8'}
expected=dict(m['files'],**{'SOURCE_MANIFEST.json':pin(raw)});assert len(expected)==79
assert {str(p.relative_to(S)) for p in S.rglob('*') if p.is_file()}==set(expected)
asts=[]
for name,w in expected.items():
    b=(S/name).read_bytes();assert pin(b)==w
    if name.endswith('.py'):ast.parse(b,filename=name);asts.append(name)
assert len(asts)==18
zraw=(D/'SOURCE_ORIGINALS.zip').read_bytes();assert pin(zraw)==h['source_zip']
with zipfile.ZipFile(io.BytesIO(zraw)) as z:
    assert len(z.namelist())==len(set(z.namelist()))==79 and set(z.namelist())==set(expected)
    for name,w in expected.items():assert pin(z.read(name))==w
change=read(D/'PARENT_CHANGE_MAP.json');parent=read(O/'SOURCE_MANIFEST.json');assert len(parent['files'])==61
for name in change['unchanged_parent_payloads']:assert (S/name).read_bytes()==(O/name).read_bytes()
assert len(change['unchanged_parent_payloads'])==47 and len(change['changed_parent_payloads'])==14
assert set(parent['files'])==set(change['unchanged_parent_payloads'])|set(change['changed_parent_payloads'])
assert set(m['files'])==set(parent['files'])|set(change['new_payloads'])
for name in h['active_python']:
    new=(S/name).read_bytes();old=(O/name).read_bytes();assert new.replace(NEW.encode(),OLD.encode())==old
    assert ast.dump(ast.parse(new.replace(NEW.encode(),OLD.encode())))==ast.dump(ast.parse(old))
for name in ('RESOURCE_CONTRACT.json','data/PRIVATE_SOURCE_MAPPING.json','data/PRIVATE_SOURCE_PINS.json'):assert (S/name).read_bytes()==(O/name).read_bytes()
assert h['private_inputs']==read(S/'data/PRIVATE_SOURCE_PINS.json')
installer=(D/'INSTALL_SOURCE.py').read_text();oldinstaller=(OD/'INSTALL_SOURCE.py').read_text()
oldh=read(OD/'HANDOFF.json')
want=oldinstaller.replace(OLD,NEW).replace(repr(oldh['source_zip']),repr(h['source_zip'])).replace(repr(oldh['source_manifest']),repr(h['source_manifest'])).replace('MEMBER_COUNT = 62','MEMBER_COUNT = 79')
assert installer==want;ast.parse(installer)
packet=read(D/'INSTALL_PACKET.original.json');assert base64.b64decode(packet['archive_base64'],validate=True)==zraw
assert packet['source_zip']==h['source_zip'] and packet['source_manifest']==h['source_manifest']
n=read(D/'NORMAL_INSTALL_SOURCE.json');assert n['args']==['-I','-B','-u','-c',installer]
assert n['stdin']==(D/'INSTALL_PACKET.original.json').read_text() and n['host']=='rog' and len(n['stdin'].encode())<=1<<20
oldnormal=read(OD/'NORMAL_INSTALL_SOURCE.json');oldnormal['args']=n['args'];oldnormal['stdin']=n['stdin'];oldnormal['idempotency_key']=oldnormal['idempotency_key'].replace(OLD,NEW)
assert n==oldnormal
for name,w in h['normal_files'].items():assert pin((D/name).read_bytes())==w
for name in ('NORMAL_PLAN_REQUEST.json','NORMAL_EXECUTE_REQUEST.json','NORMAL_COLLECT_REQUEST.json'):
    n=read(D/name);o=json.loads((OD/name).read_text().replace(OLD,NEW))
    if name=='NORMAL_PLAN_REQUEST.json':o['args'][o['args'].index('--account')+1]='sunfo'
    assert n==o
oldreview=read(B/'ndu_root/continuous36_source_review_v1/ROOT_REVIEW.authorized.json')
review=read(S/'templates/ROOT_REVIEW.template.json');assert review['actual_execution'] is None and review['passed'] is False and not any(review['flags'].values())
review['passed']=True;review['flags']={k:True for k in review['flags']};review['carrier_source_manifest']=h['source_manifest']
expected_review=dict(oldreview,carrier_source_manifest=h['source_manifest'],carrier_entry=h['entry']);assert review==expected_review
(R/'ROOT_REVIEW.authorized.json').write_text(json.dumps(review,sort_keys=True,indent=2)+'\n')
ev=B/'root_continuous36_execution_v1/post_failure_provider';t=tool(ev/'STATUS00.original.json');logs=tool(ev/'LOGS00.original.json')
assert t['job_id']==logs['job_id']=='1a2c60678f5-49c7-1f3e2' and t['exit_code']==0 and t['output_complete'] and t['output_durable']
for k in ('stdout','stderr'):
    r=logs[k];b=bytes.fromhex(r['bytes_hex']);assert r['offset']==0 and r['eof'] and r['size']==r['next_offset']==len(b)
    assert b.decode()==r['text'] and t['log_bytes'][k]=={'seen':len(b),'stored':len(b)} and not t['log_truncated'][k]
    (ev/(k.upper()+'.original.bin')).write_bytes(b)
assert logs['stderr']['size']==0
e=json.loads(bytes.fromhex(logs['stdout']['bytes_hex']));assert e['ok'];candidate=[x for x in e['result']['candidates'] if x['provider']=='colab' and x['account']=='sunfo'];assert len(candidate)==1
assert candidate[0]['ready'] and candidate[0]['active_runtime_count']==0 and candidate[0]['authenticated'] and candidate[0]['profile_binding_ready']
admission={'passed':True,'source_manifest':h['source_manifest'],'whole_members':79,'AST_only':18,'nine_active_modules_only_identity_change':True,'four_mathematical_io_budget_modules_unchanged':True,'all_seven_private_inputs_unchanged':True,'current_protocol_review_inherited_from':'../continuous36_source_review_v1/ROOT_SOURCE_ADMISSION.json','root_selected_account':'sunfo','readiness_observation_is_not_reservation':True,'old_plan_failure_retained':True,'install_private_metadata_and_plan_authorized':True,'actual_scientific_execution':None,'generic_arbitrary_JSON_overflow_rejection_claimed':False}
(R/'ROOT_SOURCE_ADMISSION.json').write_text(json.dumps(admission,indent=2)+'\n');print(json.dumps(admission))
