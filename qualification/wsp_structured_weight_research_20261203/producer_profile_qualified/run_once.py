"""One fixed original-graph-prefix qualification on the known AI395 venv.

The already reviewed process/retention helper is imported for its pin, own-child,
waited-cost and archive functions only. No build, registry or old owner main is
called. This owner does not sample worlds or evaluate models/policies itself.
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
CHILD_CPU_BASE = CHILD_BASE.ru_utime+CHILD_BASE.ru_stime


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def usage():
    own = resource.getrusage(resource.RUSAGE_SELF)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    waited = child.ru_utime+child.ru_stime-CHILD_CPU_BASE
    need(waited >= 0, 'waited-child cost moved backward')
    return {'owner_CPU_seconds':own.ru_utime+own.ru_stime, 'waited_child_CPU_seconds':waited,
            'combined_CPU_seconds':own.ru_utime+own.ru_stime+waited,
            'owner_wall_seconds':time.monotonic()-ENTRY_WALL}


def watchdog(*unused):
    raise TimeoutError('35-second entry-based whole-owner watchdog; acceptance is 30 seconds')


def main():
    H = None; output = None; reserve = None; reserve_owned = False
    failure = None; archive = None
    result = {'schema':'hepta.original-producer-profile-owner.v1', 'status':'FAILED_RETAINED',
              'complete':False, 'qualified':False, 'new_seed_NN_DP_optimizer_calls':0,
              'source_audited_child_schedule':['PRODUCER_QUALIFICATION'],
              'escaped_or_unobservable_descendants_proved_absent':False,
              'budgets':{'scientific_phase_CPU':10, 'scientific_wall':20,
                         'whole_owner_CPU':15, 'whole_owner_wall':30, 'watchdog_wall':35},
              'prior_costs_and_failures_are_not_zeroed_or_reclassified':True}
    try:
        need(len(sys.argv) == 4, 'owner PROTOCOL SHA NEW_OUTPUT')
        need(sys.flags.optimize == 0 and sys.version_info[:3] == (3,14,4), 'known unoptimized owner Python')
        pp = Path(sys.argv[1]).resolve(); root = pp.parent
        hpath = root/'owner_helpers.py'; hraw = hpath.read_bytes()
        need(len(hraw) == 23156 and sha(hraw) == HELPER_SHA, 'reviewed helper exact source')
        spec = importlib.util.spec_from_file_location('reviewed_isolated_process_helpers', hpath)
        H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
        raw = H.ordinary(pp); need(sha(raw) == sys.argv[2], 'frozen profile qualification protocol')
        p = H.exact_json(raw)
        need(p['status'] == 'FROZEN_AFTER_PARENT_REVIEW' and p['producer_qualification_authorized'] is True,
             'explicit sole old-world producer qualification authorization')
        need(p['budgets'] == result['budgets'] and p['old_world_order'] == ['IID_003', 'OOD_006'],
             'fixed cases and complete owner acceptance budgets')
        need(p['new_seeds'] == p['new_NN'] == p['new_DP'] == 0 and p['population_CI_enabled'] is False,
             'qualification only, no fresh sample or inference')
        result['protocol'] = {'bytes':len(raw), 'sha256':sha(raw)}
        remaining = 35-(time.monotonic()-ENTRY_WALL); need(remaining > 0, 'entry watchdog remains')
        signal.signal(signal.SIGALRM, watchdog); signal.setitimer(signal.ITIMER_REAL, remaining)
        need(not H.own_children(), 'no foreign initial child')
        libc = ctypes.CDLL(None, use_errno=True)
        need(libc.prctl(36,1,0,0,0) == 0, 'actual Linux own-child subreaper')
        H.ISOLATION_ESTABLISHED = True
        need(not H.own_children(), 'isolated own process family')
        need(root.stat().st_dev == p['storage']['st_dev'] == 66306, 'original authorized AI395 storage device')
        free = shutil.disk_usage(root).free; need(free >= 2*(1 << 30), 'two GiB actual free admission')
        candidate = Path(sys.argv[3])
        need(candidate.parent.resolve() == root and not candidate.exists(), 'fresh output in sole study namespace')
        candidate.mkdir(); output = candidate
        reserve = output/'FAILURE_RECEIPT_RESERVE.bin'
        reserve_raw = hashlib.shake_256(b'hepta.original-producer-profile.reserve.v1').digest(1 << 20)
        H.write_bytes(reserve, reserve_raw); reserve_owned = True
        result['storage'] = {'st_dev':root.stat().st_dev, 'free_before_setup':free,
                             'reserve_bytes':len(reserve_raw), 'reserve_sha256':sha(reserve_raw)}
        H.write_bytes(output/'PROTOCOL_FROZEN.json', raw)
        need(Path(__file__).resolve() == H.relative(root, p['sources']['run_once.py']['path']).resolve(),
             'actual frozen owner path, not a substituted module')
        for pin in p['sources'].values(): H.verify_pin(root, pin)
        imraw = H.verify_pin(root, p['inputs_manifest']); inputs = H.exact_json(imraw)
        ir = H.relative(root, p['inputs_manifest']['path']).parent
        for pin in inputs['files']: H.verify_pin(ir, pin)
        need([(w['label'],w['states'],w['edges']) for w in inputs['worlds']] == [('IID_003',334,345),('OOD_006',239,251)] and
             (inputs['total_old_states'],inputs['total_old_edges'],inputs['total_X85_words'],inputs['total_distinct_physical_keys']) == (573,596,48705,142),
             'complete fixed old-data input accounting')
        meta = H.exact_json(H.verify_pin(root, p['installed_metadata']))
        need(meta['status'] == 'COMPLETE' and meta['scientific'] == {'DP':0,'NN':0,'graphs':0,'model_loads':0,'numpy_imports':0,'sampled_seeds':0},
             'actual metadata-only precursor, not prior numerical qualification')
        py = p['owner_python']; pyraw = H.ordinary(Path(py['path']))
        need(len(pyraw) == py['bytes'] and sha(pyraw) == py['sha256'] and
             Path(sys.executable).resolve() == Path(py['path']).resolve(), 'actual owner Python binary pin')
        executable = p['science_python']
        need(executable == meta['venv']+'/bin/python' and Path(executable).resolve() == Path(py['path']).resolve(),
             'known original NumPy venv points to pinned Python')
        no_cache = output/'UNUSED_BYTECODE_CACHE'
        need(not no_cache.exists(), 'fresh disabled pycache lookup namespace')
        env = {'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TZ':'UTC',
               'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
        source = H.relative(root, p['sources']['qualify.py']['path'])
        argv = [executable,'-I','-B','-X','pycache_prefix='+str(no_cache),str(source),str(pp),sha(raw),str(output/'scientific')]
        result['scientific_phase'] = H.stage('PRODUCER_QUALIFICATION', argv, root, env, output, 20, 10)
        sr = output/'scientific'
        science_raw = H.ordinary(sr/'RESULT.json'); science = H.exact_json(science_raw)
        cc = H.exact_json(H.ordinary(sr/'CHILD_COMPLETE_COST.json'))
        need(science['complete'] is True and science['status'] in ('COMPLETE_ALL_TWO_OLD_GRAPHS_X85_WORDS_MATCH',
                                                                 'COMPLETE_DIFFERENCES_QUALIFICATION_FALSE'),
             'all fixed producer cases completed, including negative qualification if any')
        need(science['protocol_sha256'] == sha(raw) and science['source_pins'] == p['sources'] and
             science['inputs_manifest'] == p['inputs_manifest'], 'complete scientific identity')
        need(science['no_new_seed_NN_DP_optimizer'] is True and science['profile_probe_rounds'] == 2 and
             science['total_profile_probe_groups'] == 6, 'fixed numerical profile probes and no extra scientific scope')
        need(cc['complete'] is True and cc['status'] == science['status'] and cc['qualified'] == science['qualified'] and
             cc['result'] == {'path':'RESULT.json','bytes':len(science_raw),'sha256':sha(science_raw)}, 'consistent complete child receipt')
        need(all(H.finite_nonnegative(v) for v in cc['through_complete_result_persistence'].values()) and
             cc['through_complete_result_persistence']['self_CPU_seconds'] <= 10 and
             cc['through_complete_result_persistence']['wall_seconds'] <= 20, 'child full cost acceptance')
        work = science['producer']['work']
        need(cc['producer_work'] == work and work['graph_prefix_calls'] == work['complete_graphs'] == 2 and
             work['oracle_constructions'] == 2 and work['model_constructions'] == 3,
             'fixed actual graph/model-construction counts; model construction is not NN')
        for key in ('new_hidden_forwards','new_neural_readouts','new_policy_DP','new_optimal_DP','new_seed_draws',
                    'optimizer_steps','parameter_candidates','forbidden_neural_or_DP_attempts'):
            need(work[key] == 0, 'zero forbidden scientific count: '+key)
        need(science['producer']['oracle_value_cache_sizes'] == [0,0] and
             science['producer']['original_graph_work']['own_optimal_DPs'] == 0,
             'all original value caches remained empty')
        need(work['checked_mm_calls'] == work['checked_mm_matmul_audits'] == science['producer']['arithmetic_audit']['count'],
             'all original reference products audited without replacement')
        need([row['label'] for row in science['worlds']] == p['old_world_order'], 'both original cases retained')
        qualified = all(row['qualified'] is True for row in science['worlds'])
        need(science['qualified'] is qualified and (science['status'] == 'COMPLETE_ALL_TWO_OLD_GRAPHS_X85_WORDS_MATCH') is qualified,
             'negative qualification cannot become a successful numeric profile')
        for row in science['worlds']:
            for pin in row['artifacts'].values(): H.verify_pin(sr/row['label'], pin)
            H.ordinary(sr/row['label']/'RESULT.json')
        need(H.ordinary(sr/'ACTUAL_NUMERIC_PROFILE.json') and H.ordinary(sr/'INSTALLED_DISTRIBUTION_BINDING.json'),
             'complete actual environment artifacts retained')
        if qualified:
            need((work['complete_states'],work['complete_edges'],work['representation_calls']) == (573,596,142) and
                 science['producer']['original_graph_work']['semantic_complete_rows'] == 573 and
                 sum(row['X85_word_comparison']['actual_words'] for row in science['worlds']) == 48705,
                 'all expected old states/edges/X85 words and physical keys qualified')
        for pin in p['sources'].values(): H.verify_pin(root, pin)
        for pin in inputs['files']: H.verify_pin(ir, pin)
        H.verify_pin(root, p['installed_metadata'])
        need(H.ordinary(pp) == raw and not H.own_children() and not H.CHILDREN_REMAINED_AFTER_NORMAL_EXIT and
             not (sr/'FAILURE.json').exists(), 'complete stable inputs and clean child termination')
        result['science_status'] = science['status']; result['qualified'] = qualified
        result['scientific_result'] = {'bytes':len(science_raw),'sha256':sha(science_raw)}
        result['scientific_work'] = work
        result['all_completion_and_identity_gates'] = True
    except BaseException:
        failure = traceback.format_exc(); result['failure'] = failure
        if H is not None:
            try: result['cleanup'] = H.cleanup(time.monotonic()+5)
            except BaseException: result['cleanup_failure'] = traceback.format_exc()
    if output is not None and H is not None:
        try:
            if failure is not None:
                H.write_json(output/'FAILURE.json', {'failure':failure, 'observed_cost':usage(), 'cleanup_events':H.CLEANUP_EVENTS})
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
        complete = (failure is None and result.get('all_completion_and_identity_gates') is True and archive is not None and
                    remaining == [] and no_failure_file and not H.CHILDREN_REMAINED_AFTER_NORMAL_EXIT and
                    final['combined_CPU_seconds'] <= 15 and final['owner_wall_seconds'] <= 30)
        result.update(complete=complete, qualified=complete and result['qualified'],
                      status='COMPLETE_PROFILE_QUALIFICATION' if complete else 'FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED',
                      archive=archive, remaining_owned_children=remaining,
                      cost_through_all_substantive_work=final,
                      excluded_tail='only final small owner receipts/readback/stdout/exit')
        if output is not None:
            rp = H.write_json(output/'OWNER_RESULT.json', result)
            H.write_json(output/'OWNER_COMPLETE_COST.json', {'complete':complete,'qualified':result['qualified'],
                         'status':result['status'],'result':rp,'authoritative_acceptance_snapshot':final,
                         'measured_through_result_receipt':usage(),
                         'excluded_tail':'only this final small cost receipt/readback/stdout/exit'})
        print(json.dumps(result, sort_keys=True, allow_nan=False)); signal.setitimer(signal.ITIMER_REAL,0)
        return 0 if complete else 1
    except BaseException:
        result.update(complete=False,qualified=False,status='FAILED_FINAL_RECEIPT_RETAINED_OR_STDOUT_ONLY',
                      final_receipt_failure=traceback.format_exc(),final_observed_cost=usage())
        print(json.dumps(result, sort_keys=True, allow_nan=False)); signal.setitimer(signal.ITIMER_REAL,0)
        return 1


if __name__ == '__main__':
    sys.exit(main())
