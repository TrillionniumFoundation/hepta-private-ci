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
        current=source_state(a.source_sha)
        if current!=state:
            raise ValueError('Complete source closure changed')
        result={'schema':'ndu.new7.S.source-only-qualification.v1','passed':True,
            'source_manifest_sha256':a.source_sha,'checks':checks,
            'canonical_conversion':conversion,'source_before_after_equal':True,
            'new_target_or_public_data_reads':0,'new_science_calls':0,
            'target_admission_generation_native_score_API_called':False,
            'registration_source_metadata_reads_disclosed':True,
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
