"""Metadata and exact-byte admission only: never import or run project code."""
from pathlib import Path
import ast,base64,hashlib,io,json,zipfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
P=BASE/'ndu_theory/initial_gplus_colab_carrier_v1'
D=BASE/'ndu_theory/initial_gplus_colab_carrier_v1_delivery'
M=BASE/'ndu_theory/initial_gplus_profile_v1'
checks=[]
def need(ok,label):
    if not ok: raise AssertionError(label)
    checks.append(label)
def pin(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def literal(text,names):
    out={}
    for n in ast.parse(text).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names:
            key=n.targets[0].id
            need(key not in out,'unique literal '+key)
            out[key]=(ast.literal_eval(n.value),ast.get_source_segment(text,n.value))
    need(set(out)==set(names),'complete literals')
    return out

mfraw=(P/'SOURCE_MANIFEST.json').read_bytes();mf=json.loads(mfraw)
need(pin(mfraw)=={'bytes':2972,'sha256':'7a3f3b417904184a471a4eeffa3fd62b94b6b80a99c1eaed7751447bb9a9d1bc'},'exact frozen carrier manifest')
need(mf['payload_count']==len(mf['files'])==18,'complete source payload count')
for name,p in mf['files'].items():
    b=(P/name).read_bytes();need(pin(b)==p,'complete source '+name)
    if name.endswith('.py'):ast.parse(b,filename=name)
with zipfile.ZipFile(D/'SOURCE_ORIGINALS.zip') as z:
    need(z.testzip() is None and len(z.infolist())==19 and set(z.namelist())==set(mf['files'])|{'SOURCE_MANIFEST.json'},'complete source archive CRC and namespace')
    for name in z.namelist():need(z.read(name)==(P/name).read_bytes(),'source archive original '+name)
need((P/'frozen_math/SOURCE_MANIFEST.json').read_bytes()==(M/'SOURCE_MANIFEST.json').read_bytes(),'same d2be math manifest')
for name in ('RUN_SOURCE.py','SAVED_READER.py'):
    need((P/'runtime'/name).read_bytes()==(M/name).read_bytes()==(D/name).read_bytes(),'reviewed math original '+name)
entry=(P/'source/carrier.py').read_text();template=(P/'author/carrier.template.py').read_text()
v=literal(entry,['PAYLOAD_B64','PAYLOAD_PIN','RUNTIME_FILES','PLANNED_COUNTS','TASK','PROFILE'])
rz=base64.b64decode(v['PAYLOAD_B64'][0],validate=True)
need(rz==(P/'RUNTIME_SOURCE.zip').read_bytes() and pin(rz)==v['PAYLOAD_PIN'][0],'embedded complete runtime archive')
with zipfile.ZipFile(io.BytesIO(rz)) as z:
    need(z.testzip() is None and len(z.infolist())==2 and set(z.namelist())=={'RUN_SOURCE.py','SAVED_READER.py'},'runtime exact two-member CRC')
    for name in z.namelist():need(z.read(name)==(M/name).read_bytes() and pin(z.read(name))==v['RUNTIME_FILES'][0][name],'runtime body '+name)
assembled=template.replace("'__PAYLOAD_BASE64__'",v['PAYLOAD_B64'][1]).replace('__PAYLOAD_PIN__',v['PAYLOAD_PIN'][1]).replace('__RUNTIME_FILES__',v['RUNTIME_FILES'][1])
need(assembled==entry==(D/'COLAB_ENTRY.py').read_text(),'entry contains only reviewed literal substitutions')
need(v['PLANNED_COUNTS'][0]=={'value_solves':33,'law_tables':27,'linear_solves':12,'initial_value_aggregations':35,'initial_gradient_assemblies':2},'fixed new workload')
task='ndu-initial-gplus-joint-law-colab-29c21622-v1'
need(v['TASK'][0]==task and v['PROFILE'][0]=='public-ml-600s-work1g-art32m-v1','new namespace and unchanged profile')
old=(P/'provenance/a99_carrier.template.py').read_text()
def segments(text):
    return {n.name:ast.get_source_segment(text,n) for n in ast.walk(ast.parse(text)) if isinstance(n,ast.FunctionDef)}
before,after=segments(old),segments(template)
pres=json.loads((D/'CONTROL_PRESERVATION.json').read_bytes())
for name in pres['exact_function_bodies']:need(before[name]==after[name],'unchanged reviewed function '+name)
need(literal(old,['BOOTSTRAP'])['BOOTSTRAP'][0]==literal(template,['BOOTSTRAP'])['BOOTSTRAP'][0],'exact child bootstrap')
need(before['child'].replace('ndu.joint-law.','ndu.initial-gplus.')==after['child'],'child only schema rename')
need((P/'provenance/a99_stage.template.py').read_text().replace('ndu-trainable-joint-law-colab-29c21622-v1r1',task).replace('ndu.joint-law.','ndu.initial-gplus.')==(P/'author/stage.template.py').read_text(),'stage only identity rename')
stage=(D/'STAGE_ROG.py').read_text();s=literal(stage,['BODY_B64','ARCHIVE','EXPECTED'])
sz=base64.b64decode(s['BODY_B64'][0],validate=True)
need(sz==(D/'STAGE_PAYLOAD.zip').read_bytes() and pin(sz)==s['ARCHIVE'][0] and len(sz)<=512<<10,'complete bounded stage archive')
with zipfile.ZipFile(io.BytesIO(sz)) as z:
    need(z.testzip() is None and len(z.infolist())==7 and set(z.namelist())==set(s['EXPECTED'][0]),'stage exact seven-member namespace')
    for name in z.namelist():
        b=z.read(name);need(pin(b)==s['EXPECTED'][0][name],'whole stage member '+name)
        target={'CARRIER_SOURCE_MANIFEST.json':P/'SOURCE_MANIFEST.json','MATH_SOURCE_MANIFEST.json':M/'SOURCE_MANIFEST.json','RUNTIME_FILES.json':P/'RUNTIME_FILES.json'}.get(name,D/name)
        need(b==target.read_bytes(),'stage reviewed target '+name)
assembled=(P/'author/stage.template.py').read_text().replace("'__STAGE_BASE64__'",s['BODY_B64'][1]).replace('__STAGE_PIN__',s['ARCHIVE'][1]).replace('__STAGE_FILES__',s['EXPECTED'][1])
need(assembled==stage,'stage literal substitutions only')
n=json.loads((D/'STAGE_NORMAL.json').read_bytes())
need(n['host']=='rog' and n['executable']=='/usr/bin/python3' and n['args']==['-I','-B','-'] and n['stdin']==stage and n['cwd']=='/home/qian-qi/HeptaRuntimeTasks' and n['idempotency_key']==task+'-source-stage-v1' and n['timeout_seconds']==120 and n['memory_max_bytes']==512<<20 and n['cpu_quota_percent']==100 and n['nice']==15,'complete exact stage normal')
for name in ('ASSESS_NORMAL.json','PLAN_NORMAL.json','EXECUTE_NORMAL.json','INSPECT_NORMAL.json','COLLECT_NORMAL.json'):
    n=json.loads((D/name).read_bytes())
    need(n['host']=='rog' and n['executable']=='/home/qian-qi/.local/bin/hepta-compute' and n['cwd']=='/home/qian-qi/HeptaRuntimeTasks/'+task and n['idempotency_key'].startswith(task+'-'),'reviewed task-specific normal '+name)
contract=json.loads((P/'EXECUTION_CONTRACT.json').read_bytes())
need(contract['timeout_seconds']==600 and contract['work_absolute_deadline_from_start_seconds']==560 and contract['close_absolute_deadline_from_start_seconds']==590 and contract['each_CPU_soft_hard']==[270,280] and contract['private_project_inputs']==[] and contract['automatic_science_retry'] is False,'unchanged finite runtime contract')
mathreview=json.loads((BASE/'root_initial_gplus_source_review_v1/ROOT_SOURCE_REVIEW.json').read_bytes())
need(mathreview['status']=='PASS_FOR_DECLARED_FINITE_SOURCE','completed root math and independent-reader review')
report={'schema':'ndu.initial-gplus.root-carrier-source-review.v1','passed':True,'checks':len(checks),'check_labels':checks,'carrier_source_manifest':pin(mfraw),'math_source_manifest':pin((M/'SOURCE_MANIFEST.json').read_bytes()),'carrier_entry':pin(entry.encode()),'stage_source':pin(stage.encode()),'full_active_math_semantic_review':True,'full_carrier_template_and_delta_semantic_review':True,'all_frozen_member_bytes_and_assemblies_checked':True,'scientific_calls':0,'actual':None,'account_assessment':None,'actual_plan_review':None,'execution_admission':'pending fresh account assessment and actual plan intent review','hard_close_scope':'Only already fsynced originals and platform logs; complete state/bundle may be absent'}
with (HERE/'ROOT_SOURCE_REVIEW.json').open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({k:v for k,v in report.items() if k!='check_labels'},sort_keys=True))
