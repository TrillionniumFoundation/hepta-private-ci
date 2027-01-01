"""Metadata/source copies only; never open hidden/Q/teacher/parameter payloads."""
from pathlib import Path
import ast
import hashlib
import json
import os

BASE=Path('/workspace/scratch/0b80cd98f64f')
OUT=BASE/'belief49_shared_head_feasibility_v1'
REMOTE='/home/qian-qi/wsp0b80-b49-shared-head-feasibility-v1'
OLD=BASE/'belief49_filtered_teacher_realization_v1'
REF=BASE/'belief49_saved_reference_read_v1/metadata_v2'
RECOVERED='/home/qian-qi/wsp0b80-belief49-saved-reference-mask-read-v2'


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read(path,expected=None,cap=1<<20):
    assert path.is_file() and not path.is_symlink() and path.stat().st_size<=cap
    raw=path.read_bytes()
    assert len(raw)<=cap and (expected is None or pin(raw)==expected)
    return raw


def write(path,raw):
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    assert path.read_bytes()==raw


def main():
    meta=OUT/'metadata';meta.mkdir(mode=0o700)
    spec={
      'PRECHECK_INDEX.json':(OLD/'INPUT_INDEX_FROZEN.json',237851,'a716601b8a2593d6bd30ee2550cb383fb84a61a0f1595568d1687ac18b37249c'),
      'PRECHECK_RESULT.json':(OLD/'downloaded_output/RESULT.json',3149,'e3ec7407b7c440c453f5018d96c719df072c98597bbf66f6b6896417ad08a3b7'),
      'PRECHECK_AGGREGATE.json':(OLD/'downloaded_output/ANALYSIS_AGGREGATE.private.json',72440,'46d50ac898461fab557044562f0d1e3461c222a5398999ac3b27f42d8ce54fa1'),
      'PRECHECK_MANIFEST.json':(OLD/'downloaded_output/OUTPUT_MANIFEST.json',49009,'a3c6b0e8e1351631c524dcbabb4f2f95181590649e140a7a1259043d7872cad7'),
      'PRECHECK_PROTOCOL.json':(OLD/'execution_review_v1/PRECHECK_PROTOCOL_FROZEN.json',8316,'2fc0cc3aac4178e92ac546fc7862b864f23b711f6a2e3acb7f697d7a82328e60'),
      'REFERENCE_SEAL.json':(REF/'downloaded/SEALED_PARAMETERS.json',5495,'6b5bdd12dec92c9bec8534f46bcd162752eacc490dbcaf3852fdf71ede68671f'),
      'REFERENCE_RECOVERY_RESULT.json':(REF/'downloaded/SAVED_REFERENCE_MASK_RESULT.json',78529,'bf6e6267b6eba7f94b6eb221029467f04cca435bc33d0de0d2ede5ed906db7af'),
      'ORIGINAL_NUMERIC_PROFILE.json':(BASE/'belief49_safe_projection_v1/ORIGINAL_NUMERIC_PROFILE.json',1547,'184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8')}
    extra={
      'PRECHECK_H_TERMINAL.json':OLD/'execution_review_v1/H_ORIGINAL_TERMINAL.json',
      'REFERENCE_H_STATUS.json':REF/'ORIGINAL_STATUS.json',
      'REFERENCE_H_LOGS.json':REF/'ORIGINAL_LOGS.json',
      'REFERENCE_RECOVERY_MANIFEST.json':REF/'downloaded/RECOVERY_OUTPUT_MANIFEST.json'}
    buffers={};refs={};origins={}
    for name,(path,size,sha) in spec.items():
        buffers[name]=read(path,dict(bytes=size,sha256=sha));origins[name]=str(path)
    for name,path in extra.items():buffers[name]=read(path);origins[name]=str(path)
    for name,raw in buffers.items():
        write(meta/name,raw);refs[name]=dict(path=REMOTE+'/metadata/'+name,**pin(raw))
    old=json.loads(buffers['PRECHECK_INDEX.json']);agg=json.loads(buffers['PRECHECK_AGGREGATE.json'])
    manifest={r['path']:r for r in json.loads(buffers['PRECHECK_MANIFEST.json'])}
    assert len(old['cases'])==len(agg['cases'])==177 and old['states']==76984
    assert agg['complete'] and agg['teacher']=='filtered_direct_belief49'
    assert agg['counts']['teacher_support_states']==1236 and agg['groups']['empty_groups']==0
    cases=[]
    for i,(case,summary) in enumerate(zip(old['cases'],agg['cases'])):
        assert case['ordinal']==summary['ordinal']==i and case['case_id']==summary['case_id']
        assert case['states']==summary['states'] and case['split']==summary['split']
        report=summary['output'];saved=manifest[report['path']]
        assert all(saved[k]==report[k] for k in ('path','bytes','sha256'))
        cases.append({**{k:case[k] for k in ('ordinal','output_name','case_id','group','split','states')},
            'support_states':summary['support_states'],'positive_edges':summary['positive_edges'],
            'roles':{'precheck_report':report,'hidden48':case['roles']['hidden48'],
                     'parent_q6':case['roles']['parent_q6']},
            'original_teacher_reference_only':case['roles']['teacher'],
            'original_own_reference_only':case['roles']['own']})
    bodies={
      'parent':dict(path=RECOVERED+'/ORIGINAL_PARENT_BODY196.f64le',bytes=1568,
          sha256='f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033'),
      'reference':dict(path=RECOVERED+'/REFERENCE_BELIEF_BODY196.f64le',bytes=1568,
          sha256='2f91bb2fce687b09fdf4a07fac09275f8d9ddd00a58ac576f16ecea77982cb49')}
    recovery=json.loads(buffers['REFERENCE_RECOVERY_RESULT.json'])
    assert all(recovery[role+'_body']=={k:ref[k] for k in ('bytes','sha256')} for role,ref in bodies.items())
    selected=[ref for c in cases for ref in c['roles'].values()]+list(bodies.values())
    assert len(selected)==533 and len({r['path'] for r in selected})==533
    index=dict(schema='hepta.b49-shared-head-input-index.v1',status='METADATA_ONLY_NOT_EXECUTED',
        teacher='filtered_direct_belief49',worlds=177,states=76984,support_states=1236,
        all_worlds_previously_exposed=True,cases=cases,metadata=refs,bodies=bodies,
        precheck_job='1a29e500b3e-d253-b2d2',reference_recovery_job='1a29cb0f120-d253-8ab6',
        selected_payload_files=len(selected),selected_payload_bytes=sum(r['bytes'] for r in selected),
        read_roles=['precheck_report','hidden48','parent_q6','parent_body','reference_body'],
        own_graph_and_teacher_bytes_not_reopened=True,positive_support_reused_not_recomputed=True,
        parameter_contract=dict(mutable=list(range(144,192))+[195],protected_count=147,
            rho_squared='7473634191514381335401/18889465931478580854784',active_heads=[False,False,False,True]),
        metadata_source_paths=origins)
    encoded=(json.dumps(index,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    write(OUT/'INPUT_INDEX_DRAFT.json',encoded)
    dependencies={
      'bounded_io.py':OLD/'bounded_io.py','exact_budget.py':OLD/'exact_budget.py',
      'predecessor_checks.py':OLD/'predecessor_checks.py','terminal_action_interval.py':OLD/'terminal_action_interval.py',
      'dual_projection.py':BASE/'belief49_safe_projection_v1/dual_projection.py',
      'cached_program.py':BASE/'belief49_safe_projection_v1/cached_program.py',
      'numeric_profile.py':BASE/'belief49_safe_projection_v1/numeric_profile.py',
      'joint_deploy.original.py':BASE/'belief49_safe_projection_v1/joint_deploy.original.py'}
    copied=[]
    for name,path in dependencies.items():
        raw=read(path);ast.parse(raw,filename=str(path));write(OUT/name,raw)
        copied.append(dict(name=name,origin=str(path),**pin(raw)))
    write(OUT/'REUSED_SOURCE_PINS.json',(json.dumps(copied,indent=2)+'\n').encode())
    print(json.dumps(dict(index=pin(encoded),metadata_files=len(refs),payload_files=len(selected),
        payload_bytes=index['selected_payload_bytes'],copied_source_files=len(copied),
        actual_payload_reads=0,new_BFS=0,new_matrix=0,new_solver=0,new_model=0)))


if __name__=='__main__':main()
