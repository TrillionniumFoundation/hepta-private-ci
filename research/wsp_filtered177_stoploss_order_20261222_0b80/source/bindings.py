"""Metadata identities only. Never parse a saved probability or evaluate a policy."""
from pathlib import Path

OLD_EVENT = 'wsp0b80-old196-joint-gate-filter-development177-once-v1'
OLD_JOB = '1a29d46afea-d253-976e'
OLD = Path('/home/qian-qi/wsp0b80-old196-joint-gate-filter177-v1')
AXIS = ('ordinal', 'case_id', 'group', 'split', 'states')
SPLITS = dict(old=1, train=16, validation=16, iid=72, ood=72)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def check(fixed, documents, original_payload, selected):
    need(fixed['schema'] == 'hepta.saved-stoploss.fixed-inputs.v1' and
         fixed['original_event'] == OLD_EVENT and fixed['original_job'] == OLD_JOB,
         'fixed producer identity')
    need(fixed['selected_roles'] == list(selected) and fixed['payload_files'] == 177 and
         fixed['payload_bytes'] == 6922514 and fixed['metadata_bytes'] == 1144232 and
         fixed['maximum_payload_bytes'] == 137600, 'fixed input extent and roles')
    need(all(fixed[k] == 0 for k in ('parsed_actual_fraction_strings',
         'actual_hinge_evaluations', 'model_DP_PMF_fit_calls')), 'preparation metadata only')
    need(set(documents) == {'original_H_read','original_H_request','original_H_status',
         'original_case_index','original_global_seal','original_manifest',
         'original_protocol','original_result'}, 'closed metadata input set')
    status = original_payload(documents['original_H_status'])
    need(status['job_id'] == OLD_JOB and status['state'] == 'succeeded' and
         status['exit_code'] == 0 and all(status[k] is True for k in
         ('output_complete','output_durable','terminal_publication_confirmed')) and
         status['cancelled'] is False and status['timed_out'] is False,
         'original durable success')
    need(status['log_bytes']['stdout'] == {'seen':232,'stored':232} and
         status['log_bytes']['stderr'] == {'seen':0,'stored':0} and
         all(status['log_synced'][k] is True and status['log_truncated'][k] is False
             for k in ('stdout','stderr')), 'complete original log identity')
    request = documents['original_H_request']
    need(request['host'] == 'rog' and request['idempotency_key'] == OLD_EVENT and
         request['cwd'] == str(OLD) and request['args'][-1] ==
         fixed['metadata']['original_protocol']['sha256'], 'original launch protocol binding')
    log = original_payload(documents['original_H_read'])
    need(log['job_id'] == OLD_JOB and log['stdout']['eof'] and log['stderr']['eof'] and
         log['stdout']['offset'] == 0 and log['stdout']['size'] == 232 and
         log['stderr']['bytes_hex'] == '', 'complete original terminal bytes')
    stdout = bytes.fromhex(log['stdout']['bytes_hex'])
    need(len(stdout) == 232, 'fixed original stdout extent')
    protocol = documents['original_protocol']
    result = documents['original_result']
    seal = documents['original_global_seal']
    need(protocol['event'] == result['event'] == seal['event'] == OLD_EVENT and
         protocol['status'] == 'FROZEN_REVIEWED_ONCE' and result['complete'] is True and
         result['seal'] == fixed['original_seal'], 'original protocol result and seal')
    need(seal['schema'] == 'hepta.fixed-joint-gate-filter-seal.v1' and
         seal['worlds'] == 177 and seal['states'] == 76984 and seal['policies'] == 7 and
         seal['action_files'] == 1239 and seal['action_bytes'] == 538888 and
         seal['before_any_own_risk_or_payoff_payload_read'] is True,
         'original complete pre-evaluation action seal')
    manifest = documents['original_manifest']
    need(type(manifest) is list and len(manifest) <= 2000, 'bounded original output index')
    by_name = {r['name']:r for r in manifest}
    need(len(by_name) == len(manifest), 'unique original output names')
    for key, name in (('original_result','RESULT.json'),
                      ('original_case_index','CASE_INDEX.json'),
                      ('original_global_seal','GLOBAL_FILTER_SEAL.json')):
        ref = fixed['metadata'][key]
        need(by_name[name] == dict(name=name, bytes=ref['bytes'], sha256=ref['sha256']),
             'original manifest binds saved metadata')
    return bind_cases(fixed, documents, by_name), stdout


def bind_cases(fixed, documents, by_name):
    cases, index, sealed = fixed['cases'], documents['original_case_index'], documents['original_global_seal']['cases']
    need(len(cases) == len(index) == len(sealed) == 177, 'all original 177 axes')
    split_counts = {k:0 for k in SPLITS}
    total_bytes = total_states = 0
    for i, (entry, source, seal_case) in enumerate(zip(cases,index,sealed)):
        case, ref = entry['case'], entry['ref']
        need(set(case) == set(AXIS) and case['ordinal'] == i and
             case['group'] == 'development177' and case['split'] in SPLITS and
             type(case['states']) is int and 1 <= case['states'] <= 10000,
             'fixed complete development case axis')
        need(case == {k:source[k] for k in AXIS} == {k:seal_case[k] for k in AXIS},
             'case index and pre-evaluation seal axes equal')
        name = f'development_{i:03d}_POLICY_EVALUATION.json'
        need(ref['path'] == str(OLD/'filter_once'/name) and
             source['output'] == by_name[name] ==
             dict(name=name,bytes=ref['bytes'],sha256=ref['sha256']),
             'exact original per-world output manifest binding')
        need(type(ref['bytes']) is int and 0 < ref['bytes'] <= 137600,
             'per-world saved payload extent')
        split_counts[case['split']] += 1
        total_bytes += ref['bytes']; total_states += case['states']
    need(split_counts == SPLITS and total_bytes == 6922514 and total_states == 76984,
         'complete fixed splits and byte totals')
    return sealed
