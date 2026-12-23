"""One source-authorized checker-only recovery over saved batch outputs.
No build, native-driver invocation, network, model evaluation, DP or new seed.
The reviewed original owner is imported only for pin, process and archive
helpers. Its main/build/registry paths are never called.
"""
import time
ENTRY_WALL = time.monotonic()
import sys
import ctypes
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import shutil
import signal
import traceback

HELPER_SHA = '99bb1bd5ca652830da3c80c44a04cdc148cd70f8c3acd518ce6fa81708929326'
CHILD_BASE = resource.getrusage(resource.RUSAGE_CHILDREN)
CHILD_CPU_BASE = CHILD_BASE.ru_utime + CHILD_BASE.ru_stime

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def usage():
    own = resource.getrusage(resource.RUSAGE_SELF)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    waited = child.ru_utime + child.ru_stime - CHILD_CPU_BASE
    need(waited >= 0, 'waited child CPU went backward')
    return {'owner_CPU_seconds':own.ru_utime+own.ru_stime,
            'waited_child_CPU_seconds':waited,
            'combined_CPU_seconds':own.ru_utime+own.ru_stime+waited,
            'owner_wall_seconds':time.monotonic()-ENTRY_WALL}

def watchdog(signum, frame):
    raise TimeoutError('35-second entry-based owner watchdog; acceptance remains 30 seconds')

