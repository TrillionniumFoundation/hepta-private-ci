"""Hash/read/AST preparation only. Never imports numerical or scientific code."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

ROOT=Path(__file__).resolve().parents[1]

def need(x,m):
    if not x:raise ValueError(m)

def pin(path):
    p=Path(path)
    with p.open('rb') as s:h=hashlib.file_digest(s,'sha256').hexdigest()
    return {'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':h}

def save(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    p=ROOT/name
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(p.read_bytes()==raw,'complete preparation output')
    return pin(p)

def main():
    cpu,wall=time.process_time(),time.monotonic()
    need(not (ROOT/'execution_v1').exists(),'science key still unconsumed')
    old=json.loads((ROOT/'common_inputs/COMMON_INPUTS.json').read_bytes())
    new=json.loads((ROOT/'common_inputs_v2/COMMON_INPUTS.json').read_bytes())
    same=[]
    need(set(old['arrays'])==set(new['arrays']) and len(new['arrays'])==9,'nine identical common array roles')
    for name in sorted(new['arrays']):
        a,b=old['arrays'][name],new['arrays'][name]
        need(Path(a['path']).read_bytes()==Path(b['path']).read_bytes(),'pre-margin arrays unchanged')
        need({k:a[k] for k in ('bytes','sha256')}=={k:b[k] for k in ('bytes','sha256')},'array pins unchanged')
        need(pin(b['path'])==b,'actual common pin')
        same.append({'name':name,'bytes':b['bytes'],'sha256':b['sha256']})
    joins=[ROOT/x/'ROW_JOIN.private.json' for x in ('common_inputs','common_inputs_v2')]
    need(joins[0].read_bytes()==joins[1].read_bytes(),'full row join unchanged')
    equality=save('COMMON_INPUT_V1_V2_BYTE_EQUALITY.json',{'status':'PASS','arrays':same,
        'row_join':pin(joins[1]),'comparison':'all bytes, not scalar summary','scientific_calls':0})
    source={}
    for p in sorted((ROOT/'source').glob('*.py')):
        ast.parse(p.read_text(),filename=str(p))
        source[p.name]={k:v for k,v in pin(p).items() if k!='path'}
    need(len(source)==13,'complete thirteen-source closure')
    delta={}
    for label in ('numeric','process'):
        previous=ROOT/'qualification'/f'{label}_qualified_source'
        unchanged=[];changed=[];added=[]
        for name in source:
            a,b=previous/name,ROOT/'source'/name
            if not a.exists():added.append(name)
            elif a.read_bytes()==b.read_bytes():unchanged.append(name)
            else:
                changed.append(name)
                out=ROOT/'preparation_revisions'/f'{label}_to_final_{name}.diff'
                with out.open('x') as f:f.writelines(difflib.unified_diff(a.read_text().splitlines(True),b.read_text().splitlines(True),fromfile=str(a),tofile=str(b)))
        delta[label]={'unchanged':unchanged,'changed':changed,'added':added}
    need('matched_core.py' in delta['numeric']['unchanged'],'qualified mathematical core unchanged')
    need('common_problem.py' in delta['numeric']['unchanged'],'qualified storage/full196 core unchanged')
    source_delta=save('QUALIFIED_SOURCE_DELTAS.json',delta)
    draft=json.loads((ROOT/'PROTOCOL_DRAFT.json').read_bytes())
    need(draft['review_complete'] is False and draft['science_currently_authorized'] is False,'preparation scope')
    draft['schema']='b49.matched.interval.review-packet.v2'
    draft['source_pins']=source
    draft['common_metadata']=pin(ROOT/'common_inputs_v2/COMMON_INPUTS.json')
    draft['dependency_closure']=pin(ROOT/'dependencies/INSTALLED_DEPENDENCY_CLOSURE.json')
    draft['sum_child_CPU_hard_seconds']=draft.pop('maximum_aggregate_declared_CPU_hard_seconds')
    draft['parent_admission_and_persistence_overhead_in_child_CPU_sum']=False
    draft['whole_job_wall_bound_claimed']=False
    draft['CPU_affinity']=min(os.sched_getaffinity(0))
    draft['common_storage_radius_policy']='largest F64 r with exact (r+rho_upper)^2 <=16-C_Q; rho predesigned from whole original box'
    draft['actual_instance_whole_original_box_implies_full196_R4']=True
    draft['actual_instance_margin_shrinks_pre_margin_common_domain']=False
    draft['continuous_ball_membership_does_not_follow_from_solver_status']=True
    draft['direct_initialization']='fixed internal Clarabel initialization, not a BP4 warm start'
    draft['BP_optimizer']={'name':'torch.optim.Adam','lr':0.001,'betas':[0.9,0.999],'eps':1e-8,'weight_decay':0,'foreach':False,'fused':False}
    draft['BP_domain_projection']={'box_clip_first':True,'sphere_bisection_iterations_if_needed':64,'intermediate_quality_selection':False}
    draft['shared_objective']='sum_i(max(ell_i-h_i b,0)^2+max(h_i b-upper_i,0)^2)/(2*2271)'
    draft['direct_epigraph']={'variables':4591,'rows':9232,'raw_objective_positive_integer_multiplier':2271,'extra_regularizer':False,'only_accepted_status':'Solved'}
    files=['METHOD_FOR_REVIEW_ZH.md','RETAINED_INPUT_MANIFEST.json',
        'COMMON_INPUT_V1_V2_BYTE_EQUALITY.json','QUALIFIED_SOURCE_DELTAS.json',
        'common_inputs_v2/ROW_JOIN.private.json','common_inputs_v2/STORAGE_ALLOWANCE.json',
        'common_inputs_v2/EXACT_BOX_R4_REDUNDANCY.json','preparation_scripts/derive_box_r4_bound.py',
        'preparation_scripts/freeze_for_review.py','dependencies/ACTUAL_ENVIRONMENT.json',
        'dependencies/DOWNLOAD_RESULT.json','dependencies/ISOLATED_INSTALL_REPORT.json',
        'dependencies/CLOUD_PREFLIGHT_0522_UTC.original.json','library_inputs/MATERIALIZE_VERIFIED.json',
        'library_inputs/ALL_RETAINED_MEMBERS_VERIFIED.json','INPUT_COMPILATION_INTENT.json',
        'INPUT_COMPILATION_MARGIN_V2_INTENT.json']
    for stem,folder in [('NUMERIC','numeric'),('PROCESS','process'),('DEPENDENCY','dependency'),('STORAGE_MARGIN','storage_margin')]:
        files.extend([f'qualification/{stem}_PROTOCOL_FROZEN.json',f'qualification/{folder}_execution_v1/RESULT.json'])
        result=json.loads((ROOT/f'qualification/{folder}_execution_v1/RESULT.json').read_bytes())
        need(result['status']=='PASS','completed focused functional qualification')
    files.extend(str(p.relative_to(ROOT)) for p in sorted((ROOT/'qualification').glob('*.py')))
    draft['preparation_evidence_pins']={n:pin(ROOT/n) for n in files}
    for item in draft['raw_input_pins'].values():need(pin(item['path'])==item,'original frozen input pin')
    for item in draft['dependency_pins'].values():need(pin(item['path'])==item,'native dependency identity')
    closure=json.loads((ROOT/'dependencies/INSTALLED_DEPENDENCY_CLOSURE.json').read_bytes())
    need(len(closure['files'])==closure['files_count']==16425,'installed dependency inventory')
    for item in closure['files']:
        actual=pin(item['path'])
        need({k:actual[k] for k in ('bytes','sha256')}=={k:item[k] for k in ('bytes','sha256')},'full dependency closure unchanged')
    # Draft cannot admit science. A reviewed successor must carry explicit admission.
    protocol=save('PROTOCOL_FOR_REVIEW.json',draft)
    ready={'status':'PREPARATION_COMPLETE_REQUIRES_INDEPENDENT_REVIEW',
        'protocol':protocol,'scientific_key':draft['scientific_key'],'review_complete':False,
        'scientific_solver_calls':0,'scientific_BP_steps':0,'new_real_weight_candidates':0,
        'real_original_head_calls':0,'Fresh6_reads':0,'new_blind_reads':0,
        'synthetic_solver_calls_completed':1,'synthetic_Adam_updates_completed':2,
        'synthetic_autograd_backwards_completed':3,'synthetic_Torch_surrogate_forwards_completed':8,
        'synthetic_storage_coordinate_queries_completed':147,'fake_python_children_started':5,
        'source_count':len(source),'raw_input_roles':len(draft['raw_input_pins']),
        'installed_dependency_files':closure['files_count'],'installed_dependency_bytes':closure['total_bytes'],
        'common_array_byte_equality':equality,'qualified_source_delta':source_delta,
        'proposed_child_resources':draft['resources'],'sum_child_CPU_hard_seconds':273,
        'parent_overhead_separate':True,'actual_instance_R4_redundant_with_original_box':True,
        'storage_margin_shrinks_actual_common_domain':False,'exposure':'all2288 already exposed,17 not OOS',
        'freeze_preparation_CPU_seconds':time.process_time()-cpu,'freeze_preparation_wall_seconds':time.monotonic()-wall,
        'disk_free_bytes_at_freeze':shutil.disk_usage(ROOT).free,
        'completed_scientific_key_not_consumed':not (ROOT/'execution_v1').exists(),
        'dependency_binaries_not_in_small_evidence_zip':True}
    result=save('READY_FOR_INDEPENDENT_REVIEW.json',ready)
    print(json.dumps({'protocol':protocol,'ready':result,'source_count':len(source),
        'common_arrays_equal':len(same),'final_source_deltas':delta,'scientific_calls':0},sort_keys=True))

if __name__=='__main__':main()
