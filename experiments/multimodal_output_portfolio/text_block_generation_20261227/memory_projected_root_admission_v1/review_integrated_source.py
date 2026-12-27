"""Complete source comparison; no model or fixture imports."""
from pathlib import Path
import hashlib
import json

B=Path(__file__).resolve().parents[1];OUT=Path(__file__).resolve().parent
R=B/'runtime_hia_text_block_producer_v3r2';OLD=B/'runtime_hia_text_block_producer_v3'
checks=[]
def load(p):return json.loads(p.read_bytes())
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(n,v):
    checks.append({'name':n,'passed':bool(v)})
    if not v:raise AssertionError(n)

def main():
    packet=load(R/'SOURCE_PACKET.json')
    ss='e9fd22fe2af606191f0cb5327479a088d47d8b3ce6125bdc0704e6782dc77059'
    es='35302653c6662235db3ebdc2fc12f44552eb5039187a964bf18ac6d38b3d1a22'
    check('whole integrated packet',pin((R/'SOURCE_PACKET.json').read_bytes())=={'bytes':867112,'sha256':'7d5d65accf55f5e38fa6bd95c95d4023b663de5f92abd00011796bb1f5dd4b36'})
    total=0
    for folder,key,mname,expected in [('source','source_files','SOURCE_MANIFEST.json',ss),('execution','executor_files','EXECUTOR_MANIFEST.json',es)]:
        mf=load(R/folder/mname)['files']
        check(folder+' manifest',pin((R/folder/mname).read_bytes())['sha256']==expected)
        check(folder+' exact domain',set(packet[key])==set(mf)|{mname})
        for n,text in packet[key].items():
            raw=(R/folder/n).read_bytes();check(folder+'/'+n+' packet',text.encode()==raw)
            if n!=mname:check(folder+'/'+n+' pin',pin(raw)==mf[n])
            total+=1
    check('all69 members',total==69)
    changed=[]
    for folder in ('source','execution'):
        current={p.relative_to(R).as_posix():p for p in (R/folder).rglob('*') if p.is_file() and '__pycache__'not in p.parts}
        original={p.relative_to(OLD).as_posix():p for p in (OLD/folder).rglob('*') if p.is_file() and '__pycache__'not in p.parts}
        check(folder+' no removed files',set(original)<=set(current))
        changed.extend(n for n,p in current.items() if n not in original or p.read_bytes()!=original[n].read_bytes())
    allowed={'source/PROTOCOL.json','source/SOURCE_MANIFEST.json','source/SOURCE_PINS.json','source/THEORY_AND_CONTRACT_ZH.md','source/research/tb2_box_projection.py','source/research/tb2_training.py','execution/EXECUTOR_MANIFEST.json','execution/PLAN.json','execution/ROOT_COHORT_INPUT_BINDING.template.json','execution/ROOT_PUBLICATION.template.json'}
    check('exact reviewed integration delta',set(changed)==allowed)
    for n in ('source/vendor/a72g_typed.py','source/runner/tb2_artifacts.py','source/runner/run_text_block.py','execution/tb2_success.py'):
        check('qualified memory '+n,(R/n).read_bytes()==(OLD/n).read_bytes())
    for n in ('tb2_box_projection.py','tb2_training.py'):
        check('proved projection '+n,(R/'source/research'/n).read_bytes()==(B/'ndu_text_block_box_projection_v1/proposed'/n).read_bytes())
    protocol=load(R/'source/PROTOCOL.json');previous=load(OLD/'source/PROTOCOL.json')
    permitted={'candidate_postprocessing','memory_readback_revision','producer_revision','profile_root'}
    check('other whole protocol unchanged',{k:v for k,v in protocol.items() if k not in permitted}=={k:v for k,v in previous.items() if k not in permitted})
    plan=load(R/'execution/PLAN.json')
    check('same original resources',plan['resources']==protocol['resources']==load(OLD/'execution/PLAN.json')['resources'])
    check('same scientific counts',plan['expected_counts']=={'named_calls':1208,'snapshots':647,'captures':3063,'events':2,'frames':3065})
    post=protocol['candidate_postprocessing']
    check('explicit owner and true cost',post['actual_owner_from']=='proposal_check.projected_x' and all(post[k] for k in ['all_original_Fraction_margins_checked_after_projection','gamma_word_unchanged','original_solver_return_unchanged','internal_work_is_not_free','hard_generation_and_scoring_still_required']))
    cohort=load(R/'metadata/ROOT_COHORT_INPUT_BINDING.proposed.json');old=load(B/'root_T_source_review_v2/ROOT_COHORT_INPUT_BINDING.json')
    check('same actual cohort and historical staging',{k:v for k,v in cohort.items() if k!='source_manifest_sha256'}=={k:v for k,v in old.items() if k!='source_manifest_sha256'} and cohort['source_manifest_sha256']==ss)
    check('prior pure and projection accepted',load(OUT/'PURE_AND_PEER_RESULT.json')['passed'] and load(B/'root_T_projection_review_v1/RESULT.json')['passed'])
    result={'schema':'ndu.T.integrated-source-root-review.v3r2','passed':True,'checks':len(checks),'source_and_executor_members':total,'changed_from_memory_only':sorted(changed),'source_manifest_sha256':ss,'executor_manifest_sha256':es,'scientific_counts':plan['expected_counts'],'resources':plan['resources'],'new_model_LP_native_codec_target_calls':0,'same_known_development_cohort':True,'actual_complete_T_memory_and_quality_pending':True,'source_review':'Root read complete integration patch, executor, preparer and input bindings; unchanged code traced to reviewed predecessors'}
    (OUT/'INTEGRATED_SOURCE_CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n')
    (OUT/'INTEGRATED_SOURCE_RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