def main():
    H = None; output = None; reserve = None; reserve_owned = False
    failure = None; archive = None
    result = {'schema':1,'complete':False,'status':'FAILED_RETAINED',
              'new_build_native_driver_NN_Q_DP_optimizer_seed_calls':0,
              'source_audited_child_schedule':['CHECKER_RECOVERY'],
              'original_failed_owner_is_not_reclassified':True,
              'unknown_prior_recovery_or_training_cost_is_not_zero':True,
              'escaped_or_unobservable_descendants_proved_absent':False,
              'acceptance':{'checker_CPU':5,'checker_wall':20,'owner_CPU':10,'owner_wall':30},
              'watchdog_wall':35}
    try:
        need(len(sys.argv) == 4, 'owner RECOVERY_PROTOCOL SHA OUTPUT_NEW')
        need(sys.flags.optimize == 0 and sys.version_info[:3] == (3,14,4), 'fixed unoptimized Python profile')
        pp = Path(sys.argv[1]).resolve(); root = pp.parent
        helper_path = root/'owner_helpers.py'; helper_raw = helper_path.read_bytes()
        need(sha(helper_raw) == HELPER_SHA and len(helper_raw) == 23156, 'reviewed original helper module identity')
        spec = importlib.util.spec_from_file_location('retained_batch_owner_helpers', helper_path)
        H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
        raw = H.ordinary(pp); need(sha(raw) == sys.argv[2], 'frozen recovery protocol')
        p = H.exact_json(raw)
        need(p['status'] == 'FROZEN_AFTER_PARENT_REVIEW' and p['checker_only_execution_authorized'] is True,
             'explicit checker-only authorization')
        need(p['new_build_NN_Q_DP_optimizer_seed_calls'] == 0 and p['fresh_n'] is None and p['population_CI_enabled'] is False,
             'no new scientific execution or inference scope')
        need(p['budgets'] == {'checker_CPU':5,'checker_wall':20,'owner_CPU':10,'owner_wall':30,'watchdog_wall':35},
             'fixed checker recovery budgets')
        result['recovery_protocol'] = {'bytes':len(raw),'sha256':sha(raw)}
        remaining = 35-(time.monotonic()-ENTRY_WALL); need(remaining > 0, 'entry deadline')
        signal.signal(signal.SIGALRM, watchdog); signal.setitimer(signal.ITIMER_REAL, remaining)
        need(not H.own_children(), 'no foreign initial child')
        libc = ctypes.CDLL(None, use_errno=True)
        need(libc.prctl(36,1,0,0,0) == 0, 'own-child subreaper capability')
        H.ISOLATION_ESTABLISHED = True
        need(not H.own_children(), 'isolated own child family')
        need(root.stat().st_dev == p['storage']['st_dev'] == 66306, 'authorized AI395 storage device')
        free = shutil.disk_usage(root).free
        need(free >= 2*(1 << 30), 'actual two GiB free storage admission')
        candidate = Path(sys.argv[3])
        need(candidate.parent.resolve() == root and not candidate.exists(), 'new output directly below recovery root')
        candidate.mkdir(); output = candidate
        reserve = output/'FAILURE_RECEIPT_RESERVE.bin'
        reserve_raw = hashlib.shake_256(b'hepta.batch19.checker-recovery.reserve.v1').digest(1 << 20)
        H.write_bytes(reserve, reserve_raw); reserve_owned = True
        result['storage'] = {'st_dev':root.stat().st_dev,'free_before_setup':free,
                             'reserve_bytes':len(reserve_raw),'reserve_sha256':sha(reserve_raw)}
        H.write_bytes(output/'PROTOCOL_FROZEN.json', raw)
        need(Path(__file__).resolve() == H.relative(root,p['owner_source']['path']).resolve(), 'execute exact frozen owner path')
        H.verify_pin(root,p['owner_source'])
        sources = H.exact_json(H.verify_pin(root,p['source_manifest']))
        for pin in sources['files']:
            H.verify_pin(root,pin)
        old_pp = Path(p['original_protocol']['path'])
        old_raw = H.ordinary(old_pp)
        need(len(old_raw) == p['original_protocol']['bytes'] and sha(old_raw) == p['original_protocol']['sha256'], 'original authority identity')
        old = H.exact_json(old_raw); old_root = old_pp.parent
        need(old['status'] == 'FROZEN_AFTER_PARENT_REVIEW', 'original source remains frozen')
        original_source_manifest = H.exact_json(H.verify_pin(old_root,old['source_manifest']))
        for pin in original_source_manifest['files']:
            H.verify_pin(old_root,pin)
        input_raw = H.verify_pin(old_root,old['prepared_inputs_manifest'])
        input_path = H.relative(old_root,old['prepared_inputs_manifest']['path'])
        inputs = H.exact_json(input_raw)
        for pin in inputs['all_files']:
            H.verify_pin(input_path.parent,pin)
        need(len(inputs['models']) == 19 and [(w['world'],w['states']) for w in inputs['worlds']] == [('IID_003',334),('OOD_006',239)],
             'unchanged fixed model and graph schedule')
        saved_root = Path(p['saved_actual_root'])
        need(saved_root == old_root/'actual_v1', 'only original v2 actual namespace')
        old_files = H.exact_json(H.verify_pin(root,p['saved_actual_file_manifest']))
        need(len(old_files['files']) == 165 and old_files['archive_members'] == 163, 'complete preserved old actual file set')
        for pin in old_files['files']:
            H.verify_pin(saved_root,pin)
        old_zip = H.ordinary(saved_root/'COMPLETE_OR_FAILED_PRIVATE.zip')
        need(len(old_zip) == 908878 and sha(old_zip) == old_files['archive_sha256'] == p['saved_failure_archive_sha256'],
             'complete old failure archive retained unchanged')
        old_owner = H.exact_json(H.ordinary(saved_root/'OWNER_RESULT.json'))
        old_driver = H.exact_json(H.ordinary(saved_root/'driver/DRIVER_RESULT.json'))
        need(old_owner['complete'] is False and old_owner['status'] == 'FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED',
             'old owner remains failed')
        need(old_driver['complete'] is True and old_driver['status'] == 'COMPLETE_TWO_OLD_WORLDS_ALL19_AND_FIVE_METADATA_NEGATIVES',
             'only already completed native observations are reusable')
        result['original_v2_owner_retained_status'] = old_owner['status']
        result['original_v2_acceptance_cost'] = old_owner['cost_through_all_substantive_hashing_and_archive_readback']
        prior_v1 = H.exact_json(H.verify_pin(root,p['prior_v1_owner_result']))
        need(prior_v1['complete'] is False, 'original first build failure retained')
        result['prior_v1_acceptance_cost'] = prior_v1['cost_through_all_substantive_hashing_and_archive_readback']
        py = old['executables']['python']; pyraw = H.ordinary(Path(py['path']))
        need(len(pyraw) == py['bytes'] and sha(pyraw) == py['sha256'] and Path(sys.executable).resolve() == Path(py['path']).resolve(),
             'actual qualified Python executable bytes')
        elf = saved_root/'bin/hepta-batch19-qualification'
        H.verify_pin(saved_root,p['saved_driver_result'])
        result['old_driver_result'] = p['saved_driver_result']
        H.write_json(output/'READ_ONLY_BINDING.json',{'original_protocol':p['original_protocol'],
                         'inputs_sha256':sha(input_raw),'old_actual_manifest':p['saved_actual_file_manifest'],
                         'failure_archive_sha256':sha(old_zip),'new_native_calls':0})
        env = {'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC'}
        checker = H.relative(root,p['checker_source']['path'])
        argv = [py['path'],'-I','-B',str(checker),str(old_pp),sha(old_raw),str(input_path),
                str(saved_root/'driver'),str(elf),str(output/'checker'),str(pp),sys.argv[2]]
        result['checker'] = H.stage('CHECKER_RECOVERY',argv,root,env,output,20,5)
        check_raw = H.ordinary(output/'checker/CHECK_RESULT.json'); check = H.exact_json(check_raw)
        cost = H.exact_json(H.ordinary(output/'checker/CHECK_COMPLETE_COST.json'))
        need(check['complete'] is True and check['status'] == 'PASS_ALL38_ORIGINAL_Q_JSON_POLICY_EXACT_VALUES_AND_CONTROLS',
             'complete independent checker')
        need(check['protocol_sha256'] == sha(old_raw) and check['recovery_protocol_sha256'] == sha(raw) and check['inputs_sha256'] == sha(input_raw),
             'original versus recovery authority identities remain distinct')
        need((check['complete_models_checked'],check['exact_values_compared'],check['q_words_compared']) == (38,10887,32661),
             'complete fixed scientific comparisons')
        need((check['legacy_projection_groups_checked'],check['ordinary_full_reference_groups_checked'],
              check['retained_corrupted_binary_action_words'],check['old_Q_only_argmax_rows_checked']) == (24,12,2976,10314),
             'all predeclared reference defects explicitly accounted for')
        need(len(check['negative_controls']) == 5 and check['codec_controls']['positive_roundtrip'] is True and
             len(check['codec_controls']['negative_controls']) == 16, 'complete fixed negative controls')
        need(cost['result'] == {'bytes':len(check_raw),'sha256':sha(check_raw)} and cost['status'] == check['status'] and
             all(type(cost[k]) in (int,float) and math.isfinite(cost[k]) and cost[k] >= 0 for k in ('self_CPU_seconds','wall_seconds')),
             'complete consistent child cost receipt')
        for pin in sources['files']:
            H.verify_pin(root,pin)
        for pin in inputs['all_files']:
            H.verify_pin(input_path.parent,pin)
        for pin in old_files['files']:
            H.verify_pin(saved_root,pin)
        need(H.ordinary(pp) == raw and H.ordinary(old_pp) == old_raw and sha(H.ordinary(saved_root/'COMPLETE_OR_FAILED_PRIVATE.zip')) == sha(old_zip),
             'new authority and original evidence unchanged')
        need(not H.own_children() and not H.CHILDREN_REMAINED_AFTER_NORMAL_EXIT, 'clean complete checker family')
        result['all_checker_and_identity_gates_complete'] = True
        result['new_substantive_function_calls'] = {'checker':1,'compiler':0,'native_driver':0,'NN':0,'source49_readout':0,'value_DP':0,'optimizer':0,'seed':0}
    except BaseException:
        failure = traceback.format_exc(); result['failure'] = failure
        if H is not None:
            try: result['cleanup'] = H.cleanup(time.monotonic()+5)
            except BaseException: result['cleanup_failure'] = traceback.format_exc()
    if output is not None and H is not None:
        try:
            if failure is not None:
                H.write_json(output/'FAILURE.json',{'failure':failure,'observed_cost':usage(),'cleanup_events':H.CLEANUP_EVENTS})
            archive = H.finalize_archive(output)
        except BaseException:
            result['archive_failure'] = traceback.format_exc(); failure = failure or result['archive_failure']
    if reserve_owned:
        try: reserve.unlink(); reserve_owned = False
        except BaseException:
            result['reserve_release_failure'] = traceback.format_exc(); failure = failure or result['reserve_release_failure']
    try:
        remaining = H.own_children() if H is not None and H.ISOLATION_ESTABLISHED else None
        no_failure_file = output is not None and not (output/'FAILURE.json').exists()
        final = usage()
        complete = (failure is None and result.get('all_checker_and_identity_gates_complete') is True and archive is not None and
                    remaining == [] and no_failure_file and not H.CHILDREN_REMAINED_AFTER_NORMAL_EXIT and
                    final['combined_CPU_seconds'] <= 10 and final['owner_wall_seconds'] <= 30)
        result.update(complete=complete,status='COMPLETE_CHECKER_ONLY_RECOVERY_OLD_OWNER_REMAINS_FAILED' if complete else 'FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED',
                      archive=archive,remaining_owned_children=remaining,cost_through_all_substantive_work=final,
                      excluded_tail='only final small owner receipts/readback/stdout/exit')
        if output is not None:
            rp = H.write_json(output/'OWNER_RESULT.json',result)
            H.write_json(output/'OWNER_COMPLETE_COST.json',{'complete':complete,'status':result['status'],'result':rp,
                         'authoritative_acceptance_snapshot':final,'measured_through_result_receipt':usage(),
                         'excluded_tail':'only this final small cost receipt/readback/stdout/exit'})
        print(json.dumps(result,sort_keys=True,allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL,0)
        return 0 if complete else 1
    except BaseException:
        result.update(complete=False,status='FAILED_FINAL_RECEIPT_RETAINED_OR_STDOUT_ONLY',
                      final_receipt_failure=traceback.format_exc(),final_observed_cost=usage())
        print(json.dumps(result,sort_keys=True,allow_nan=False))
        signal.setitimer(signal.ITIMER_REAL,0)
        return 1

if __name__ == '__main__':
    sys.exit(main())
