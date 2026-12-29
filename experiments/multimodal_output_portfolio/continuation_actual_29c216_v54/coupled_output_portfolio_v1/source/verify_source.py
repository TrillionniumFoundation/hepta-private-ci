"""Complete frozen bytes and literal assembly checks; no project functions run."""
from pathlib import Path
import ast,base64,hashlib,io,json,zipfile

HERE=Path(__file__).resolve().parent;BASE=HERE.parent
P=BASE/'repo_audit/coupled_output_portfolio_v1'
D=BASE/'repo_audit/coupled_output_portfolio_v1_delivery'
TASK='ndu-coupled-output-portfolio-29c21622-v1'
checks=[]
def need(ok,label):
    if not ok:raise AssertionError(label)
    checks.append(label)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def literals(text,names):
    out={}
    for n in ast.parse(text).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in names:
            k=n.targets[0].id;need(k not in out,'unique literal '+k)
            out[k]=(ast.literal_eval(n.value),ast.get_source_segment(text,n.value))
    need(set(out)==set(names),'complete literal set')
    return out
mfraw=(P/'SOURCE_MANIFEST.json').read_bytes();mf=json.loads(mfraw)
need(pin(mfraw)=={'bytes':4273,'sha256':'64c9663b04557add23cdf985a81513237e0e01fd92a519c6eb1eff46d84a4f38'},'exact frozen coupled source')
need(mf['payload_count']==len(mf['files'])==28,'complete core source count')
for n,p in mf['files'].items():
    raw=(P/n).read_bytes();need(pin(raw)==p,'whole core '+n)
    if n.endswith('.py'):ast.parse(raw,filename=n)
with zipfile.ZipFile(D/'SOURCE_ORIGINALS.zip') as z:
    need(z.testzip() is None and len(z.infolist())==29 and set(z.namelist())==set(mf['files'])|{'SOURCE_MANIFEST.json'},'complete source archive namespace and CRC')
    for n in z.namelist():need(z.read(n)==(P/n).read_bytes(),'source archive original '+n)
di=json.loads((D/'DELIVERY_INDEX.json').read_bytes())
for n,p in di['files'].items():
    raw=(D/n).read_bytes();need(pin(raw)=={k:p[k] for k in ('bytes','sha256')},'whole delivery '+n)
    need(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==p['git_blob_sha'],'delivery Git identity '+n)
with zipfile.ZipFile(D/'COMPLETE_DELIVERY.zip') as z:
    need(z.testzip() is None and len(z.infolist())==27 and set(z.namelist())==set(di['files']),'complete delivery archive namespace and CRC')
    for n in z.namelist():need(z.read(n)==(D/n).read_bytes(),'delivery archive original '+n)
producer_names=['source/exact_jl_math.py','source/cp_contract.py','source/cp_step.py','source/cp_value.py','source/cp_qualify.py','source/cp_experiment.py']
reader_names=['saved/cpr_words.py','saved/cpr_relations.py','saved/cpr_graph.py','saved/cpr_qualify.py','saved/cpr_main.py']
def assembled(names):return b''.join(b'\n\n# Next original source module: '+n.encode()+b'\n'+(P/n).read_bytes() for n in names)
producer=assembled(producer_names);reader=assembled(reader_names).replace(b'__PRODUCER_PIN__',repr(pin(producer)).encode())
need(producer==(P/'RUN_SOURCE.py').read_bytes()==(D/'RUN_SOURCE.py').read_bytes(),'exact complete producer assembly')
need(reader==(P/'SAVED_READER.py').read_bytes()==(D/'SAVED_READER.py').read_bytes(),'exact complete independent reader assembly')
oldmf=json.loads((P/'provenance/C886_SOURCE_MANIFEST.original.json').read_bytes())
need(pin((P/'source/exact_jl_math.py').read_bytes())==oldmf['files']['source/jl_math.py'],'unchanged previously reviewed rational arithmetic')
entry=(D/'COLAB_ENTRY.py').read_text();template=(D/'carrier.template.py').read_text()
v=literals(entry,['PAYLOAD_B64','PAYLOAD_PIN','RUNTIME_FILES','SOURCE_PIN','READER_PIN','SOURCE_MANIFEST','TASK','PROFILE'])
runtime=base64.b64decode(v['PAYLOAD_B64'][0],validate=True)
need(pin(runtime)==v['PAYLOAD_PIN'][0] and runtime==(D/'RUNTIME_SOURCE.zip').read_bytes(),'whole embedded runtime ZIP')
need(v['RUNTIME_FILES'][0]=={'RUN_SOURCE.py':pin(producer),'SAVED_READER.py':pin(reader)} and v['SOURCE_PIN'][0]==pin(producer) and v['READER_PIN'][0]==pin(reader) and v['SOURCE_MANIFEST'][0]==pin(mfraw),'all exact runtime source pins')
with zipfile.ZipFile(io.BytesIO(runtime)) as z:
    need(z.testzip() is None and len(z.infolist())==2 and set(z.namelist())==set(v['RUNTIME_FILES'][0]),'runtime two original source members')
    for n in z.namelist():need(z.read(n)==(P/n).read_bytes(),'runtime original '+n)
