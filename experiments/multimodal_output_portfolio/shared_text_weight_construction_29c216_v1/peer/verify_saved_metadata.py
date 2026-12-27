"""Read/hash/JSON/AST only; never imports reviewed candidates or recomputes geometry."""
from pathlib import Path
import ast,hashlib,json,os
BASE=Path('/workspace/scratch/29c21622cfa1')
OUT=Path(__file__).resolve().parent
DIRECT=Path('/workspace/scratch/93254713cb3c/hepta-private-ci/experiments/multimodal_output_portfolio/supervised_direct_once_20261227_9325')
READS=[]
CHECKS=[]
def check(name,value):
    CHECKS.append({'name':name,'passed':bool(value)})
    if not value:raise AssertionError(name)
def read(path,scope):
    path=Path(path)
    with path.open('rb') as f:raw=f.read((2<<20)+1)
    check('bounded_file:'+str(path),len(raw)<=2<<20)
    identity={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    READS.append({'path':str(path),**identity,'scope':scope})
    return raw,identity
def obj(path,scope='Full JSON parse; identity and declared fields only, no candidate evaluation'):
    raw,identity=read(path,scope);return json.loads(raw),identity
def save(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    path=OUT/name
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    d=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(d)
    finally:os.close(d)
    if path.read_bytes()!=raw:raise IOError(name)
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def display(v):
    if isinstance(v,dict):
        if set(('numerator','denominator','display'))<=set(v):return v['display']
        return {k:display(w) for k,w in v.items()}
    if isinstance(v,list):return [display(w) for w in v]
    return v
G=BASE/'root_direct_shared_text_geometry_v1'
C=BASE/'root_direct_shared_text_construct_v1'
source,source_pin=read(G/'analyze_saved.py','Complete source read, then AST parse only')
ast.parse(source)
check('geometry_source_pin',source_pin=={'bytes':5703,'sha256':'429b3d6cd3807cd1f2ae5d5299d169b252859cb7171eea5ab3f3d827cdecd0f8'})
read(G/'THEORY_ZH.md','Complete mathematical source reviewed by hand')
request,_=obj(G/'actual_v1/REQUEST.json')
result,result_pin=obj(G/'actual_v1/RESULT.json')
execution,_=obj(G/'EXECUTION.original.json')
printed=json.loads(execution['output'])
check('actual_result_identity',result_pin=={'bytes':37905,'sha256':'f6e2994d6ee426bf787325e0079f78e398f765905e8a73c264fbb62f863e351b'})
check('actual_exit0',execution['exit_code']==0)
check('printed_result_identity',printed['result']==result_pin)
check('four_complete_returns',result['complete_slot_returns']==4 and len(result['rows'])==4 and printed['complete_slots']==4)
check('actual_success_error',result['passed'] is True and result['error'] is None and printed['passed'] is True)
check('source_request_result_binding',request['source']==result['source']==source_pin)
check('saved_scope_zero_new_calls',result['new_model_codec_target_optimizer_calls']==request['new_model_codec_target_optimizer_calls']==0)
check('no_excluded_slots',printed['excluded_slots']==[])
raws={}
for name,pin in result['input_pins'].items():
    x,actual=obj(BASE/'root_direct_text_boundary_actual_v1/original/science'/name,'Full saved original JSON parse; pins/shared-word strings and predictions compared only')
    check('raw_pin:'+name,actual==pin)
    check('raw_request_pin:'+name,request['input_pins'][name]==[pin['bytes'],pin['sha256']])
    check('raw_f64_lengths:'+name,len(bytes.fromhex(x['features_words']))==128 and len(bytes.fromhex(x['original_selected_words']))==3008)
    check('raw_exact_beta_one:'+name,x['beta_word']=='000000000000f03f')
    raws[name]=x
for j in range(2):
    a,b=raws[f'RAW_before_{j}.json'],raws[f'RAW_after_{j}.json']
    for key in ('packet_identity','selected_positions','labels','features_words','original_selected_words','beta_word'):
        check('same_actual_input:%s:%s'%(j,key),a[key]==b[key])
    check('saved_predictions_unchanged:%s'%j,a['predicted_ascii']==b['predicted_ascii'])
for i,row in enumerate(result['rows']):
    original,_=obj(G/f'actual_v1/SLOT_{i}.RETURN.json')
    check('complete_row_matches_slot:%s'%i,original==row)
    check('slot_identity:%s'%i,row['slot']==i)
    check('necessary_condition_not_excluding:%s'%i,row['both_targets_impossible_in_shared_box'] is False and row['nonnegative_upper_is_not_feasibility'] is True)
    check('actual_beta_one:%s'%i,row['beta']['numerator']=='1' and row['beta']['denominator']=='1')
    check('saved_positive_upper_signs:%s'%i,not row['real_shared_margin_sum_upper']['numerator'].startswith('-') and row['real_shared_margin_sum_upper']['numerator']!='0' and not row['F64_shared_margin_sum_upper']['numerator'].startswith('-') and row['F64_shared_margin_sum_upper']['numerator']!='0')
for filename in ('source.py','source_unexecuted_before_peer_fix.original.py','execute_once.py'):
    b,p=read(C/filename,'Complete source read, AST only; no reviewed module imports')
    ast.parse(b)
for filename in ('PROTOCOL_ZH.md','PEER_FIX_ZH.md'):
    read(C/filename,'Complete protocol/delta document review')
parent=BASE/'ndu_independent_direct_once_v1/source/dependencies/parent'
mf,mf_pin=obj(parent/'SOURCE_MANIFEST.json','Complete manifest parse; text member binding checked')
tb,tb_pin=read(parent/'vendor/text_block.py','Complete 290-line source read; forward and owner ABI reviewed; AST only')
ast.parse(tb)
check('text_member_matches_parent_manifest',mf['files']['vendor/text_block.py']==tb_pin)
check('text_exact_pin',tb_pin=={'bytes':14062,'sha256':'ae5e55ef4de77990d876cbff7a4fc4a4194707f6e5d3c8cea3a212757ef84ff2'})
check('parent_manifest_exact_pin',mf_pin=={'bytes':11974,'sha256':'128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'})
admission,_=obj(DIRECT/'original/ADMISSION.json')
check('actual_direct_parent_binding',admission['old_source']==mf_pin and admission['source_and_environment_admitted_before_science'] is True)
dmf,dmf_pin=obj(DIRECT/'frozen_source/SOURCE_MANIFEST.json')
check('actual_direct_new_source_binding',dmf_pin==admission['new_source'])
for name,scope in [('science_common.py','Full source read; check_sources and OLD_SOURCE_SHA binding'),('run_direct_once.py','Whole bytes hashed; lines 1-120 source/admission/import chain read only')]:
    raw,pin=read(DIRECT/'frozen_source'/name,scope)
    check('original_direct_source_member:'+name,dmf['files'][name]==pin)
    if name=='science_common.py':
        tree=ast.parse(raw)
        node=next(x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='OLD_SOURCE_SHA' for t in x.targets))
        check('actual_checker_parent_sha',ast.literal_eval(node.value)==mf_pin['sha256'])
prior,_=obj(BASE/'ndu_supervised_direct_actual_audit_v1/INPUT_IDENTITIES.json','Full prior index parsed; only relevant parent/actual entries used')
check('prior_text_pin_equal',all(prior['parent/vendor/text_block.py'][k]==tb_pin[k] for k in ('bytes','sha256')))
check('prior_parent_manifest_equal',all(prior['parent/SOURCE_MANIFEST.json'][k]==mf_pin[k] for k in ('bytes','sha256')))
read(BASE/'ndu_direct_text_boundary_v1/source/extract_text_tapes.py','Whole identity read; source lines1-150 admission/source/extraction scope reviewed')
ids,_=obj(BASE/'root_direct_text_boundary_actual_v1/original/science/READ_IDENTITIES.json','Full saved read index parsed; original source records checked, no graph decoding')
check('saved_archive_source_manifest_pin',ids['members_read']['frozen_source/SOURCE_MANIFEST.json']==dmf_pin)
for name in ('science_common.py','run_direct_once.py'):
    check('saved_archive_source_member:'+name,ids['members_read']['frozen_source/'+name]==dmf['files'][name])
output={
 'schema':'ndu.shared-text-geometry.peer-metadata.v1',
 'passed':True,'checks':CHECKS,'ordinary_metadata_checks':len(CHECKS),
 'candidate_imports':0,'candidate_calls':0,'new_geometry_evaluations':0,'new_reference_forwards':0,
 'new_model_codec_native_target_H_Git_calls':0,'scientific_tests_run':0,
 'actual_original_scope':'Four saved geometry returns only; no recomputation of U, U64, db, candidate scores or new result',
 'source_lineage':{'actual_direct_source_manifest':dmf_pin,'actual_parent_manifest':mf_pin,'text_block':tb_pin},
 'subnormal_display_note':'Zero display does not replace exact numerator/denominator',
 'original_science_archive_reaudited_here':False}
saved=[save('IDENTITY_AND_ACTUAL_CHECKS.json',output),save('READ_LIST.json',{'schema':'ndu.peer.read-list.v1','files':READS,'candidate_imports':0,'new_scientific_calls':0}),save('SAVED_RESULT_DISPLAY.json',{'source_result':result_pin,'status':'Display copied from saved returns; not newly evaluated','rows':[display(r) for r in result['rows']]})]
print(json.dumps({'ordinary_metadata_checks':len(CHECKS),'passed':True,'files':saved}))
