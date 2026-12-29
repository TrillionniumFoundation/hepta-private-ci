"""Stdlib-only AST/compile and exact source comparison; no reader import."""
from pathlib import Path
import ast,difflib,hashlib,json
ROOT=Path(__file__).resolve().parent;SOURCE=ROOT/'source'
BASE=ROOT.parent/'repo_audit_text_block_actual_readonly_v2/source'
OVERLAY=ROOT.parent/'ndu_text_block_projected_reader_patch_v1'
checks=[]
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def put(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(raw)
    assert path.read_bytes()==raw
    return pin(raw)
def check(name,value):
    checks.append({'check':name,'passed':bool(value)})
    if not value:raise ValueError(name)
def tree(path):return ast.parse(path.read_bytes(),filename=str(path))
def node(path,name):return next(x for x in tree(path).body if isinstance(x,ast.FunctionDef) and x.name==name)
def dump(value):return ast.dump(value,include_attributes=False)
def calls(path,name):
    return [dump(x) for x in ast.walk(tree(path)) if isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id==name]
originals=('tba_frames.py','tba_typed.py','tba_words.py','vendor/actor72_io.py','vendor/actor72_support.py','vendor/n4_fraction.py','vendor/n4_return_pack.py','vendor/n4_return_reader.py')
overlays=('tba_owners.py','tba_projected_words.py')
for n in originals:check('qualified exact '+n,(SOURCE/n).read_bytes()==(BASE/n).read_bytes())
for n in overlays:check('independent projected overlay exact '+n,(SOURCE/n).read_bytes()==(OVERLAY/n).read_bytes())
for n in ('audit','boundaries','state_id'):
    check('all payload/order checker AST '+n,dump(node(SOURCE/'tba_content.py',n))==dump(node(BASE/'tba_content.py',n)))
check('all objective check AST unchanged',calls(SOURCE/'tba_objectives.py','check')==calls(BASE/'tba_objectives.py','check'))
check('key-before-value retained','key = walk(key, depth + 1)' in (SOURCE/'tba_typed.py').read_text() and 'result[key] = walk(item, depth + 1)' in (SOURCE/'tba_typed.py').read_text())
check('original scientific argv I B',json.loads((SOURCE/'SCIENTIFIC_REQUEST.template.json').read_bytes())['args'][:2]==['-I','-B'])
imports={};pyfiles=[]
for p in sorted(SOURCE.rglob('*.py')):
    raw=p.read_bytes();parsed=ast.parse(raw,filename=str(p));compile(parsed,str(p),'exec')
    name=p.relative_to(SOURCE).as_posix();pyfiles.append({'name':name,**pin(raw)});names=[]
    for n in ast.walk(parsed):
        if isinstance(n,ast.Import):names.extend(a.name for a in n.names)
        elif isinstance(n,ast.ImportFrom):names.append(n.module or '')
    imports[name]=sorted(set(names))
check('no producer projector or numerical worker import',not any(x.split('.')[0] in {'tb2_box_projection','tb2_training','scipy','torch','subprocess','natural400_actor24_core','finite_law_native'} for xs in imports.values() for x in xs))
payload={p.relative_to(SOURCE).as_posix():pin(p.read_bytes()) for p in sorted(SOURCE.rglob('*')) if p.is_file() and p.name!='SOURCE_MANIFEST.json'}
check('bounded source closure',len(payload)==25 and len(pyfiles)==18 and all(v['bytes']<=1<<20 for v in payload.values()) and not (SOURCE/'__pycache__').exists())
mf=put(SOURCE/'SOURCE_MANIFEST.json',{'schema':'ndu.T.v3r2-independent-readonly-source.v1','files':payload})
relations={};patch=[]
for name,after in payload.items():
    p=SOURCE/name;old=BASE/name
    if name in overlays:relations[name]={'relation':'exact independent projected overlay','predecessor':str(OVERLAY/name),'before':pin((OVERLAY/name).read_bytes()),'after':after}
    elif old.exists():relations[name]={'relation':'exact' if old.read_bytes()==p.read_bytes() else 'new revision','predecessor':str(old),'before':pin(old.read_bytes()),'after':after}
    else:relations[name]={'relation':'new source-only module or contract','after':after}
    if p.suffix=='.py' and (not old.exists() or old.read_bytes()!=p.read_bytes()):
        patch.extend(difflib.unified_diff(old.read_text().splitlines(keepends=True) if old.exists() else [],p.read_text().splitlines(keepends=True),fromfile='qualified_T2/'+name,tofile='new_T3r2/'+name))
with (ROOT/'DIFF_FROM_QUALIFIED_T2_READONLY.patch').open('xb') as f:f.write(''.join(patch).encode())
put(ROOT/'FILE_RELATIONS.json',{'schema':'ndu.T.readonly-file-relations.v1','files':relations})
for name in ('INPUT_BINDING.template.json','NORMAL_REQUEST.template.json'):
    p=ROOT/'metadata'/name;v=json.loads(p.read_bytes())
    if name.startswith('INPUT'):v['source_manifest_sha256']=mf['sha256']
    else:v['args']=[mf['sha256'] if x=='PENDING_READER_SOURCE_MANIFEST' else x for x in v['args']]
    p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
files={p.relative_to(SOURCE).as_posix():p.read_text() for p in sorted(SOURCE.rglob('*')) if p.is_file()}
packet=put(ROOT/'SOURCE_PACKET.json',{'schema':'ndu.T.v3r2-independent-readonly-source-packet.v1','source_manifest':mf,'files':files,'candidate_imports':0,'reader_executions':0,'scientific_calls':0,'root_publication_and_actual_binding_required':True})
put(ROOT/'STATIC_REPORT.json',{'schema':'ndu.T.v3r2-readonly-static.v1','passed':True,'AST_compile_only':len(pyfiles),'checks':checks,'python_files':pyfiles,'source_members_including_manifest':len(files),'source_manifest':mf,'packet':packet,'candidate_imports':0,'reader_executions':0,'scientific_calls':0,'target_reads':0})
put(ROOT/'DEPENDENCY_AND_COVERAGE.json',{'schema':'ndu.T.v3r2-readonly-coverage.v1','imports':imports,'qualified_exact_modules':list(originals),'exact_projection_modules':list(overlays),'payload_order_and_objective_checks_preserved_by_AST':True,'new_launch_history_and_saved_summary_checks':True,'original_UNKNOWN_and_T2_FAILED_not_relabelled':True,'actual_readonly_check_count':'Save actual CHECKS; do not reuse predecessor10166.','no_scientific_function_execution_in_static_preparation':True})
(ROOT/'STATUS.json').write_text(json.dumps({'schema':'ndu.T.v3r2-readonly-preparation.status.v1','source_frozen':True,'source_manifest_sha256':mf['sha256'],'packet':packet,'root_review_publication_pending':True,'reader_executions':0,'scientific_calls':0,'actual_job':'1a2b66db5fe-d253-3b5a2','original_history':'UNKNOWN; future launch fenced','actual_terminal_and_archive_binding_pending':True},sort_keys=True,indent=2)+'\n')
print(json.dumps({'source_manifest':mf,'packet':packet,'source_members':len(files),'AST':len(pyfiles),'static_checks':len(checks),'reader_executions':0},sort_keys=True))