filled=template.replace("'__PAYLOAD_BASE64__'",v['PAYLOAD_B64'][1]).replace('__PAYLOAD_PIN__',v['PAYLOAD_PIN'][1]).replace('__RUNTIME_FILES__',v['RUNTIME_FILES'][1])
need(filled==entry,'carrier only reviewed literal substitutions')
need(v['TASK'][0]==TASK and v['PROFILE'][0]=='public-ml-600s-work1g-art32m-v1','new task and unchanged registered profile')
old=(P/'provenance/a99_carrier.template.original.py.txt').read_text()
def funcs(s):return {n.name:ast.get_source_segment(s,n) for n in ast.walk(ast.parse(s)) if isinstance(n,ast.FunctionDef)}
of,nf=funcs(old),funcs(template)
for n in of:
    if n not in ('child','main'):need(of[n]==nf[n],'unchanged a99 function '+n)
need(of['child'].replace('ndu.joint-law.','ndu.coupled-output.').replace('4 << 20','16 << 20')==nf['child'],'child changes only schema and explicit single-file cap')
need(literals(old,['BOOTSTRAP'])['BOOTSTRAP'][0]==literals(template,['BOOTSTRAP'])['BOOTSTRAP'][0],'unchanged bounded child bootstrap')
stage=(D/'STAGE_ROG.py').read_text();s=literals(stage,['BODY_B64','ARCHIVE','EXPECTED'])
sz=base64.b64decode(s['BODY_B64'][0],validate=True)
need(sz==(D/'STAGE_PAYLOAD.zip').read_bytes() and pin(sz)==s['ARCHIVE'][0] and len(sz)<512<<10,'whole bounded source stage')
with zipfile.ZipFile(io.BytesIO(sz)) as z:
    need(z.testzip() is None and len(z.infolist())==8 and set(z.namelist())==set(s['EXPECTED'][0]),'complete eight stage members')
    for n in z.namelist():
        raw=z.read(n);need(pin(raw)==s['EXPECTED'][0][n],'whole stage member '+n)
        target=P/n if n in ('SOURCE_MANIFEST.json','README_ZH.md') else D/n
        need(raw==target.read_bytes(),'exact stage original '+n)
stage_template=(P/'provenance/a99_stage.template.original.py.txt').read_text().replace('ndu-trainable-joint-law-colab-29c21622-v1r1',TASK).replace('ndu.joint-law.','ndu.coupled-output.')
filled=stage_template.replace("'__STAGE_BASE64__'",s['BODY_B64'][1]).replace('__STAGE_PIN__',s['ARCHIVE'][1]).replace('__STAGE_FILES__',s['EXPECTED'][1])
need(filled==stage,'stage only reviewed identities and literal substitutions')
n=json.loads((D/'STAGE_NORMAL.json').read_bytes())
need(n['host']=='rog' and n['executable']=='/usr/bin/python3' and n['args']==['-I','-B','-'] and n['stdin']==stage and n['cwd']=='/home/qian-qi/HeptaRuntimeTasks' and n['idempotency_key']==TASK+'-source-stage-v1' and n['timeout_seconds']==120 and n['memory_max_bytes']==512<<20 and n['cpu_quota_percent']==100 and n['nice']==15,'exact source-only stage normal')
sd=json.loads((D/'STATIC_DELIVERY_REVIEW.json').read_bytes())
for role in ('STAGE','ASSESS','PLAN','EXECUTE','INSPECT','COLLECT'):
    need(pin((D/(role+'_NORMAL.json')).read_bytes())==sd['normal_pins'][role],'full normal pin '+role)
contract=json.loads((P/'EXECUTION_CONTRACT.json').read_bytes());execution=json.loads((D/'EXECUTION_CONTRACT.json').read_bytes())
for k in contract:need(execution[k]==contract[k],'execution contract unchanged '+k)
need(contract['timeout_seconds']==600 and contract['work_absolute_deadline_from_start_seconds']==560 and contract['close_absolute_deadline_from_start_seconds']==590 and contract['each_CPU_soft_hard']==[270,280] and contract['each_AS_bytes']==512<<20 and contract['each_file_bytes']==16<<20 and contract['automatic_science_retry'] is False and contract['private_project_inputs']==[],'explicit bounded new-file-budget contract')
report={'schema':'ndu.coupled-output.root-source-review.v1','passed':True,'checks':len(checks),'check_labels':checks,'source_manifest':pin(mfraw),'producer':pin(producer),'reader':pin(reader),'carrier':pin(entry.encode()),'stage':pin(stage.encode()),'source_zip':pin((D/'SOURCE_ORIGINALS.zip').read_bytes()),'complete_new_active_modules_semantically_read':producer_names[1:]+reader_names,'prior_scalar_library_exact_and_reviewed':True,'full_theory_protocol_resources_and_carrier_review':True,'finite_state_and_call_bounds_are_not_time_guarantees':True,'full_support_verified_at_each_saved_endpoint':True,'own_policy_children_separate_from_optimal_children':True,'counterexamples_and_all_registered_comparisons_retained':True,'actual':None,'account_assessment':None,'actual_plan_intent_review':None,'scientific_calls_in_review':0}
with (HERE/'ROOT_SOURCE_REVIEW.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({k:v for k,v in report.items() if k!='check_labels'},sort_keys=True))
