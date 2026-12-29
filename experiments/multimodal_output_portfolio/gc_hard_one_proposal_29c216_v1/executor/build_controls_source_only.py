"""Author-time metadata builder. AST literals only; never imports candidate modules."""
from pathlib import Path
import ast, json, operator, os

def main():
    root=Path(__file__).resolve().parent.parent
    tree=ast.parse((root/'source/gh_contract.py').read_bytes())
    env={}
    ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,
         ast.Div:operator.truediv,ast.LShift:operator.lshift}
    def literal(n):
        if isinstance(n,ast.Constant):return n.value
        if isinstance(n,ast.Name):return env[n.id]
        if isinstance(n,(ast.List,ast.Tuple)):
            a=[literal(x) for x in n.elts];return tuple(a) if isinstance(n,ast.Tuple) else a
        if isinstance(n,ast.Dict):return {literal(k):literal(v) for k,v in zip(n.keys,n.values)}
        if isinstance(n,ast.BinOp) and type(n.op) in ops:return ops[type(n.op)](literal(n.left),literal(n.right))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='list' and len(n.args)==1:
            return list(literal(n.args[0]))
        raise ValueError('Metadata literal outside fixed grammar')
    for n in tree.body:
        if not isinstance(n,ast.Assign):continue
        try:v=literal(n.value)
        except (ValueError,KeyError):continue
        for t in n.targets:
            if isinstance(t,ast.Name):env[t.id]=v
            elif isinstance(t,ast.Tuple):
                for a,b in zip(t.elts,v):env[a.id]=b
    funcs={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    matrix=literal(funcs['matrix'].body[0].value)
    resources=literal(funcs['resources'].body[0].value)
    def put(name,value):
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
        raw=(json.dumps(value,ensure_ascii=True,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        if p.read_bytes()!=raw:raise OSError('Metadata full readback')
    base=env['ROOT'];source=env['SOURCE_ROOT'];out=env['OUTPUT_ROOT'];key=env['KEY']
    pin=lambda path=None:{'path':path,'bytes':None,'sha256':None}
    threads={'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
    def normal(args,suffix,wall,memory):
        return {'host':'rog','executable':'/usr/bin/python3.14','args':args,'cwd':base,
            'env':threads,'timeout_seconds':wall,'memory_max_bytes':memory,
            'cpu_quota_percent':100,'nice':15,'idempotency_key':key+suffix}
    args=['-I','-B','-u',source+'/source/run_once.py','--root',source,'--source-sha',None,
          '--binding',base+'/ROOT_BINDING.original.json','--binding-sha',None,'--output',out]
    put('templates/NORMAL_SCIENCE_REQUEST.template.json',normal(args,'',env['NORMAL_WALL'],env['ADDRESS_SPACE']))
    args=['-I','-B','-u',source+'/source/verify_saved.py','--root',source,'--source-sha',None,
          '--binding',base+'/SAVED_READER_BINDING.original.json','--binding-sha',None,
          '--output',base+'/saved_readback_first_v1']
    put('templates/NORMAL_SAVED_READER_REQUEST.template.json',normal(args,'-saved-readback',3900,env['READBACK_AS']))
    args=['-I','-B','-u',source+'/executor/preflight.py','--root',source,'--source-sha',None,
          '--future-output-parent',base,'--output',base+'/preflight_first_v1']
    put('templates/NORMAL_PREFLIGHT_REQUEST.template.json',normal(args,'-preflight',80,256<<20))
    args=['-I','-B','-u',base+'/prepare_install.py','--archive',base+'/SOURCE_ORIGINALS.zip',
          '--archive-bytes',None,'--archive-sha',None,'--source-sha',None,
          '--destination',source,'--report-dir',base+'/source_install_first_v1']
    put('templates/NORMAL_SOURCE_INSTALL_REQUEST.template.json',normal(args,'-source-install',80,256<<20))
    upstream={}
    for p in ('producer','reader'):
        upstream[p+'_job_id']=None
        upstream[p+'_representation']=None;upstream[p+'_start_representation']=None
        for n in ('request','start','status','logs','binding'):upstream[p+'_'+n]=pin()
    upstream.update(producer_receipt=pin(),reader_result=pin(),reader_return=pin())
    root_binding={'schema':'ndu.gc-hard.root-binding.v1','profile':env['PROFILE'],
        'source_manifest_sha256':None,'normal_key':key,'output_root':out,'resources':resources,
        'publication_commit':None,'root_review':pin(base+'/ROOT_REVIEW.original.json'),
        'gc_actual':upstream,'no_retry':True,'automatic_adoption':False,
        'study_scope':'exposed-N2-one-SSE-proposal-hard-acceptance'}
    put('templates/ROOT_BINDING.template.json',root_binding)
    review={'schema':'ndu.gc-hard.root-review.v1','source_manifest_sha256':None,
        'publication_commit':None,'source_review_passed':False,'one_candidate_authorized':False,
        'actual_environment_and_resources_admitted':False,
        'old_exposed_three_exports_authorized_after72':False,
        'same_key_existing_attempts_reconciled':False,'new_private_target_source_authorized':False,
        'preflight':pin(base+'/preflight_first_v1/RESULT.json'),
        'not_actual':True,'same_key_history_scope':'Only actual root investigation may fill this gate',
        'new_holdout_or_global_first_run_claim':False}
    put('templates/ROOT_REVIEW.template.json',review)
    rb={'schema':'ndu.gc-hard.saved-input.v1','source_manifest_sha256':None,
        'normal':{'job_id':None,**{n:pin() for n in ('request','start','status','logs')},
            'representation':None,'start_representation':None},'output_root':out,
        'run_binding':pin(base+'/ROOT_BINDING.original.json'),'receipt':pin(out+'/RECEIPT.json'),
        'archive_report':pin(out+'/ARCHIVE_REPORT.json'),'archive':pin(out+'/ORIGINALS.zip')}
    put('templates/SAVED_READER_BINDING.template.json',rb)
    put('templates/ACTUAL_STATE.template.json',{'profile':env['PROFILE'],
        'source_only':True,'installation':None,'preflight':None,'upstream_gc_actual':None,
        'science_normal':None,'science_result':None,'saved_reader_normal':None,
        'saved_reader_result':None,'acceptance':None,'global_adoption':None,'scientific_calls':0})
    put('metadata/EXPECTED_MATRIX.json',{'schema':'ndu.gc-hard.fixed-matrix.v1','matrix':matrix,
        'actual':None,'source_AST_literals_only':True,'input_recorder_calls':65,'checkpoint_recorder_calls':61,
        'codec_recorder_calls_per_endpoint':396,'new_hard_payloads':144,
        'native_command_order':['HELLO']+['LINEARIZE']*16+['VJP']*8+['LINEARIZE']*8+['QUIT'],
        'source_build_does_not_execute_matrix':True})
    put('metadata/RESOURCE_CONSTANTS.json',{'schema':'ndu.gc-hard.resources.v1','resources':resources,
        'actual_peak_or_completion':None,'static_caps_not_observed_usage':True})
    put('metadata/EXECUTION_ORDER.json',{'schema':'ndu.gc-hard.execution-plan.v1',
        'source_install_normal_key':key+'-source-install','preflight_normal_key':key+'-preflight',
        'science_normal_key':key,'reader_normal_key':key+'-saved-readback',
        'required_prior_actual_gc_source':env['GC_SOURCE'],
        'prior_gc_producer_and_independent_reader_must_both_succeed':True,
        'root_solo_scientific_launcher':True,'current_execution':None,
        'old_target_bodies_deferred_until_new_complete72':True,'automatic_retry':False})
    print(json.dumps({'metadata_only':True,'candidate_imports':0,'scientific_calls':0,
        'templates':8,'matrix_and_resource_literals_written':True},sort_keys=True))

if __name__=='__main__':main()
