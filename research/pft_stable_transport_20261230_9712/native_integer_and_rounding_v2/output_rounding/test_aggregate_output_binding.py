"""Read-only public-receipt binding controls; zero old/new bound core calls."""
import copy
import hashlib
import json
from pathlib import Path
import resource
import time
import aggregate_output_runner as sut

ROOT=Path(__file__).resolve().parent
PRIOR=ROOT.parent/'all_kappa_storage_aggregate_v1/actual_v1'
INPUTS={'aggregate':(PRIOR/'AGGREGATE_RESULTS.public.json',41639,sut.INPUT_SHA['aggregate']),
        'operator':(PRIOR/'OPERATOR_COST.public.json',3025,sut.INPUT_SHA['operator'])}


def specification(doc,operator):
    report,out=doc['binding_report'],doc['output']
    return {'prior_request_sha256':operator['request_sha256'],'prior_protocol_sha256':doc['protocol_sha256'],
        'prior_pre_identity_ledger':{x['alias']:{'bytes':x['python_read_bytes'],'sha256':x['sha256']} for x in doc['file_read_ledger'] if not x['alias'].startswith('post:')},
        'parent_id':report['same_parent_id'],'artifact_sha256':copy.deepcopy(report['ten_artifact_sha256']),
        'dimensions':out['dimensions'],'squared_norms':copy.deepcopy(out['squared_norms']),
        'candidate_energy':out['candidate_stored_energy'],'candidate_u':out['candidate_u'],'ideal_all_lower':out['ideal_global_lower']}


def main():
    start=time.monotonic();cpu=time.process_time();files=[];docs={};specs={}
    source_paths=[ROOT/'aggregate_output_runner.py',Path(__file__)]
    source_before={p.name:{'bytes':len(p.read_bytes()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in source_paths}
    for role,(path,size,sha) in INPUTS.items():
        raw=path.read_bytes();assert len(raw)==size and hashlib.sha256(raw).hexdigest()==sha
        docs[role]=sut.strict_json(raw);specs[role]={'bytes':size,'sha256':sha};files.append({'role':role,'bytes':size,'sha256':sha})
    expected=specification(docs['aggregate'],docs['operator'])
    mutations=[('completed_public_receipts',None),
        ('reject_unknown_terminal',lambda a,o:o.__setitem__('terminal_unknown',True)),
        ('reject_unlinked_result_bytes',lambda a,o:o['artifacts']['AGGREGATE_RESULTS.public.json'].__setitem__('sha256','0'*64)),
        ('reject_changed_post_source',lambda a,o:next(x for x in a['file_read_ledger'] if x['alias'].startswith('post:')).__setitem__('sha256','0'*64)),
        ('reject_parent_identity',lambda a,o:a['binding_report'].__setitem__('same_parent_id','0'*64)),
        ('reject_ten_artifact_identity',lambda a,o:a['binding_report']['ten_artifact_sha256'].__setitem__('coefficients','0'*64)),
        ('reject_six_exact_norm_disagreement',lambda a,o:a['binding_report']['six_exact_norms_verified'].__setitem__('a0',{'numerator_hex':'0x0','denominator_hex':'0x1'})),
        ('reject_candidate_energy_disagreement',lambda a,o:a['binding_report'].__setitem__('candidate_energy_verified',{'numerator_hex':'0x0','denominator_hex':'0x1'})),
        ('reject_candidate_u_disagreement',lambda a,o:a['binding_report'].__setitem__('candidate_u_verified',{'numerator_hex':'0x1','denominator_hex':'0x1'})),
        ('reject_ideal_all_lower_disagreement',lambda a,o:a['binding_report'].__setitem__('L_all_recomputed',{'numerator_hex':'0x0','denominator_hex':'0x1'})),
        ('reject_old_transfer_promoted',lambda a,o:a['binding_report'].__setitem__('original_unmodified_lower_transfer_valid',True)),
        ('reject_incomplete_prior_core',lambda a,o:a['core_trace'].__setitem__('completed',False)),
        ('reject_noncanonical_fraction',lambda a,o:a['binding_report'].__setitem__('candidate_energy_verified',{'numerator_hex':'0x2','denominator_hex':'0x2'}))]
    cases=[]
    for name,mutate in mutations:
        a,o=copy.deepcopy(docs['aggregate']),copy.deepcopy(docs['operator'])
        if mutate is not None:mutate(a,o)
        work=dict.fromkeys(['checks_attempted','checks_completed','exact_records_attempted','exact_records_completed'],0)
        case={'name':name,'work':work,'expected':'completed' if mutate is None else 'rejected'}
        try:
            params=sut.validate_metadata(a,o,expected,specs,work)
            assert mutate is None and params['d']==768 and params['m']==764 and params['U']>0 and params['L']>0
            case.update(status='passed',outcome='completed')
        except sut.BindingError as error:
            case.update(status='passed' if mutate is not None else 'failed',outcome='rejected',error=str(error))
        except BaseException as error:case.update(status='failed',error_type=type(error).__name__,error=str(error))
        cases.append(case)
    for role,(path,size,sha) in INPUTS.items():
        raw=path.read_bytes();assert len(raw)==size and hashlib.sha256(raw).hexdigest()==sha
    source_after={p.name:{'bytes':len(p.read_bytes()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in source_paths}
    assert source_after==source_before
    result={'schema':'hepta.storage-output-rounding.new-binding-controls.v1','status':'passed' if all(c['status']=='passed' for c in cases) else 'failed',
        'cases':cases,'cases_attempted':len(cases),'cases_passed':sum(c['status']=='passed' for c in cases),'inputs':files,
        'source_before':source_before,'source_after':source_after,'source_and_input_identities_unchanged':True,
        'scope':'readonly validation of frozen public receipts plus in-memory mutated rejection cases; no old/new core execution',
        'old_core_calls':0,'new_core_calls':0,'NPZ_reads':0,'model_forwards':0,'candidate_constructions':0,
        'public_JSON_byte_reads':2*sum(x['bytes'] for x in files),
        'inner_cost':{'wall_seconds':time.monotonic()-start,'process_cpu_seconds':time.process_time()-cpu,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'qualification body excluding interpreter startup; whole child measured by wrapper'}}
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
