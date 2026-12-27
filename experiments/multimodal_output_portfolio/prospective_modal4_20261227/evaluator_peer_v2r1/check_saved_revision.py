"""Read-only source/metadata audit; no candidate imports or calls."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path

BASE=Path('/workspace/scratch/29c21622cfa1')
OLD=BASE/'ndu_modal4_prospective_evaluator_v2'
NEW=BASE/'ndu_modal4_prospective_evaluator_v2r1'
OUT=Path(__file__).resolve().parent
OLD_SHA='735052e06ae5cb3217c2960542ff9998d340a84c74dfe051ff1143ff9d2c6b6d'
NEW_SHA='0ed9c9a501ba99170fb92fbc84375fb8197a59a52d22b21e193d6a92618758a3'
EXEC_SHA='1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505'
OLD_ROOT='/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-20261226-v2'
NEW_ROOT=OLD_ROOT+'r1'
CHECKS=[]
READS={}

def need(ok,name):
    CHECKS.append({'check':name,'passed':bool(ok)})
    if not ok:raise ValueError(name)

def raw(path):
    value=path.read_bytes()
    READS[str(path)]={'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}
    return value

def pin(path):
    raw(path);return READS[str(path)]

def obj(path):return json.loads(raw(path))

def enc(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def rebound(value):
    if isinstance(value,str):
        if value==OLD_SHA:return NEW_SHA
        value=value.replace(OLD_ROOT,NEW_ROOT)
        for role in ('generation','readback','target-install','scoring'):
            if value=='ndu-prospective-n7-'+role+'-first-29c21622-v2':value+='r1'
        return value
    if isinstance(value,list):return [rebound(v) for v in value]
    if isinstance(value,dict):return {k:rebound(v) for k,v in value.items()}
    return value

def process(directory,source_field):
    p=obj(directory/'PROCESS.json')
    need(p['exit_code']==0 and p.get('error') is None,str(directory.relative_to(NEW))+': local exit0')
    for field in ('request','stdout','stderr',source_field):
        d=p[field]
        need(pin(Path(d['path']))=={k:d[k] for k in ('bytes','sha256')},str(directory.relative_to(NEW))+': original '+field)
    need(p['new_scientific_calls']==0,str(directory.relative_to(NEW))+': no science claim')

def main():
    need(pin(OLD/'frozen_source/SOURCE_MANIFEST.json')['sha256']==OLD_SHA,'old manifest')
    need(pin(NEW/'frozen_source/SOURCE_MANIFEST.json')['sha256']==NEW_SHA,'new manifest')
    old=obj(OLD/'frozen_source/SOURCE_MANIFEST.json')['files']
    new=obj(NEW/'frozen_source/SOURCE_MANIFEST.json')['files']
    need(set(old)==set(new) and len(new)==177,'same177 source members')
    names={str(p.relative_to(NEW/'frozen_source')) for p in (NEW/'frozen_source').rglob('*') if p.is_file()}
    need(names==set(new)|{'SOURCE_MANIFEST.json'},'exact source directory membership')
    changed=[];parsed=[];patch=[]
    for name in sorted(new):
        before=raw(OLD/'frozen_source'/name);after=raw(NEW/'frozen_source'/name)
        need(READS[str(OLD/'frozen_source'/name)]==old[name],'old bytes '+name)
        need(READS[str(NEW/'frozen_source'/name)]==new[name],'new bytes '+name)
        if before!=after:
            changed.append(name)
            patch.extend(difflib.unified_diff(before.decode().splitlines(True),after.decode().splitlines(True),fromfile='V2/'+name,tofile='V2R1/'+name))
        if name.endswith('.py'):
            ast.parse(after,filename=name);parsed.append('frozen_source/'+name)
    need(changed==['PLAN.json','source/n7_contract.py','source/n7_score.py'],'only three changed members')
    need(raw(NEW/'SOURCE_DIFFS.patch')==''.join(patch).encode(),'exact full source diff')
    before=raw(OLD/'frozen_source/source/n7_score.py').decode()
    expected=before.replace('from mm4_public import save\n','from mm4_public import save,project\n')
    expected=expected.replace("digest(mm4_fees.record(row['packet'],fees,price))","digest(project(mm4_fees.record(row['packet'],fees,price)))")
    need(raw(NEW/'frozen_source/source/n7_score.py')==expected.encode()==raw(NEW/'proposed_source/n7_score.py'),'sole runtime delta public projection')
    expected=raw(OLD/'frozen_source/source/n7_contract.py').decode().replace("PROFILE='ndu.modal4.prospective-evaluator.v2'","PROFILE='ndu.modal4.prospective-evaluator.v2r1'").replace(OLD_ROOT,NEW_ROOT)
    for role in ('generation','readback','target-install','scoring'):
        key='ndu-prospective-n7-'+role+'-first-29c21622-v2'
        expected=expected.replace(key+"'",key+"r1'")
    need(raw(NEW/'frozen_source/source/n7_contract.py')==expected.encode(),'contract only profile/root/key')
    need(obj(NEW/'frozen_source/PLAN.json')==rebound(obj(OLD/'frozen_source/PLAN.json')),'resource plan unchanged')
    for path in (OLD/'execution/EXECUTOR_MANIFEST.json',NEW/'execution/EXECUTOR_MANIFEST.json'):
        need(pin(path)['sha256']==EXEC_SHA,'unchanged executor MF '+path.parent.parent.name)
    executors=obj(NEW/'execution/EXECUTOR_MANIFEST.json')['files']
    need(len(executors)==3,'three executors')
    for name,p in executors.items():
        need(pin(NEW/'execution'/name)==p and raw(NEW/'execution'/name)==raw(OLD/'execution'/name),'same executor '+name)
        if name.endswith('.py'):
            ast.parse(raw(NEW/'execution'/name),filename=name);parsed.append('execution/'+name)
    need(len(parsed)==128,'128 AST only')
    before_templates={p.name for p in (OLD/'templates_frozen').glob('*.json')}
    after_templates={p.name for p in (NEW/'templates_frozen').glob('*.json')}
    need(before_templates==after_templates and len(after_templates)==18,'same18 templates')
    for name in sorted(after_templates):
        need(raw(NEW/'templates_frozen'/name)==enc(rebound(obj(OLD/'templates_frozen'/name))),'template only root/key/MF '+name)
    for stage in ('G','R','T','S'):
        p=obj(NEW/'templates_frozen'/('ROOT_PUBLICATION_'+stage+'.template.json'))
        need(p['commit'] is None and p['tree'] is None and not p['source_full_readback_passed'],stage+' no fabricated admission')
    static=obj(NEW/'STATIC_SOURCE_REPORT.json')
    need(sorted(x['name'] for x in static['python_AST_and_compile_only'])==sorted(parsed),'saved AST membership')
    for row in static['python_AST_and_compile_only']:
        need(pin(NEW/row['name'])=={k:row[k] for k in ('bytes','sha256')},'saved AST pin '+row['name'])
    for name,p in static['templates'].items():need(pin(NEW/'templates_frozen'/name)==p,'saved template pin '+name)
    process(NEW/'source_preparation_v1','builder_after')
    pure=NEW/'pure_abi';process(pure,'source_after')
    pins=obj(pure/'INPUT_AND_SOURCE_PINS.json');after=obj(pure/'first_regression_v1/SOURCE_AND_INPUT_AFTER.json')
    for label,d in pins.items():
        need(pin(Path(d['path']))=={k:d[k] for k in ('bytes','sha256')}==after[label],'pure source before/after '+label)
    fixture=obj(pure/'SAVED_PRODUCER_FEES.json');d=fixture['source_result']
    need(pin(Path(d['path']))=={k:d[k] for k in ('bytes','sha256')},'saved public B2 original')
    public=obj(Path(d['path']))
    need(fixture['fee_policy']==public['study']['fee_policy'],'exact original policy projection')
    need(fixture['fee_records']==public['study']['fee_records'],'exact original two fee projections')
    result=obj(pure/'first_regression_v1/RESULT.json')
    need(result['passed'] and result['error'] is None and result['completed_cases']==8 and not result['actual_full_N7_pass_claim'] and result['new_scientific_calls']==0,'actual limited pure8 success')
    need(len(result['fixed_case_names'])==8,'eight fixed case identities')
    cases={}
    for name in result['fixed_case_names']:
        cases[name]=obj(pure/'first_regression_v1'/(name+'.json'))
        need(cases[name]['name']==name and cases[name]['passed'],'saved case '+name)
    for i in range(2):
        x=cases[f'A0{i+1}_actual_fee_projection']['observations']
        need(x['actual_record_projection']==x['saved_producer_projection']==fixture['fee_records'][i],f'exact saved row{i} projection return')
    for name in ('A03_original_rejected','A04_original_rejected'):
        need(cases[name]['observations']['actual_exception']=={'type':'TypeError','message':'Object of type Fraction is not JSON serializable'},'old TypeError '+name)
    need(cases['A05_revised_exact_predicate']['observations']['mismatch_predicates']==[False,False],'new predicate matches')
    for name in ('A07_saved_one_word_mutation_rejected','A08_distinct_actual_rows_not_interchangeable'):
        need(cases[name]['observations']['mismatch_predicates']==[True,True],'negative comparison '+name)
    need(cases['A08_distinct_actual_rows_not_interchangeable']['observations']['actual_visible_counts']==[16459,16455],'distinct development rows')
    hand=obj(NEW/'SOURCE_HANDOFF.json');oldhand=obj(OLD/'HANDOFF.json')
    need(hand['source_manifest']['sha256']==NEW_SHA and hand['executor_manifest']['sha256']==EXEC_SHA,'handoff MF')
    need(hand['actual_declared_matrix']==oldhand['actual_declared_matrix'],'same matrix')
    need(hand['actual_frozen_four_arms']==oldhand['actual_frozen_four_arms'],'same four arms including duplicate')
    report={'schema':'repo-audit.n7-v2r1.saved-identity-checks.v1','passed':True,'source_manifest_sha256':NEW_SHA,'executor_manifest_sha256':EXEC_SHA,'source_members':177,'unchanged_source_members':174,'executor_members':3,'AST_only_files':len(parsed),'checks_count':len(CHECKS),'checks':CHECKS,'read_file_identities':READS,'candidate_imports':0,'candidate_function_calls':0,'pure_regression_replays':0,'new_target_media_embedding_reads':0,'scientific_STARTs':0,'scope':'Local original source/metadata/actual saved pure results only'}
    target=OUT/'IDENTITY_AND_PURE_ORIGINAL_CHECKS.json';encoded=enc(report)
    with target.open('xb') as stream:stream.write(encoded);stream.flush();os.fsync(stream.fileno())
    if target.read_bytes()!=encoded:raise OSError('Review report readback')
    print(json.dumps({'passed':True,'checks':len(CHECKS),'bytes':len(encoded),'sha256':hashlib.sha256(encoded).hexdigest(),'path':str(target)}))

if __name__=='__main__':main()
