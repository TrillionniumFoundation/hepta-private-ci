"""No-data qualification for the actual canonical-binding and callable ABI."""
from pathlib import Path
import argparse,ast,copy,inspect,os,sys,time,traceback
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from new7_s_common import *


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--source-sha',required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args()
    if (Path(__file__).resolve()!=SOURCE/'qualify_source_only.py'
            or a.output!=ROOT/'source_api_qualification_v1'
            or any(x.is_symlink() for x in (a.output,*a.output.parents))):
        raise ValueError('Exact isolated source-only qualification')
    os.umask(0o077);a.output.mkdir(mode=0o700,exist_ok=False)
    began=time.monotonic();state=None;checks=[]
    try:
        state=source_state(a.source_sha)
        for name in state['own']:
            if name.endswith('.py'):
                ast.parse(read(SOURCE/name,1<<20).decode('utf-8'),filename=name)
        checks.append('every frozen Python source AST')
        reg,_=registration();original=copy.deepcopy(reg)
        generation={'closure':{'cohort_weights':copy.deepcopy(reg['cohort_weights']),
            'episodes':EPISODES,'participants':PARTICIPANTS,
            'inputs':{b['episode_id']:{'observation_identity':b['observation_identity']}
                      for b in reg['cohort_weights']}}}
        derived,conversion=derived_cohort_binding(reg,generation)
        if (reg!=original or conversion['original_cohort_identity']==conversion['derived_cohort_identity']
                or any(type(b['numerator']) is not int or type(b['denominator']) is not int for b in derived)):
            raise ValueError('Separate exact-int binding without modifying original registration')
        checks.append('actual registered canonical strings converted with both identities')
        for field,value in (('numerator',1),('denominator','08')):
            bad=copy.deepcopy(reg);bad['cohort_weights'][0][field]=value
            altered=copy.deepcopy(generation);altered['closure']['cohort_weights']=copy.deepcopy(bad['cohort_weights'])
            try:derived_cohort_binding(bad,altered)
            except ValueError:pass
            else:raise ValueError('Noncanonical original representation accepted')
        mismatch=copy.deepcopy(generation)
        mismatch['closure']['inputs'][EPISODES[0]]['observation_identity']='0'*64
        try:derived_cohort_binding(reg,mismatch)
        except ValueError:pass
        else:raise ValueError('Observation substitution accepted')
        checks.append('noncanonical type/spelling and changed observation rejected')
        from new7_readback import verify_row
        from n7_native import FreshFour
        from n7_targets import ReleaseOnce
        for function,names in (
            (scoring.score_row,('name','row','targets','fees','adapter','recorder')),
            (scoring.aggregate,('completed_by_episode','cohort_binding','recorder')),
            (verify_row,('item','name','observation','root','sha','reg')),
            (FreshFour.__init__,('self','binding','recorder','before_compute')),
            (ReleaseOnce.__init__,('self','binding','public_binding','admission','recorder'))):
            if tuple(inspect.signature(function).parameters)!=names:
                raise ValueError('Pinned actual callable ABI differs')
        checks.append('real callable signatures match the new wrapper')
        binding_path=GR_ROOT/'G_R_FROZEN_BINDINGS_v1/READBACK_BINDING.json'
        fixed_binding={'bytes':1935,'sha256':'79d08f65fe9f58dd257fe2342898c537d5434a9463875b2bd94476cd52c21cbb'}
        binding=parse(read(binding_path,1<<20,fixed_binding))
        original_R=parse(external(binding['result'],16<<20))['study']
        if (original_R['passed'] is not True
                or original_R['registration_identity']!=digest(reg)
                or original_R['source_manifest_sha256']!=GR_SHA):
            raise ValueError('Only the already completed registered R metadata')
        original_proofs={};proof_index={};proof_inputs=[]
        for i,e in enumerate(EPISODES):
            original_proofs[e]={};proof_index[e]={}
            for name in scoring.CANDIDATES:
                source_pin=original_R['rows'][e][name]['readback']
                raw=external(source_pin,16<<20);value=parse(raw)
                if value['passed'] is not True:
                    raise ValueError('Actual complete existing row proof')
                retained=keep_complete_proof(a.output/('PROOF_%02d_%s.json'%(i,name)),value)
                if (external(retained,16<<20)!=raw
                        or retained['bytes']!=source_pin['bytes']
                        or retained['sha256']!=source_pin['sha256']):
                    raise ValueError('Every complete proof round-trips all original bytes')
                original_proofs[e][name]=value;proof_index[e][name]=retained
                proof_inputs.append(source_pin)
        try:project(original_proofs)
        except ValueError as exc:
            if str(exc)!='Bounded compact public projection, never a full endpoint graph':raise
        else:raise ValueError('The actual old whole-proof overflow was not reproduced')
        projected=project(proof_index)
        if len(projected)!=7 or sum(len(v) for v in projected.values())!=14:
            raise ValueError('All fourteen immutable full-proof references retained')
        retention_check={'passed':True,'fixed_R_binding':{'path':str(binding_path),**fixed_binding},
            'R_result_original':binding['result'],'proof_metadata_inputs':proof_inputs,
            'complete_proof_outputs':projected,'complete_raw_proofs_round_tripped':14,
            'old_combined_proof_projection_rejected':True,'separate_index_projection_passed':True,
            'new_target_public_payload_model_codec_native_score_calls':0}
        checks.append('actual14 R metadata proofs keep complete bytes separately; compact index fits unchanged cap')
        current=source_state(a.source_sha)
        if current!=state:
            raise ValueError('Complete source closure changed')
        result={'schema':'ndu.new7.S.source-only-qualification.v1','passed':True,
            'source_manifest_sha256':a.source_sha,'checks':checks,
            'canonical_conversion':conversion,'source_before_after_equal':True,
            'new_target_or_public_data_reads':0,'new_science_calls':0,
            'target_admission_generation_native_score_API_called':False,
            'registration_source_metadata_reads_disclosed':True,
            'prior_R_proof_metadata_reads_disclosed':True,'proof_retention_qualification':retention_check,
            'conditional_actual_G_R_T_and_S_normal_still_required':True,
            'elapsed_seconds':time.monotonic()-began}
        save(a.output/'RESULT.json',result)
        print({'passed':True,'checks':len(checks),'new_science_calls':0},flush=True)
        return 0
    except BaseException as exc:
        save(a.output/'FAILED.json',{'type':type(exc).__name__,'message':str(exc),
            'traceback':traceback.format_exc(),'checks_completed':checks,
            'new_target_or_public_data_reads':0,'new_science_calls':0})
        raise


if __name__=='__main__':
    raise SystemExit(main())
