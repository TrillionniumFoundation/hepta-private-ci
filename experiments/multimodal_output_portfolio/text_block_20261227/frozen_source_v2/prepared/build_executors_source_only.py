"""Source construction only: literal inherited supervisor, explicit deltas."""
from pathlib import Path
import difflib

ROOT=Path('/workspace/scratch/29c21622cfa1/ndu_text_block_owner_v2_runner')
PRIOR=Path('/workspace/scratch/29c21622cfa1/ndu_missing_text_hard_head_profile_v2')

def put(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as out:out.write(text)

old=(PRIOR/'source/runner/run_missing_text.py').read_text()
new=old.replace('One frozen hard-text experiment','One frozen new-cohort T-block experiment')
replacements={
'("runner","research","legacy/runner","legacy/source","legacy/vendor","native")':'("runner","research","original_t","vendor")',
'"published-commit","native-binding-sha256"':'"published-commit","native-binding-sha256","cohort-binding-sha256"',
'("output","native-binding")':'("output","native-binding","cohort-binding")',
'"native_copy_admitted":False,':'"native_copy_admitted":False,"cohort_binding_received":False,',
'from mth_contract import RESOURCES,PROFILE':'from tb2_contract import RESOURCES,PROFILE',
'"ndu.missing-text.protocol.v1"':'"ndu.text-block.protocol.v2"',
'from mth_environment':'from tb2_environment',
'binding=json.loads(read(SOURCE/"bindings/HARD_REFERENCE_BINDING.json",65536))':'''cohort_raw=read(args.cohort_binding,65536)
        if identity(cohort_raw)["sha256"]!=args.cohort_binding_sha256:
            raise ValueError("Exact root-staged cohort binding; no synthesized target descriptor")
        write(out/"COHORT_BINDING.original.json",cohort_raw)
        binding=json.loads(cohort_raw); setup["cohort_binding_received"]=True''',
'from mth_meter import Meter':'from n4_meter import Meter\n        from tb2_counts import EXPECTED',
'from mth_study import run':'from tb2_study import study',
'from mth_artifacts import save_owners,readback as readback_all,summary':'from tb2_artifacts import save_T_owners,readback as readback_all,summary',
'meter=Meter(store)':'meter=Meter(store,pure_operations=tuple(EXPECTED)); meter.phase="T_v2"; meter.case="fixed_development_N2"',
'result,candidates,result_name=run(binding,str(SOURCE/"legacy"),str(out/"original_reference"),meter,native)':'result,result_name=study(SOURCE,args.source_manifest,binding,native,meter)',
'owners=save_owners(candidates,out);':'owners=save_T_owners(result,out);',
'"callbacks":meter.callbacks,"major":meter.major,"complete_result":result_name':'"complete_result":result_name',
'''summary(result,owners,readback,args.source_manifest,args.executor_manifest,
                              args.published_commit,work_seconds)''':'''summary(result,owners,readback,work_seconds,args.published_commit,
                              args.source_manifest,args.executor_manifest)''',
'"original_G_status":"FAILED","new_compile_runs":0':'"new_compile_runs":0,"new_encoder_calls":0,"all_inputs_development":True',
'preserve(out,out.parent/"science.original.zip",768<<20)':'preserve(out,out.parent/"science.original.zip",1024<<20)',
}
for a,b in replacements.items():
    if a not in new:raise ValueError('Expected original fragment absent: '+a)
    new=new.replace(a,b)
put(ROOT/'source/runner/run_text_block.py',new)
envold=(PRIOR/'source/runner/mth_environment.py').read_text()
envnew=envold.replace('source/"legacy/bindings/ENVIRONMENT_LOCK.json"','source/"bindings/ENVIRONMENT_LOCK.json"')
if envnew==envold:raise ValueError('Expected environment path fragment absent')
put(ROOT/'source/runner/tb2_environment.py',envnew)
put(ROOT/'INHERITED_CHILD_AND_ENVIRONMENT.patch',''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
    fromfile='qualified_missing_text_v2/run_missing_text.py',tofile='T_v2/run_text_block.py'))+
    ''.join(difflib.unified_diff(envold.splitlines(True),envnew.splitlines(True),
    fromfile='qualified_missing_text_v2/mth_environment.py',tofile='T_v2/tb2_environment.py')))
print('Wrote source text and precise deltas; zero imports or candidate execution')
