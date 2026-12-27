"""Independent original-word arithmetic and normal-process review only.
No candidate import, forward, native call, finite-difference experiment or
derivative computation is performed; all numerical arguments are saved words.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,struct
P=Path(__file__).resolve().parent
checks=[]
def ck(n,ok):
    checks.append({'name':n,'passed':bool(ok)})
    if not ok:raise AssertionError(n)
def read(n):return json.loads((P/n).read_text())
def tool(n):
    x=read(n)
    if x.get('isError'):raise ValueError('Tool error '+n)
    return json.loads('\n'.join(y['text'] for y in x['content'] if y['type']=='text'))
def pin(n):
    b=(P/n).read_bytes();return {'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def q(x):return F(int(x['numerator']),int(x['denominator']))
def word(s):return F.from_float(struct.unpack('>d',bytes.fromhex(s))[0])
def refs(r):
    primal={};maximum=F(0);comparisons=0
    for i,row in enumerate(r['primal']):
        a,b,x,y,u,v=map(word,row['input_words']);total=a+b;p=a/total;t=b/total
        ck(f'primal/{i}/positive_two_atom_domain',a>0 and b>0 and x!=y)
        mu=p*x+t*y;nu=p*u+t*v;cov=p*(x-mu)**2+t*(y-mu)**2;cross=p*(u-nu)*(x-mu)+t*(v-nu)*(y-mu)
        expected={'mean_increment':mu,'mean_utility':nu,'covariance':cov,'cross_moment':cross,'z':(v-u)/(y-x),'normalized_weight_minus':p,'normalized_weight_plus':t}
        ck(f'primal/{i}/interpolation_identity',cross/cov==expected['z'])
        primal[row['law_digest']]=(a,b,x,y,u,v)
        for name,value in expected.items():
            c=row['checks'][name];err=abs(F.from_float(c['actual'])-value)
            ck(f'primal/{i}/{name}',q(c['expected'])==value and q(c['absolute_error_exact'])==err and err<=q(c['tolerance_exact']) and c['passed'] and word(c['actual_f64_be'])==F.from_float(c['actual']))
            maximum=max(maximum,err);comparisons+=1
    for i,row in enumerate(r['reverse']):
        a,b,x,y,u,v=primal[row['law_digest']];total=a+b;p=a/total;t=b/total;nu=p*u+t*v
        mn=q(row['mean_seed']);zz=q(row['z_seed']);dx=y-x;dy=v-u
        expected={'weight_minus':mn*(u-nu)/total,'weight_plus':mn*(v-nu)/total,'increment_minus':zz*dy/dx**2,'increment_plus':-zz*dy/dx**2,'utility_minus':mn*p-zz/dx,'utility_plus':mn*t+zz/dx,'duration_seconds':F(0)}
        for name,value in expected.items():
            c=row['checks'][name];err=abs(F.from_float(c['actual'])-value)
            ck(f'reverse/{i}/{name}',q(c['expected'])==value and q(c['absolute_error_exact'])==err and err<=q(c['tolerance_exact']) and c['passed'] and word(c['actual_f64_be'])==F.from_float(c['actual']))
            maximum=max(maximum,err);comparisons+=1
    ck('exact_reference_cardinality',comparisons==r['comparisons']==280 and len(r['primal'])==len(r['reverse'])==20 and float(maximum)==r['maximum_absolute_error'])
    return {'comparisons':comparisons,'maximum_absolute_error':float(maximum)}
def run():
    result = read('RESULT.original.json')
    k = result['kernel']
    ck('actual source identity', result['published_commit'] == '316842f40c4719b39180571e70905430775cbc4f'
       and result['source_manifest_sha256'] == '6262ff524b5c577965022d7f040ec6099f4015262bab3a17720dd4020da3a375')
    info = read('RESULT_INFO.json')
    ck('original full RESULT identity', pin('RESULT.original.json')['sha256'] == info['sha256']
       and pin('RESULT.original.json')['bytes'] == info['size'] == 693813)
    status = tool('OPERATOR_STATUS_TOOL_ORIGINAL.json')
    logs = tool('OPERATOR_LOGS_TOOL_ORIGINAL.json')
    start = tool('OPERATOR_START_TOOL_ORIGINAL.json')
    request = read('OPERATOR_REQUEST.original.json')
    ck('sole normal exact request', start['job']['id'] == status['job_id'] == logs['job_id'] == '1a2b5514aca-d253-3832d'
       and start['job']['args'] == request['args'] and start['job']['cwd'] == request['cwd']
       and start['job']['executable'] == request['executable'] and not start['reused'])
    ck('normal terminal successful', status['state'] == 'succeeded' and status['exit_code'] == 0
       and status['output_complete'] and status['output_durable'] and not status['timed_out']
       and not status['cancelled'] and not status['automatic_retry'])
    for stream, size in [('stdout', 732), ('stderr', 0)]:
        d = logs[stream]; raw = bytes.fromhex(d['bytes_hex'])
        ck('complete normal ' + stream, d['eof'] and d['offset'] == 0
           and d['next_offset'] == d['size'] == len(raw) == size
           and status['log_bytes'][stream] == {'seen': size, 'stored': size}
           and status['log_synced'][stream] and not status['log_truncated'][stream]
           and status['log_errors'][stream] is None)
        (P / ('OPERATOR_' + stream + '.original')).write_bytes(raw)
    direct = {}
    for group in ['OUTER_CONTROLS_DIRECT.json', 'SCIENCE_CONTROLS_DIRECT.json']:
        bundle = read(group)
        ck(group + ' not truncated', bundle['truncated'] is False)
        for item in bundle['files']:
            raw = item['text'].encode()
            name = Path(item['path']).name
            ck('direct original ' + name, item['eof'] and len(raw) == item['size']
               and hashlib.sha256(raw).hexdigest() == item['sha256'])
            path = P / 'originals' / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(raw)
            direct[name] = json.loads(raw)
    outer = direct['first_qualification_v1.OUTER_RECEIPT.json']
    ck('normal stdout original receipt', outer == json.loads((P / 'OPERATOR_stdout.original').read_bytes()))
    for name, receipt in [('outer', outer), ('science', direct['science.RECEIPT.json'])]:
        archive = receipt['archive']
        ck(name + ' complete success', receipt['passed'] and receipt['error'] is None
           and receipt['finalization_errors'] == [] and archive['preservation_passed']
           and archive['within_fixed_cap'] and archive['full_member_sha_and_eof_crc_checked']
           and archive['errors'] == [])
    arc = read('OUTER_ARCHIVE_INFO.json')
    ck('separate whole outer archive identity', outer['archive']['archive_record'] == {'bytes': arc['size'], 'sha256': arc['sha256']})
    process = direct['PROCESS.json']
    ck('successful child actual process', direct['CHILD_PROCESS.original.json']['exit_code'] == 0
       and not direct['CHILD_PROCESS.original.json']['timed_out'] and process['status'] == 'PASSED'
       and process['error'] is None and process['finalization_errors'] == []
       and process['complete_qualification_verified'] and process['science_returned_passed'])
    ck('counts match separate originals', direct['ACTUAL_COUNTS.json']['counts'] == process['actual_counts'] == result['actual_counts'])
    counts = result['actual_counts']
    ck('complete 4403 returned and durable', counts['actual_returned_calls'] == counts['recorded_return_calls'] == counts['durable_return_calls'] == 4403
       and counts['open_call_ids'] == counts['pending_return_ids'] == counts['logging_errors'] == counts['actual_returned_without_complete_capture_ids'] == [])
    ck('recording counts', result['recording_counts'] == {'captures': 6967, 'events': 2882, 'frames': 9849}
       and result['all_typed_captures_read'] == 6967
       and counts['frontier']['completed_frames'] == counts['frontier']['durable_frames'] == 9849
       and counts['frontier']['pending_complete_frames'] == 0 and not counts['frontier']['poisoned'])
    protocol = json.loads((P.parent / 'root_isolated_readout_native_v1/source/PROTOCOL.json').read_bytes())
    ck('all actual role memberships equal frozen plan', set(k['complete_counts']['actual_totals']) == set(protocol['expected_calls'])
       and k['complete_counts']['expected_totals'] == protocol['expected_calls'])
    for role, number in protocol['expected_calls'].items():
        rows = [v for n, v in counts['calls'].items() if n.split(':')[-1] == role]
        ck('calls/' + role, len(rows) == 1 and rows[0] == k['complete_counts']['actual_totals'][role]
           and rows[0] == {'requested': number, 'attempted': number, 'returned': number, 'failed': 0, 'refused_before_call': 0})
    for key, expected in [('native_commands', protocol['native_commands']), ('native_callback_count', 807), ('c0_callback_count', 200), ('readout_work', protocol['readout_work'])]:
        ck(key, k['complete_counts'][key] == expected)
    ck('fresh 9 tree identities', len(k['complete_counts']['tree_identities']) == 9
       and k['complete_counts']['forbidden_calls'] == 0 and k['complete_counts']['mismatch'] == [])
    ck('two blocks four finite differences', [(v['block'], v['h']) for v in k['full_NDU_fd']] == [(b, h) for b in ('readout_mix', 'readout_potentials') for h in (1/16, 1/32)])
    fd_rows = []
    for n, row in enumerate(k['full_NDU_fd']):
        central = (F.from_float(row['plus']) - F.from_float(row['minus'])) / (2 * F.from_float(row['h']))
        analytic = F.from_float(row['analytic'])
        error = abs(central - analytic)
        bound = protocol['FD_atol'] + protocol['FD_rtol'] * max(abs(row['central']), abs(row['analytic']))
        ck(f'FD/{n}/saved central exact', F.from_float(row['central']) == central)
        ck(f'FD/{n}/saved error exact', F.from_float(row['absolute_error']) == error)
        ck(f'FD/{n}/fixed bound', row['bound'] == bound and error <= F.from_float(bound))
        signal = min(abs(analytic), abs(central)) / F.from_float(bound)
        ck(f'FD/{n}/resolved signal', signal >= 100 and row['minimum_signal_ratio'] == 100 and row['signal_resolved'] and row['passed'])
        fd_rows.append(dict(row, signal_to_bound=float(signal)))
    def flat(v):
        if isinstance(v, list):
            return [y for x in v for y in flat(x)]
        return [v]
    for block, expected in [('readout_mix', 8), ('readout_potentials', 3136)]:
        row = k['isolated_directions'][block]; vector = flat(row['direction'])
        norm2 = sum((F.from_float(x)**2 for x in vector), F(0))
        ck(block + ' isolated unit direction', len(vector) == expected and row['nonzero_coordinates'] == expected
           and abs(norm2 - 1) < F(1, 10**14) and row['qualification_only_not_training']
           and row['analytic'] > 0 and abs(row['analytic'] - row['gradient_norm_f64']) < 1e-23)
    ck('all eight isolated frozen graphs', len(k['frozen_graph_checks']) == 8)
    for i, graph in enumerate(k['frozen_graph_checks']):
        ck(f'graph/{i}/components', graph['passed'] and graph['initial_mode_same'] and graph['kernel_object_same']
           and graph['original_components_reused'] and graph['no_immutable_tape_or_native_handle_reused']
           and graph['changed_head_words'] == 2003988 and len(graph['checks']) == 254)
        for row in graph['checks']:
            ck(f'graph/{i}/' + row['label'], row['word_equal'] and row['words'] > 0)
    native = refs(k['exact_reference'])
    ck('input bridge merged once', k['single_chain']['passed'] and all(v['word_equal'] for v in k['single_chain']['rows'].values()))
    for c in k['root_cost']['checks']:
        ck('root_cost/' + c['label'], c['passed'] and c['absolute_error'] == abs(c['actual'] - c['expected']) <= c['tolerance'])
    ck('no hard quality or update claimed', result['no_quality_or_training_adoption']
       and result['new_hard_score_or_target_calls'] == result['new_compile_runs'] == result['new_qualification_calls_in_readback'] == result['old_baseline_forward_calls'] == 0)
    return {'schema': 'ndu.root.isolated-readout.saved-original-review.v1', 'status': 'PASSED',
            'checks': len(checks), 'original_RESULT': pin('RESULT.original.json'),
            'review_source': pin('review_saved_isolated_readout.py'), 'full_NDU_fd': fd_rows,
            'native_saved_word_reference': native, 'normal_job': status['job_id'],
            'normal_stdout_bytes': 732, 'normal_stderr_bytes': 0,
            'work_wall_seconds': result['work_wall_seconds'], 'outer_wall_seconds': outer['total_wall_seconds'],
            'user_cpu_seconds': process['user_cpu_seconds'], 'system_cpu_seconds': process['system_cpu_seconds'],
            'max_rss_kib': process['max_rss_kib'], 'new_model_native_FD_VJP_target_calls': 0,
            'root_downloaded_full_science_or_outer_archives': False,
            'independent_full_archive_typed_review': 'pending separately',
            'remaining_scope': k['remaining_scope']}

if __name__ == '__main__':
    try:
        report = run()
        (P / 'ROOT_SAVED_ORIGINALS_REVIEW.v1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
        print(json.dumps({'status': report['status'], 'checks': report['checks'], 'fd': report['full_NDU_fd']}, ensure_ascii=False))
    finally:
        (P / 'ROOT_SAVED_ORIGINALS_CHECKS.v1.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2, sort_keys=True) + '\n')
