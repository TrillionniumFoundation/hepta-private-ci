"""Read-only coalesced V2 evidence audit. No HCSN/module/graph execution.
General parsing and interval-replay utilities are adapted from the prior independent
baseline audit; this is a new frozen run and does not invoke that audit or its suite.
"""
import argparse
import ast
import base64
from collections import Counter
from datetime import datetime
from fractions import Fraction as F
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import statistics
import sys
import time
import tokenize
import zipfile

FREEZE_SHA = '4ddc1df6abf4fe689d85c2d97f2f4eee4f13e53ca4b9502f6dda490c1d1eab29'
BASELINE_FREEZE_SHA = 'f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523'
REQUEST = 'pft971240-hcsn-coalesced-colab-v2'
ART = 'actual/artifacts/'
N, BITS, Q, RHO, EPS = 7, 48, F(3, 10), F(1, 100000), F(1, 10**14)
TOL, E0 = F(1, 10**10), F(1, 140000)
CASE_NAMES = ['shared_input_and_immutable_payload',
    'distinct_exact_input_context_graph_arithmetic_precision', 'failed_miss_no_cache_no_retry',
    'capacity_28_no_eviction', 'serial_single_producer_gate',
    'one_coalesced_7D_trajectory_and_request_binding']

def need(ok, label):
    if not ok:
        raise ValueError(label)

def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, 'duplicate_json_key')
        out[key] = value
    return out

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite_json')))

def wire(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, (list, tuple)):
        return [wire(x) for x in value]
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    return value

def canonical(value):
    return json.dumps(wire(value), sort_keys=True, separators=(',', ':'),
        ensure_ascii=True, allow_nan=False).encode()

def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def digest(value):
    return identity(canonical(value))['sha256']

def rat(value):
    need(type(value) is list and len(value) == 2 and
        all(type(x) is str and len(x) <= 2500 for x in value), 'fraction_shape')
    x = F(int(value[0]), int(value[1]))
    need(wire(x) == value, 'canonical_fraction')
    need(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 8192, 'fraction_cap')
    return x

def vector(value):
    need(type(value) is list and len(value) == N, 'seven_vector')
    return tuple(map(rat, value))

def intervals(value):
    need(type(value) is list and len(value) == N, 'seven_intervals')
    out = []
    for pair in value:
        need(type(pair) is list and len(pair) == 2, 'interval_pair')
        a, b = map(rat, pair)
        need(a <= b, 'interval_order')
        out.append((a, b))
    return tuple(out)

def norm(rows):
    return max(abs(x) for row in rows for x in row)

def grid(x):
    return abs(x) <= RHO and (x * (1 << BITS)).denominator == 1

def finite_nonnegative(x):
    return type(x) in (int, float) and math.isfinite(x) and x >= 0

def stat(xs):
    return {'count': len(xs), 'sum': sum(xs), 'minimum': min(xs),
        'median': statistics.median(xs), 'maximum': max(xs)}

def decimal_exact(x):
    # Independent finite-decimal construction using the denominator's binary exponent.
    need(x.denominator & (x.denominator - 1) == 0, 'dyadic_decimal')
    places = x.denominator.bit_length() - 1
    digits = str(abs(x.numerator) * 5**places).rjust(places + 1, '0')
    text = (digits[:-places] + '.' + digits[-places:]).rstrip('0').rstrip('.') if places else digits
    return ('-' if x < 0 else '') + text

def ast_dump(raw):
    return ast.dump(ast.parse(raw.decode()), include_attributes=False)

def layoutless(raw):
    omit = {tokenize.ENCODING, tokenize.INDENT, tokenize.DEDENT,
            tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT, tokenize.ENDMARKER}
    return [(t.type, t.string) for t in tokenize.tokenize(io.BytesIO(raw).readline) if t.type not in omit]

class Audit:
    def __init__(self, raw):
        self.raw, self.checks, self.metrics, self.provider = raw, [], {}, {}
        self.max_bits = 0
        self.members = {}
        self.auth = None

    def check(self, label, condition):
        self.checks.append({'check': label, 'passed': bool(condition)})

    def group(self, label, fn):
        t, c = time.perf_counter(), time.process_time()
        try:
            fn()
        except BaseException as error:
            self.checks.append({'check': label + '.completed', 'passed': False,
                'error_type': type(error).__name__})
        else:
            self.checks.append({'check': label + '.completed', 'passed': True})
        self.metrics.setdefault('audit_group_costs', {})[label] = {
            'wall_seconds': time.perf_counter()-t, 'cpu_seconds': time.process_time()-c}

    def data(self, name):
        return parse(self.raw[name])

    def track(self, value):
        self.max_bits = max(self.max_bits, abs(value.numerator).bit_length(), value.denominator.bit_length())
        return value

    def residual(self, row, target, observed):
        lo = hi = F(0)
        for a, y, (left, right) in zip(row, target, observed):
            d0, d1 = self.track(y-right), self.track(y-left)
            products = self.track(a*d0), self.track(a*d1)
            lo = self.track(lo+min(products))
            hi = self.track(hi+max(products))
        return lo, hi

    def sources(self):
        freeze = self.data('SOURCE_FREEZE_V2.json')
        self.check('source.exact_freeze', identity(self.raw['SOURCE_FREEZE_V2.json'])['sha256'] == FREEZE_SHA)
        pins = freeze['files']
        self.check('source.frozen_roster_36', len(pins) == 36)
        for name, pin in pins.items():
            self.check('source.member.'+name, identity(self.raw[name]) == pin)
        archive_raw = self.raw['prepared_actual_v2/HCSN_FROZEN_SOURCE.zip']
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
            infos = archive.infolist()
            need(len(infos) == len(set(archive.namelist())) <= 64, 'unique_bounded_zip')
            need(sum(x.file_size for x in infos) <= 8388608, 'zip_unpacked_cap')
            self.members = {n: archive.read(n) for n in archive.namelist()}
        self.auth = parse(self.members['admission/ACTUAL_AUTHORIZATION_V2.json'])
        auth = self.auth
        self.check('source.one_authorization', auth['request_id'] == REQUEST and
            auth['source_freeze_sha256'] == FREEZE_SHA and auth['actual_runs_authorized'] == 1 and
            auth['method'] == 'root-reviewed-single-dispatch')
        bound = pins | auth['qualification'] | auth['root_review'] | {
            'SOURCE_FREEZE_V2.json': identity(self.raw['SOURCE_FREEZE_V2.json']),
            'admission/ACTUAL_AUTHORIZATION_V2.json': identity(self.members['admission/ACTUAL_AUTHORIZATION_V2.json'])}
        self.check('source.exact_archive_roster_41', len(bound) == 41 and set(self.members) == set(bound))
        for name, pin in bound.items():
            self.check('source.archive_member.'+name, identity(self.members[name]) == pin)
        self.check('source.archive_original_bytes', all(self.members[n] == self.raw[n] for n in pins))
        for archive_name, local_name in [
            ('admission/CACHE_CONTROLS.json', 'qualification_v2/CACHE_CONTROLS.json'),
            ('admission/CACHE_OPERATOR_RECEIPT.json', 'qualification_v2/CACHE_OPERATOR_RECEIPT.json'),
            ('admission/ROOT_ACTUAL_REVIEW.md', 'ROOT_ACTUAL_REVIEW_V2.md')]:
            self.check('source.admission.'+archive_name, self.members[archive_name] == self.raw[local_name])
        source = self.raw['bounded_coalesced_bundle.py.in'].decode()
        replacements = {'__ARCHIVE_B64__': base64.b64encode(archive_raw).decode(),
            '__ARCHIVE_SHA256__': identity(archive_raw)['sha256'], '__FREEZE_SHA256__': FREEZE_SHA,
            '__AUTHORIZATION_SHA256__': identity(self.members['admission/ACTUAL_AUTHORIZATION_V2.json'])['sha256'],
            '__REQUEST_ID__': REQUEST}
        for old, new in replacements.items():
            need(source.count(old) == 1, 'one_template_marker')
            source = source.replace(old, new)
        original = self.raw['transport/attempt_strip_v1/RECONSTRUCTED_ORIGINAL_4c97a4aa.py']
        stripped = self.raw['transport/attempt_strip_v1/COMMENTS_BLANKS_ONLY.py']
        final = self.raw['transport/attempt_indent_v2/hcsn_coalesced_colab_compact_v2_1.py']
        self.check('source.template_reconstruction', source.encode() == original)
        self.check('source.layout_only_full_ast', ast_dump(original) == ast_dump(stripped) == ast_dump(final))
        self.check('source.layout_only_nonlayout_tokens', layoutless(original) == layoutless(stripped) == layoutless(final))
        literal = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(final.decode()).body
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
            and n.targets[0].id in {'ARCHIVE_B64','ARCHIVE_SHA256','FREEZE_SHA256','AUTHORIZATION_SHA256','REQUEST_ID'}}
        self.check('source.actual_embedded_archive_and_ids', base64.b64decode(literal['ARCHIVE_B64'], validate=True) == archive_raw and
            literal['ARCHIVE_SHA256'] == identity(archive_raw)['sha256'] and literal['FREEZE_SHA256'] == FREEZE_SHA and
            literal['AUTHORIZATION_SHA256'] == identity(self.members['admission/ACTUAL_AUTHORIZATION_V2.json'])['sha256'] and
            literal['REQUEST_ID'] == REQUEST)
        self.check('source.normal_executable_cap', len(final) == 261298 <= 262144 and len(original) == 262933 and len(stripped) == 262840)
        transport_manifest = self.data('transport/TRANSPORT_COMPLETE_MANIFEST_V2_1.json')
        self.check('source.transport_roster_17',len(transport_manifest['files']) == transport_manifest['source_file_count'] == 17)
        for name,pin in transport_manifest['files'].items():
            self.check('source.transport_manifest.'+name,identity(self.raw['transport/'+name]) == pin)
        derivation = self.data('BASELINE_DERIVATION_V2.json')
        old_core = self.raw['baseline_reference/exact_async_core_abc52545.py']
        expected_core = old_core.decode().replace('owner=k%7; stamps[j]=max(0,k-((k+j)%7))',
            'owner=k%7; stamps[j]=7*(k//7)').replace(
            'stamps=[max(0,k-((k+j)%N))for j in range(N)]', 'stamps=[N*(k//N)for j in range(N)]')
        self.check('source.core_schedule_only', expected_core.encode() == self.raw['exact_async_core.py'] and
            derivation['baseline_core_sha256'] == identity(old_core)['sha256'] and
            derivation['coalesced_core_sha256'] == identity(self.raw['exact_async_core.py'])['sha256'] and
            derivation['baseline_freeze_sha256'] == BASELINE_FREEZE_SHA)
        for name, pin in derivation['shared_original_files'].items():
            self.check('source.shared_baseline_bytes.'+name, identity(self.raw[name]) == pin)
        public, bundle = self.data(ART+'result/HCSN_PUBLIC_RESULTS.json'), self.data(ART+'result/BUNDLE_EXECUTION.json')
        self.check('source.child_before_36_after_41', public['source_before'] == pins and public['source_after'] == bound)
        self.check('source.outer_before_after_41', bundle['source_before'] == bundle['source_after'] == bound)
        self.check('source.no_reported_change_or_error', all(x['source_unchanged'] and not x['source_before_errors'] and
            not x['source_after_errors'] and not x['errors'] for x in [public,bundle]))
        self.check('source.outer_archive_identity', bundle['archive'] == identity(archive_raw) and
            bundle['archive_members'] == 41 and bundle['archive_unpacked_bytes'] == sum(map(len,self.members.values())))
        self.check('source.exact_authorization_protocol', public['authorization'] == identity(self.members['admission/ACTUAL_AUTHORIZATION_V2.json']) and
            public['protocol'] == identity(self.raw['PROTOCOL_V2.json']) and public['source_freeze'] == identity(self.raw['SOURCE_FREEZE_V2.json']))
        self.metrics['sources'] = {'freeze': identity(self.raw['SOURCE_FREEZE_V2.json']), 'frozen_files':len(pins),
            'archive':identity(archive_raw),'archive_members':len(bound),'archive_unpacked_bytes':sum(map(len,self.members.values())),
            'outer_original':identity(original),'outer_compact':identity(final),
            'all_source_bytes_unchanged':public['source_unchanged'] and bundle['source_unchanged'],
            'AST_parse_is_syntax_only_no_source_execution':True}

    def prior_preparation(self):
        controls = self.data('qualification_v2/CACHE_CONTROLS.json')
        receipt = self.data('qualification_v2/CACHE_OPERATOR_RECEIPT.json')
        self.check('qualification.original_six_once', controls['attempted'] == controls['passed'] == 6 and
            [r['name'] for r in controls['cases']] == CASE_NAMES and all(r['passed'] and r['completed'] for r in controls['cases']) and
            receipt['qualification_dispatches_attempted'] == 1 and receipt['status'] == 'passed' and
            receipt['process']['known_successful_exit'] and receipt['source_unchanged'] and not receipt['errors'])
        self.check('qualification.fixed_source_no_real_graph', controls['source_freeze_sha256'] == receipt['source_freeze_sha256'] == FREEZE_SHA and
            controls['core_run_attempts'] == 1 and controls['cache_instances_created'] == 9 and
            controls['logical_cache_requests_attempted'] == 106 and controls['stub_oracle_calls'] == 52 and
            not controls['real_numeric_library_imported'] and all(controls[k] == 0 for k in [
            'real_graph_imports','real_graph_calls','Hessian_calls','old_target_solver_calls','TRUTHS_files_read',
            'actual_runs','cloud_runs','old_suite_runs']))
        self.check('qualification.evidence_hash', receipt['artifacts']['CACHE_CONTROLS.json'] ==
            identity(self.raw['qualification_v2/CACHE_CONTROLS.json']))
        prep = self.data('prepared_actual_v2/BUNDLE_PREPARATION.json')
        strip = self.data('transport/attempt_strip_v1/TRANSPORT_STRIP_RESULT_V1.json')
        indent = self.data('transport/attempt_indent_v2/TRANSPORT_INDENT_RESULT_V2.json')
        self.check('preparation.failed_builder_retained', prep['status'] == 'failed' and len(prep['errors']) == 1 and
            prep['errors'][0]['error'] == 'normal Colab executable source hard cap' and
            prep['runtime_source'] == identity(self.raw['transport/attempt_strip_v1/RECONSTRUCTED_ORIGINAL_4c97a4aa.py']) and
            prep['runtime_source']['bytes'] > prep['runtime_source_hard_cap_bytes'] == 262144 and prep['source_unchanged'] and
            all(prep[k] == 0 for k in ['actual_runs','real_graph_calls','runtime_execute_calls','runtime_plan_calls','stub_runs']))
        self.check('preparation.strip_still_over_cap_retained', strip['status'] == 'still_over_normal_cap' and
            not strip['within_normal_cap'] and strip['excess_bytes'] == 696 and strip['ast_full_equal'] and
            strip['original_inputs_unchanged'] and not strip['errors'] and
            all(strip[k] == 0 for k in ['cloud_calls','graph_calls','plan_calls','qualification_reruns','target_executions','target_module_imports']))
        self.check('preparation.indent_within_same_cap', indent['status'] == 'ready_for_root_review' and
            indent['within_normal_cap'] and indent['headroom_bytes'] == 846 and indent['ast_full_equal'] and
            indent['non_layout_tokens_equal'] and indent['raw_string_tokens_equal'] and indent['embedded_archive_bytes_equal'] and
            indent['original_inputs_unchanged'] and not indent['errors'] and not indent['cap_changed'] and
            all(indent[k] == 0 for k in ['cloud_calls','graph_calls','plan_calls','qualification_reruns','target_executions','target_module_imports']))
        for name, raw_name in [('original','transport/attempt_strip_v1/RECONSTRUCTED_ORIGINAL_4c97a4aa.py'),
                              ('first_candidate','transport/attempt_strip_v1/COMMENTS_BLANKS_ONLY.py'),
                              ('compact','transport/attempt_indent_v2/hcsn_coalesced_colab_compact_v2_1.py')]:
            self.check('preparation.identity.'+name, indent[name] == identity(self.raw[raw_name]))
        self.metrics['preparation_costs_separate_not_experiment'] = {
            'original_qualification_dispatches':1,'original_qualification_groups_passed':6,
            'qualification_child':receipt['process'],
            'qualification_parent_prefix':receipt['operator_cost_before_receipt_write'],
            'failed_builder':prep['cost_before_receipt'],
            'failed_builder_instrumented_read_bytes':prep['file_io']['instrumented_read_bytes'],
            'strip_still_over_cap':strip['cost_this_metadata_pass_only'],
            'indent_success':indent['cost_before_final_result_write'],
            'graph_calls_in_preparation':0,'qualification_reruns_by_this_audit':0}

    def transport(self):
        recovered = self.data('actual/REMOTE_RECEIPTS_RECOVERED.private.json')
        supplement = self.data('actual/RECOVERED_ROOT_STORES_SUPPLEMENT.private.json')
        followup = self.data('actual/RECOVERY_READONLY_OBSERVATIONS_V2.private.json')
        intent = self.data('actual/PLAN_AND_EXECUTE_INTENT_V2.private.json')
        def tool_body(key):
            envelope = followup[key]
            need(envelope['status'] == 'fulfilled' and not envelope['value']['isError'], 'recovery_tool_success')
            blocks = envelope['value']['content']
            need(len(blocks) == 1 and blocks[0]['type'] == 'text', 'one_recovery_body')
            return parse(blocks[0]['text'])
        execute_terminal = tool_body('hcsn_coalesced_execute_terminal_recovery_observation_v2')
        collect_tail = tool_body('hcsn_coalesced_collect_tail_recovery_observation_v2')
        remote = {'first_plan':self.data('actual/FIRST_PLAN_ATTEMPT_V2.private.json'),
            'second_plan_basis':intent['normal_ready_observation'],
            'second_plan':{'request':intent['plan_request'],
                'status':supplement['hcsn_coalesced_colab_plan_attempt2_body_0_v2'],
                'read':supplement['hcsn_coalesced_colab_plan_attempt2_body_1_v2']},
            'execute':{'request':recovered['hcsn_coalesced_colab_execute_request_v2'],
                'status':execute_terminal},
            'collect':{'status':recovered['hcsn_coalesced_colab_collect_body_0_v2'],
                'read_first':recovered['hcsn_coalesced_colab_collect_body_1_v2'],
                'read_tail':collect_tail}}
        transfer = self.data('actual/TRANSFER.private.json')
        local = self.data('actual/LOCAL_MATERIALIZATION_V2.json')
        def read_stream(stage, role, pieces):
            entry = remote[stage]
            status = entry['status']
            chunks = [entry[name][role] for name in pieces]
            content, offset = [], 0
            for i, chunk in enumerate(chunks):
                body = bytes.fromhex(chunk['bytes_hex'])
                self.check('transport.controller_stream.'+stage+'.'+role+'.'+str(i),
                    body.decode() == chunk['text'] and chunk['offset'] == offset and
                    chunk['next_offset'] == offset + len(body) and chunk['size'] == status['log_bytes'][role]['stored'] and
                    chunk['eof'] == (offset + len(body) == chunk['size']) and entry[pieces[i]]['audit_recorded'] is True and
                    entry[pieces[i]]['job_id'] == status['job_id'])
                content.append(body); offset += len(body)
            self.check('transport.controller_full_stream.'+stage+'.'+role, offset == status['log_bytes'][role]['stored'])
            return b''.join(content)
        bodies = {}
        for stage in ['first_plan','second_plan','collect']:
            names = ['read_first','read_tail'] if stage == 'collect' else ['read']
            status = remote[stage]['status']
            stdout = read_stream(stage,'stdout',names)
            # collect tail contains a second empty stderr record; verify each but do not concatenate its length twice.
            stderr = read_stream(stage,'stderr',names)
            self.check('transport.controller_terminal.'+stage,
                status['audit_recorded'] and status['exit_code'] == (2 if stage == 'first_plan' else 0) and
                not status['timed_out'] and not status['cancelled'] and not status['automatic_retry'] and
                status['terminal_publication_confirmed'] and status['output_complete'] and status['output_durable'] and
                all(status['log_synced'].values()) and not any(status['log_truncated'].values()) and
                not any(status['log_errors'].values()) and stderr == b'')
            bodies[stage] = parse(stdout)
        # The original parsed execute result survived. Its full raw stdout did not.
        # The terminal status below is a new readonly observation of the original job.
        bodies['execute'] = recovered['hcsn_coalesced_colab_execute_parsed_v2']
        status = execute_terminal
        self.check('transport.execute_terminal_recovery_observation',
            status['job_id'] == recovered['hcsn_coalesced_colab_execute_body_0_v2']['job_id'] and
            status['audit_recorded'] and status['state'] == 'succeeded' and status['exit_code'] == 0 and
            not status['timed_out'] and not status['cancelled'] and not status['automatic_retry'] and
            status['terminal_publication_confirmed'] and status['output_complete'] and status['output_durable'] and
            all(status['log_synced'].values()) and not any(status['log_truncated'].values()) and
            not any(status['log_errors'].values()) and status['log_bytes']['stdout']['stored'] == 11647 and
            status['log_bytes']['stderr']['stored'] == 0)
        original_collect = recovered['hcsn_coalesced_colab_collect_stdout_v2'].encode()
        first_chunk = bytes.fromhex(remote['collect']['read_first']['stdout']['bytes_hex'])
        tail_chunk = bytes.fromhex(collect_tail['stdout']['bytes_hex'])
        self.check('transport.original_collect_text_vs_recovery_tail',
            original_collect == first_chunk + tail_chunk and len(original_collect) == 16965 and
            len(first_chunk) == 16384 and len(tail_chunk) == 581 and
            parse(original_collect) == bodies['collect'] == recovered['hcsn_coalesced_colab_collect_parsed_v2'])
        self.check('transport.plan_intent_and_original_source_stage',
            bodies['second_plan'] == intent['plan'] and remote['second_plan']['status'] == intent['plan_status'] and
            base64.b64decode(recovered['hcsn_coalesced_colab_stage_request_v2']['data_base64'],validate=True) ==
            self.raw['transport/attempt_indent_v2/hcsn_coalesced_colab_compact_v2_1.py'])
        first = bodies['first_plan']
        self.check('transport.first_plan_busy_retained',
            first['ok'] is False and first['error']['code'] == 'NO_READY_ACCOUNT' and
            len(first['error']['details']['evaluation']['candidates']) == 3 and
            all('ACCOUNT_OR_REQUEST_BUSY' in r['blockers'] for r in first['error']['details']['evaluation']['candidates']) and
            remote['first_plan']['scientific_execution_submitted'] is False and
            remote['first_plan']['cloud_allocation_observed'] is False)
        plan, executed, collected = (bodies[k]['result'] for k in ['second_plan','execute','collect'])
        self.check('transport.collect_record_cross_binding', transfer['collected'] == bodies['collect'])
        self.check('transport.request_digest_provider_chain',
            all(x['request_id'] == REQUEST and x['provider'] == 'colab' and x['digest'] == plan['digest']
                for x in [plan,executed,collected]) and all(bodies[k]['ok'] for k in ['second_plan','execute','collect']))
        basis = remote['second_plan_basis']
        self.check('transport.new_plan_basis_record',
            basis['prior_plan_job'] == remote['first_plan']['status']['job_id'] and
            basis['prior_terminal'] == 'failed_exit_2_NO_READY_ACCOUNT' and
            basis['same_scientific_request_id'] is True and basis['new_scientific_execution_count'] == 0 and
            datetime.fromisoformat(first['error']['details']['evaluation']['observed_at']) <
            datetime.fromisoformat(basis['readiness_observed_at']) < datetime.fromisoformat(plan['created_at']))
        self.check('transport.normal_collect_and_release',
            plan['state'] == 'PLANNED' and executed['state'] == 'REMOTE_TERMINAL' and
            collected['state'] == 'COLLECTED' and collected['outcome']['compute_succeeded'] and
            collected['outcome']['provider_terminal_state'] == 'succeeded' and
            collected['receipts']['release']['phase'] == 'released')
        source_id = identity(self.raw['transport/attempt_indent_v2/hcsn_coalesced_colab_compact_v2_1.py'])
        self.check('transport.exact_runtime_source', all(x['intent']['source_sha256'] == source_id['sha256']
            for x in [plan,executed,collected]) and collected['receipts']['run']['code_sha256'] == source_id['sha256'] and
            remote['first_plan']['source_identity'] == source_id)
        receipts = collected['receipts']
        self.check('transport.one_scientific_submit',
            receipts['run']['submit_attempts'] == receipts['observation']['submit_attempts'] == 1 and
            receipts['submit_local']['submit_attempts'] == 0 and
            receipts['run']['job_id'] == receipts['observation']['job_id'] == receipts['submit_local']['job_id'] and
            receipts['run']['payload_sha256'] == receipts['observation']['payload_sha256'] == receipts['submit_local']['payload_sha256'])
        self.check('transport.one_allocation_kernel_release',
            receipts['allocate']['runtime_submit_attempts'] == receipts['bind']['kernel_submit_attempts'] ==
            receipts['release']['release_submit_attempts'] == 1)
        self.check('transport.cloud_execution_stopped',
            receipts['run']['cloud_execution_stopped'] and receipts['observation']['cloud_execution_stopped'] and
            not receipts['run']['local_only_cancel'] and receipts['run']['error_code'] is None)
        self.check('transport.resource_contract_consistent',
            all(receipts[k]['resource_contract'] == collected['intent']['colab_resource_contract']
                for k in ['run','observation','submit_local']) and collected['intent']['timeout'] == 300)
        local_pins = {r['name']: {k:r[k] for k in ['bytes','sha256']} for r in local['files']}
        local_rows = {r['name']:r for r in local['files']}
        self.check('transport.eleven_materialized_files', len(local_pins) == len(local['files']) == len(transfer['files']) == local['file_count'] == 11 and
            local['bytes'] == sum(v['bytes'] for v in local_pins.values()) == 540627)
        total_chunks = 0
        for row in transfer['files']:
            meta, chunks = row['manifest'], row['chunks']
            leaf = meta['local_name']
            pin = {k:meta[k] for k in ['bytes','sha256']}
            self.check('transport.file.'+leaf, pin == local_pins[leaf] == identity(self.raw[ART+leaf]))
            offset, pieces, versions = 0, [], set()
            for i, chunk in enumerate(chunks):
                body = base64.b64decode(chunk['data_base64'],validate=True)
                self.check('transport.chunk.'+leaf+'.'+str(i),
                    chunk['offset'] == offset and chunk['next_offset'] == offset+len(body) and
                    chunk['size'] == meta['bytes'] and chunk['path'] == meta['path'] and
                    identity(body)['sha256'] == chunk['chunk_sha256'] and chunk['eof'] == (i == len(chunks)-1))
                offset += len(body); pieces.append(body); versions.add(chunk['version']); total_chunks += 1
            self.check('transport.concat.'+leaf, offset == meta['bytes'] and len(versions) == 1 and
                b''.join(pieces) == self.raw[ART+leaf] and local_rows[leaf]['version'] in versions and
                len(chunks) == local_rows[leaf]['chunks'])
            name = ('stdout' if leaf == 'provider_stdout.log' else
                'stderr' if leaf == 'provider_stderr.log' else meta['name'])
            provider_pin = collected['artifact_manifest'][name]
            self.check('transport.provider_manifest.'+leaf,
                provider_pin['sha256'] == pin['sha256'] and
                provider_pin.get('bytes',provider_pin.get('size')) == pin['bytes'])
        self.check('transport.complete_artifact_manifest',
            collected['outputs']['missing_expected_artifacts'] == [] and
            collected['artifact_manifest'] == executed['artifact_manifest'])
        events = collected['events']
        self.check('transport.unique_run_effect',
            sum(e['event'] == 'effect_intent_persisted' and e.get('stage') == 'run' for e in events) == 1)
        durations = {}
        for stage in ['allocate','bind','submit_local','run','release']:
            starts = [e['at'] for e in events if e['event']=='effect_intent_persisted' and e.get('stage')==stage]
            ends = [e['at'] for e in events if e['event']=='effect_response_received' and e.get('stage')==stage]
            self.check('transport.effect_pair.'+stage,len(starts)==len(ends)==1)
            if len(starts)==len(ends)==1:
                durations[stage]=(datetime.fromisoformat(ends[0])-datetime.fromisoformat(starts[0])).total_seconds()
        self.provider = {'schema':'pft.hcsn.coalesced.provider-public-projection.v2',
            'original_receipts': {n:identity(self.raw['actual/'+n]) for n in
                ['REMOTE_RECEIPTS_RECOVERED.private.json','RECOVERED_ROOT_STORES_SUPPLEMENT.private.json',
                 'RECOVERY_READONLY_OBSERVATIONS_V2.private.json','TRANSFER.private.json','LOCAL_MATERIALIZATION_V2.json',
                 'FIRST_PLAN_ATTEMPT_V2.private.json','PLAN_AND_EXECUTE_INTENT_V2.private.json']},
            'recovery':{'executor_tmpfs_lost':True,'actual_artifacts_restored_from_original_stored_chunks':True,
                'scientific_reexecution_for_recovery':False,
                'execute_terminal_status':'new readonly observation of original job after executor reset',
                'execute_original_full_raw_stdout_recovered':False,
                'execute_original_parsed_result_recovered':True,
                'collect_tail':'new readonly tail of original job, exactly equal to suffix of retained original full stdout',
                'new_readonly_requests_by_root':2,'new_runtime_requests_by_this_audit':0},
            'request_id':REQUEST,'provider':'colab','request_digest':plan['digest'],'source':source_id,
            'first_plan':{'terminal_exit_code':2,'reason_code':'NO_READY_ACCOUNT',
                'busy_candidates':3,'science_submitted_in_bound_record':False,'cpu_seconds':None,
                'complete_wall_seconds':None,
                'normal_account_evaluation_elapsed_seconds':first['error']['details']['evaluation']['elapsed_seconds'],
                'scope':'failed planning; evaluation elapsed is not whole plan wall or scientific cost'},
            'second_plan_after_new_readiness_record':True,
            'readiness_full_original_receipt_in_this_input_set':False,
            'state':collected['state'],'outcome':collected['outcome'],'release_phase':receipts['release']['phase'],
            'scientific_submit_attempts':1,'runtime_submit_attempts':1,'kernel_submit_attempts':1,'release_submit_attempts':1,
            'cloud_execution_stopped':True,'resource_contract':collected['intent']['colab_resource_contract'],
            'controller_effect_elapsed_seconds_not_compute_or_billing':durations,
            'events':[{k:e[k] for k in ['at','event','stage'] if k in e} for e in events],
            'provider_total_cpu_seconds':None,'provider_billing_cost':None,
            'original_materialization_dispatch_wall_seconds':recovered['hcsn_coalesced_materialization_dispatch_v2']['wall_time_seconds'],
            'materialization_scope':'recorded local byte-writing command only, not all remote transfer or recovery cost',
            'unrelated_or_preexisting_unknown_jobs_closed':False}
        self.metrics['transport'] = {'artifact_files':11,'artifact_bytes':540627,'chunks_verified':total_chunks,
            'planning_attempts_in_bound_evidence':2,'scientific_submissions_in_bound_receipts':1,
            'release_confirmed':True,'recovery_scope':self.provider['recovery']}

    def geometry(self):
        design_name = 'fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json'
        prior_name = 'fixture_root/tools/hcsn/feature_centered_inverse_20261230_r2/RESULTS.json'
        design, prior = self.data(design_name), self.data(prior_name)
        selected = [r for r in self.data('TARGETS_ORIGINAL.json')['targets'] if r['name']=='clean_d2']
        need(len(selected)==1,'unique_clean_d2')
        self.matrix = tuple(tuple(F(x) for x in row) for row in design['preconditioner'])
        self.target = tuple(F(x) for x in selected[0]['target'])
        for x in [a for row in self.matrix for a in row]+list(self.target): self.track(x)
        trajectory = self.data(ART+'result/CORE_TRAJECTORY.json')
        profile, protocol = trajectory['profile'], self.data('PROTOCOL_V2.json')
        self.check('geometry.all_49_nonzero_terms',len(self.matrix)==7 and all(len(row)==7 for row in self.matrix) and
            all(x!=0 for row in self.matrix for x in row) and profile['matrix']==wire(self.matrix))
        self.check('geometry.original_target',profile['target']==wire(self.target) and
            profile['sources']['target_exact_decimals']==selected[0]['target'] and protocol['target']=='clean_d2')
        constants = {'B':7,'tau':6,'grid_bits':48,'rho':wire(RHO),'q':wire(Q),'epsilon':wire(EPS),
            'root_tolerance':wire(TOL),'initial_envelope':wire(E0),'initial_state':wire([F(0)]*7),
            'internal_wall_seconds':180,'max_events':130,'max_observations':141,'ownership':list(range(7)),
            'schedule':'owner=k%7; stamps[j]=7*(k//7)'}
        self.check('geometry.profile_constants',all(profile[k]==v for k,v in constants.items()))
        self.check('geometry.protocol_budget',protocol['epoch_events']==13 and protocol['max_events']==130 and
            protocol['max_graph_observations']==28 and protocol['max_logical_observations']==141 and
            protocol['automatic_retries']==0 and protocol['whole_point_cache'] is True and
            protocol['mpmath_version']=='1.3.0' and protocol['interval_decimal_precision']==80 and
            protocol['mode']=='one_serial_process_seven_logical_owners_coalesced' and
            protocol['cache_capacity']==28 and protocol['cache_retained_wire_cap']==4194304 and
            protocol['cache_failed_miss_policy']=='stop_without_retry')
        pin_names = ['TARGETS_ORIGINAL.json',prior_name,design_name,
            'fixture_root/tools/hcsn/feature_centered_inverse_20261230_r2/centered.py',
            'fixture_root/tools/hcsn/feature_identifiability_20261230_r2/model.py',
            'fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/interval_ad.py',
            'proof_snapshots/RAW_Q_AUDIT_V1.json','proof_snapshots/BRIDGE_THEORY_V1_ZH.md',
            'proof_snapshots/FORMATTER_STATIC_SOURCE_EXCERPTS_V1.json',
            'proof_snapshots/NEXT_EXPERIMENT_PROTOCOL_DRAFT_V1_ZH.md']
        self.graph_pins = {n:self.data('SOURCE_FREEZE_V2.json')['files'][n] for n in pin_names}
        guard = self.data('proof_snapshots/RAW_Q_AUDIT_V1.json')
        sources = {'fixed_repository_ref':'020b83f3208b06d1413e1da5642c6003ea6dd35f',
            'fixed_files':self.graph_pins,'center':design['center'],'coordinate_scales':design['coordinate_scales'],
            'fixed_maturity':'1','fixed_coupon':'6.39',
            'observation_order':[[r['asset'],r['channel']] for r in design['observations']],
            'target_name':'clean_d2','target_exact_decimals':selected[0]['target'],
            'A_exact_decimals':design['preconditioner'],'mpmath_required':'1.3.0','iv_dps':80,
            'endpoint_codec':'exact _mpi_ binary tuples','input_codec':'exact finite decimal of the dyadic grid point',
            'q_inference_assumption':guard['guard_assumption'],
            'source_freeze':identity(self.raw['SOURCE_FREEZE_V2.json']),
            'protocol':identity(self.raw['PROTOCOL_V2.json']),'request_id':REQUEST,
            'authorization':identity(self.members['admission/ACTUAL_AUTHORIZATION_V2.json']),
            'qualification':self.auth['qualification'],'root_review':self.auth['root_review'],
            'whole_observation_cache':{'capacity':28,'retained_canonical_wire_cap':4194304,'evictions':0,
                'producer':'trusted serial same process','failed_miss':'stop_without_retry',
                'key':'full exact context/profile/graph/arithmetic/precision and seven-coordinate bytes'}}
        self.check('geometry.complete_context',profile == constants | {'schema':'hepta.hcsn.async.context.v1',
            'sources':sources,'matrix':wire(self.matrix),'target':wire(self.target)})
        chosen = [r for r in prior['radius_attempts'] if r['radius_z']=='1e-5']
        need(len(chosen)==1,'unique_prior_radius')
        displayed = chosen[0]['q_upper']
        endpoints = [F(x.strip()) for x in displayed.strip('[]').split(',')]
        guarded = endpoints[1]+F(1,10**70)
        self.check('geometry.q_guard_exact',displayed==guard['raw_q_display'] and endpoints[0]==endpoints[1] and
            guarded==rat(guard['guarded_q_upper'])<Q and Q-guarded==rat(guard['strict_slack_to_new_q']) and
            rat(guard['display_guard'])==F(1,10**70))
        self.check('geometry.prior_source_chain',prior['accepted'] and chosen[0]['accepted'] and
            all(prior['checks'].values()) and all(chosen[0]['checks'].values()) and
            prior['fixed_design_sha256']==identity(self.raw[design_name])['sha256'] and
            all(identity(self.raw['fixture_root/'+n])['sha256']==sha for n,sha in prior['source_sha256'].items()
                if 'fixture_root/'+n in self.raw))
        self.check('geometry.context_digest',digest(profile)==trajectory['context'])
        packet = canonical({'context':trajectory['context'],'profile':profile})
        self.check('geometry.initial_seven_distributions',trajectory['initial_distribution']=={
            'per_recipient_bytes':len(packet),'recipients':7,'total_bytes':7*len(packet),'sha256':identity(packet)['sha256']})
        public = self.data(ART+'result/HCSN_PUBLIC_RESULTS.json')
        self.check('geometry.numeric_contract',public['binding']['numeric_library']=={
            'backend':'python','formal_library_verification':False,'iv_dps':80,'iv_prec':269,'version':'1.3.0'} and
            public['binding']['import_counts']=={'centered_module_attempted':1,'centered_module_completed':1,
                'numeric_library_attempted':1,'numeric_library_completed':1})
        self.metrics['geometry'] = {'target':'clean_d2','dimension':7,'nonzero_matrix_terms':49,
            'guarded_q_upper':wire(guarded),'q_used':wire(Q),
            'smallest_absolute_nonzero_coefficient':wire(min(abs(x) for row in self.matrix for x in row)),
            'full_numeric_library_formal_verification':False,
            'scope':'original fixed chart and whole-box result with explicit displayed-bound guard assumption'}

    def trajectory(self):
        t = self.data(ART+'result/CORE_TRAJECTORY.json')
        public = self.data(ART+'result/HCSN_PUBLIC_RESULTS.json')
        history = [vector(x) for x in t['history']]
        self.check('trajectory.complete_shape',len(history)==27 and len(t['events'])==26 and
            len(t['observations'])==29 and len(t['diagnostics'])==2)
        self.check('trajectory.initial_and_grid_box',history[0]==(F(0),)*7 and all(grid(x) for row in history for x in row))
        purposes = ['center_admission']
        for k in range(26):
            purposes.append('coordinate_'+str(k))
            if (k+1)%13==0: purposes.append('epoch_diagnostic_'+str((k+1)//13))
        reply_bytes, all_intervals = 0, []
        for i,rec in enumerate(t['observations']):
            x, vals = vector(rec['input']),intervals(rec['intervals'])
            for a,b in vals: self.track(a); self.track(b)
            all_intervals.append(vals)
            self.check('observation.identity.'+str(i),rec['index']==i and rec['purpose']==purposes[i] and
                rec['input_digest']==digest(x) and rec['status']=='completed' and all(grid(v) for v in x))
            self.check('observation.dyadic_endpoints.'+str(i),
                all(v.denominator&(v.denominator-1)==0 for pair in vals for v in pair))
            packet = canonical({'schema':'hepta.hcsn.async.reply.v1','context':t['context'],
                'input_digest':digest(x),'observation_index':i,
                'intervals':[{'observation':j,'bounds':pair} for j,pair in enumerate(vals)]})
            self.check('observation.fresh_complete_reply.'+str(i),
                packet==rec['reply_utf8'].encode() and len(packet)==rec['reply_bytes']<=262144)
            reply_bytes += len(packet)
        self.all_intervals = all_intervals
        center = [self.residual(row,self.target,all_intervals[0]) for row in self.matrix]
        self.check('trajectory.center_admission',t['center_admission']==wire({'transformed_intervals':center,'upper':norm(center)}) and norm(center)<=F(5,10**6))
        self.check('trajectory.initial_envelope_and_box',E0>=max(norm(center),EPS)/(1-Q) and norm(center)+Q*RHO+EPS<=RHO)
        errors, widths, quantization, ages, changed_events, query_bytes, commit_bytes = [],[],[],[],[],0,0
        for k,event in enumerate(t['events']):
            owner, stamp = k%7,7*(k//7)
            stamps = [stamp]*7
            x = history[stamp]
            oi = 1+k+k//13
            self.check('event.schedule_common_snapshot.'+str(k),event['event']==k and event['owner']==owner and
                event['stamps']==stamps and vector(event['input'])==x and event['observation_index']==oi and
                vector(t['observations'][oi]['input'])==x and all(0<=k-s<=6 for s in stamps))
            self.check('event.common_input_owner_identity.'+str(k),
                x[owner]==history[k][owner] and all(vector(event['input'])[j]==history[stamp][j] for j in range(7)))
            ages.extend(k-s for s in stamps)
            query = canonical({'schema':'hepta.hcsn.async.query.v1','context':t['context'],'event':k,'owner':owner,
                'reads':[{'coordinate':j,'state_index':stamps[j],'value':x[j]} for j in range(7)]})
            self.check('event.exact_query.'+str(k),query==event['query_utf8'].encode() and len(query)==event['query_bytes']<=32768)
            query_bytes += len(query)
            res = self.residual(self.matrix[owner],self.target,all_intervals[oi])
            bounds = tuple(self.track(x[owner]+v) for v in res)
            midpoint = self.track(self.track(bounds[0]+bounds[1])/2)
            # Fraction.__round__ implements exact nearest-even independently of the producer divmod branch.
            stored = F(round(midpoint*(1<<BITS)),1<<BITS)
            self.track(stored)
            error = max(abs(self.track(stored-bounds[0])),abs(self.track(stored-bounds[1])))
            self.check('event.interval_rounding_error.'+str(k),wire(bounds)==event['T_interval'] and
                wire(midpoint)==event['midpoint'] and wire(stored)==event['stored'] and
                wire(error)==event['total_error_upper'] and error<=EPS and grid(stored) and
                abs(stored-midpoint)<=F(1,1<<(BITS+1)))
            want = tuple(stored if j==owner else history[k][j] for j in range(7))
            self.check('event.only_owner_commit.'+str(k),event['status']=='committed' and history[k+1]==want and
                event['before_digest']==digest(history[k]) and event['after_digest']==digest(want))
            commit = canonical({'schema':'hepta.hcsn.async.commit.v1','context':t['context'],'event':k,'owner':owner,
                'before_digest':digest(history[k]),'after_digest':digest(want),'stored':stored})
            self.check('event.exact_commit.'+str(k),commit==event['commit_utf8'].encode() and len(commit)==event['commit_bytes'])
            commit_bytes += len(commit)
            errors.append(error); widths.append(bounds[1]-bounds[0]); quantization.append(abs(stored-midpoint))
            if history[k+1]!=history[k]: changed_events.append(k)
        self.check('trajectory.every_seven_owners_covered',
            all({r['owner'] for r in t['events'][j:j+7]}==set(range(7)) for j in range(20)))
        envelope, diagnostics = E0,[]
        for m,item in enumerate(t['diagnostics'],1):
            k,oi = 13*m,14*m
            vals = all_intervals[oi]
            transformed = [self.residual(row,self.target,vals) for row in self.matrix]
            upper = norm(transformed)
            posterior = self.track(upper/self.track(1-Q))
            envelope = self.track(self.track(Q*envelope)+EPS)
            raw = [(self.track(lo-y),self.track(hi-y)) for y,(lo,hi) in zip(self.target,vals)]
            want = {'epoch':m,'committed':k,'state':history[k],'observation_index':oi,
                'raw_observation_residuals':raw,'transformed_intervals':transformed,
                'transformed_residual_upper':upper,'posterior_root_distance_upper':posterior,
                'apriori_root_distance_upper':envelope,'root_tolerance_met':posterior<=TOL}
            self.check('diagnostic.exact_all_bounds.'+str(m),wire(want)==item and vector(t['observations'][oi]['input'])==history[k])
            diagnostics.append({'epoch':m,'committed':k,'transformed_residual_upper':wire(upper),
                'posterior_root_distance_upper':wire(posterior),'posterior_decimal_approximation':float(posterior),
                'apriori_root_distance_upper':wire(envelope),'raw_residual_intervals':wire(raw),
                'raw_residual_approximations':[[float(a),float(b)] for a,b in raw],
                'root_tolerance_met':posterior<=TOL})
        self.check('trajectory.first_checked_success_stop',not diagnostics[0]['root_tolerance_met'] and
            diagnostics[1]['root_tolerance_met'] and t['status']=='target_reached' and t['root_tolerance_met'] and
            vector(t['final_state'])==history[-1])
        counts = {'commit_bytes':commit_bytes,'query_bytes':query_bytes,'reply_bytes':reply_bytes,
            'events_attempted':26,'events_committed':26,'observation_attempts':29,
            'observations_completed':29,'oracle_attempted':29,'oracle_returned':29}
        self.check('trajectory.complete_core_counts',t['counts']==public['core_counts']==counts)
        logical = t['initial_distribution']['total_bytes']+query_bytes+reply_bytes+commit_bytes
        self.check('trajectory.logical_bytes',logical==t['logical_encoded_bytes']==public['logical_encoded_bytes'])
        arithmetic = {'attempted':7*7*6+26*(7*6+6)+2*(7*7*6+18),'rounds':26,
            'number_checks':3*2166+56+29*28+26*7+26*2,'max_bits':self.max_bits}
        arithmetic['executed']=arithmetic['completed']=arithmetic['attempted']
        self.check('trajectory.explicit_arithmetic_counts',arithmetic==t['arithmetic'] and self.max_bits<=8192 and arithmetic['attempted']<=500000)
        last = t['diagnostics'][-1]
        self.check('trajectory.public_final_bounds',public['final_bounds']=={k:v for k,v in last.items() if k not in ['state','observation_index']})
        posterior = rat(last['posterior_root_distance_upper'])
        scales = tuple(F(x) for x in t['profile']['sources']['coordinate_scales'])
        self.check('trajectory.physical_coordinate_bounds',public['physical_parameter_distance_upper_by_coordinate']==wire([abs(s)*posterior for s in scales]))
        journal_rows = [{'kind':'actual_start','request_id':REQUEST,'source_freeze_sha256':FREEZE_SHA}]
        for i,purpose in enumerate(purposes):
            journal_rows.extend([{'kind':'observation_started','index':i,'purpose':purpose},
                {'kind':'observation_finished','index':i,'status':'completed'}])
            if purpose.startswith('coordinate_'):
                k=int(purpose.split('_')[1])
                journal_rows.append({'kind':'event_finished','event':k,'status':'committed','committed':k+1})
        journal = b''.join(canonical(x)+b'\n' for x in journal_rows)
        self.check('trajectory.ordered_journal',self.raw[ART+'result/HCSN_JOURNAL.jsonl']==journal and
            public['journal']=={'entries_attempted':len(journal_rows),'entries_completed':len(journal_rows),'bytes_written':len(journal)})
        self.metrics['trajectory'] = {'commits':26,'actual_state_changes':len(changed_events),'changed_event_indices':changed_events,
            'unchanged_commit_indices':[k for k in range(26) if k not in changed_events],
            'history_states':len(history),'owner_counts':dict(Counter(e['owner'] for e in t['events'])),
            'read_age_counts':dict(Counter(ages)),'maximum_read_age':max(ages),'diagnostics':diagnostics,
            'maximum_total_coordinate_error':wire(max(errors)),'maximum_coordinate_interval_width':wire(max(widths)),
            'maximum_quantization_error':wire(max(quantization)),'center_transformed_residual_upper':wire(norm(center)),
            'final_state_exact':wire(history[-1]),'final_state_decimal_approximations':list(map(float,history[-1])),
            'physical_parameter_distance_upper_by_coordinate':public['physical_parameter_distance_upper_by_coordinate'],
            'arithmetic':arithmetic,'journal_entries':len(journal_rows),
            'logical_bytes':{'initial_seven_copies':t['initial_distribution']['total_bytes'],'queries':query_bytes,
                'replies':reply_bytes,'commits':commit_bytes,'total':logical},
            'raw_binary_mpmath_endpoint_tuples_saved':False,
            'interval_scope':'stored canonical dyadic endpoint values verified; original conversion remains source-bound, not graph rerun'}

    def cache_and_observers(self):
        t = self.data(ART+'result/CORE_TRAJECTORY.json')
        cached = self.data(ART+'result/CACHE_TRACE.json')
        observer = self.data(ART+'result/OBSERVER_TRACE.json')
        public = self.data(ART+'result/HCSN_PUBLIC_RESULTS.json')
        pins = self.data('SOURCE_FREEZE_V2.json')['files']
        cache_identity = {'context':t['context'],'profile':t['profile'],'graph':self.graph_pins,
            'arithmetic':{'source_freeze':identity(self.raw['SOURCE_FREEZE_V2.json']),
                'numeric_library':public['binding']['numeric_library'],'endpoint_codec':pins['exact_endpoint_codec.py'],
                'observer_wrapper':pins['observed_point.py'],'cache_source':pins['whole_observation_cache.py']},
            'precision':{'iv_dps':80,'iv_prec':269,'grid_bits':48}}
        identity_raw = canonical(cache_identity)
        self.check('cache.complete_identity_cap',len(identity_raw)<=65536 and digest(t['profile'])==t['context'])
        self.check('cache.record_rosters',len(cached['records'])==len(t['observations'])==29 and len(observer['points'])==5)
        entries, misses, hits = {},[],[]
        retained, key_bytes, payload_bytes = 0,0,0
        for i,(logical,row) in enumerate(zip(t['observations'],cached['records'])):
            x, vals = vector(logical['input']),intervals(logical['intervals'])
            point_raw = canonical(x)
            key = (identity_raw,point_raw)
            keywire = len(identity_raw).to_bytes(8,'big')+identity_raw+point_raw
            payload = canonical(vals)
            self.check('cache.full_key_binding.'+str(i),row['logical_index']==i and row['context']==t['context'] and
                row['purpose']==logical['purpose'] and row['identity_sha256']==identity(identity_raw)['sha256'] and
                row['input_digest']==identity(point_raw)['sha256']==logical['input_digest'] and
                row['key_sha256']==identity(keywire)['sha256'] and row['key_wire_bytes']==len(keywire) and
                len(point_raw)<=8192 and all(grid(v) for v in x))
            self.check('cache.payload_binding.'+str(i),row['intervals_sha256']==identity(payload)['sha256'] and row['payload_bytes']==len(payload))
            key_bytes += len(keywire)
            if key in entries:
                first,miss_index,old_payload = entries[key]
                self.check('cache.hit_exact_existing_entry.'+str(i),
                    row['status']=='hit' and row['hit'] is True and
                    row['miss_evaluation_attempted'] is False and row['miss_evaluation_returned'] is False and
                    row['source_miss_index']==miss_index and payload==old_payload and first<i and
                    'oracle_cpu_seconds' not in row and 'oracle_wall_seconds' not in row)
                hits.append(i)
            else:
                miss_index = len(entries)
                self.check('cache.miss_exact_first_occurrence.'+str(i),
                    row['status']=='miss_completed' and row['hit'] is False and
                    row['miss_evaluation_attempted'] is True and row['miss_evaluation_returned'] is True and
                    row['source_miss_index']==miss_index and len(entries)<28)
                entries[key] = (i,miss_index,payload)
                retained += len(keywire)+len(payload)
                payload_bytes += len(payload)
                p = observer['points'][miss_index]
                self.check('observer.miss_source_identity.'+str(miss_index),
                    p['index']==miss_index and p['input_digest']==digest(x) and p['purpose']==logical['purpose'] and
                    p['status']=='completed' and p['point_attempted'] is True and p['point_returned'] is True and
                    p['class_restored'] is True and p['exact_decimal_input']==[decimal_exact(v) for v in x] and
                    tuple(F(v) for v in p['exact_decimal_input'])==x)
                self.check('observer.complete_four_assets.'+str(miss_index),
                    p['constructor']['attempted']==p['constructor']['completed']==1 and
                    p['asset_cache_blocks_completed']==4 and p['selected_values_returned']==p['selected_intervals_decoded']==7 and
                    [a['asset'] for a in p['assets']]==['80','90','100','150'] and
                    all(a[k] is True for a in p['assets'] for k in
                        ['equity_attempted','equity_completed','first_hit_attempted','first_hit_completed']))
                codec = {'binary_endpoint_attempted':14,'binary_endpoint_completed':14,
                    'decimal_encode_attempted':7,'decimal_encode_completed':7,
                    'graph_input_encode_attempted':1,'graph_input_encode_completed':1,
                    'interval_decode_attempted':7,'interval_decode_completed':7,
                    'maximum_fraction_bits_observed':max(max(abs(v.numerator).bit_length(),v.denominator.bit_length())
                        for v in list(x)+[z for pair in vals for z in pair])}
                self.check('observer.endpoint_codec_counts.'+str(miss_index),p['codec']==codec)
                self.check('observer.CDF_counts.'+str(miss_index),p['CDF_requests_observed']==120 and p['CDF_cache_entries_observed']==30)
                values = [p['cpu_seconds'],p['wall_seconds'],p['constructor']['cpu_seconds'],p['constructor']['wall_seconds']]
                values += [a[k] for a in p['assets'] for k in
                    ['equity_wall_seconds','equity_cpu_seconds','first_hit_wall_seconds','first_hit_cpu_seconds']]
                self.check('observer.costs_nonnegative.'+str(miss_index),all(finite_nonnegative(v) for v in values))
                self.check('cache.observer_included_cost.'+str(i),
                    finite_nonnegative(row['oracle_cpu_seconds']) and finite_nonnegative(row['oracle_wall_seconds']) and
                    row['oracle_cpu_seconds']>=p['cpu_seconds'] and row['oracle_wall_seconds']>=p['wall_seconds'] and
                    row['cpu_seconds']>=row['oracle_cpu_seconds'] and row['wall_seconds']>=row['oracle_wall_seconds'])
                misses.append({'logical_index':i,'purpose':logical['purpose'],'source_miss_index':miss_index,
                    'input_digest':digest(x),'key_wire_bytes':len(keywire),'payload_bytes':len(payload)})
            self.check('cache.retention_and_cost.'+str(i),row['retained_entries_after']==len(entries) and
                retained<=4194304 and finite_nonnegative(row['cpu_seconds']) and finite_nonnegative(row['wall_seconds']))
        counts = {k:29 for k in ['logical_attempted','logical_returned','lookups_attempted','lookups_completed',
            'identity_serializations','input_serializations']}
        counts.update({k:5 for k in ['misses','miss_evaluations_attempted','miss_evaluations_returned',
            'misses_completed','insertions_attempted','insertions_completed','payload_serializations']})
        counts.update(hits=24,misses_failed=0,insertions_rolled_back=0,explicit_sha256_calls=29*4+5,
            serialized_key_bytes_processed=key_bytes,payload_bytes_encoded=payload_bytes)
        self.check('cache.aggregate_all_fields',cached['counts']==public['cache_counts']==counts and len(entries)==len(misses)==5 and len(hits)==24)
        self.check('cache.final_capacity_no_eviction',cached['capacity']==28 and cached['evictions']==0 and
            cached['retained_entries']==public['retained_cache_entries']==5 and
            cached['retained_wire_bytes']==public['retained_cache_wire_bytes']==retained and
            cached['status']=='ready' and cached['failed_miss_retry_allowed'] is False and not cached['physical_network_measured'])
        observed_counts = {k:5 for k in ['constructors_attempted','constructors_completed','entries',
            'observer_returned','point_attempted','point_returned']}
        observed_counts.update({k:20 for k in ['equity_attempted','equity_completed','first_hit_attempted','first_hit_completed']})
        observed_counts['selected_intervals_decoded']=35
        self.check('observer.aggregate_all_fields',observer['counts']==public['observed_counts']==observed_counts and
            observer['whole_point_cache_hits']==0 and public['whole_point_cache_hits']==24 and
            public['real_graph_point_calls_attempted']==public['real_graph_point_calls_returned']==5)
        self.check('cache.body_cost_is_record_sum',
            cached['cost']['cpu_seconds_including_oracle']==sum(r['cpu_seconds'] for r in cached['records']) and
            cached['cost']['wall_seconds_including_oracle']==sum(r['wall_seconds'] for r in cached['records']))
        final_index = t['diagnostics'][-1]['observation_index']
        last_row = cached['records'][final_index]
        self.check('cache.final_diagnostic_exact_reuse',
            last_row['hit'] is True and last_row['source_miss_index']==4 and
            vector(t['observations'][final_index]['input'])==vector(t['observations'][23]['input']) and
            t['history'][21]==t['history'][26] and
            all(t['history'][k]==t['history'][k+1] for k in range(21,26)))
        points = observer['points']; assets=[a for p in points for a in p['assets']]
        nested = {'point_cpu':stat([p['cpu_seconds'] for p in points]),'point_wall':stat([p['wall_seconds'] for p in points]),
            'constructor_cpu':stat([p['constructor']['cpu_seconds'] for p in points]),
            'constructor_wall':stat([p['constructor']['wall_seconds'] for p in points])}
        for method in ['equity','first_hit']:
            for clock in ['wall','cpu']:
                nested[method+'_'+clock]=stat([a[method+'_'+clock+'_seconds'] for a in assets])
        self.metrics['cache'] = {'identity_sha256':identity(identity_raw)['sha256'],'identity_bytes':len(identity_raw),
            'logical_requests':29,'hits':24,'misses':5,'miss_records':misses,'hit_logical_indices':hits,
            'key_comparison':'full canonical identity bytes plus exact seven-coordinate bytes; digests are evidence bindings',
            'counts':counts,'retained_entries':5,'retained_canonical_wire_bytes':retained,
            'retained_wire_is_not_python_heap_or_network_bytes':True,
            'final_diagnostic_reuses_exact_unchanged_state_21_through_26':True,
            'cache_hit_speedup_is_not_isolated_from_schedule_change':True}
        self.metrics['observations'] = {'aggregate_counts':observed_counts,'asset_blocks':20,
            'selected_intervals':35,'binary_endpoints_decoded':70,
            'CDF_requests':sum(p['CDF_requests_observed'] for p in points),
            'CDF_cache_entries_created':sum(p['CDF_cache_entries_observed'] for p in points),
            'intra_point_CDF_hits_source_derived':sum(p['CDF_requests_observed']-p['CDF_cache_entries_observed'] for p in points),
            'unique_real_point_inputs':len({p['input_digest'] for p in points}),
            'nested_costs_not_additive_to_core_or_child':nested}

    def costs_and_comparison(self):
        t = self.data(ART+'result/CORE_TRAJECTORY.json')
        public = self.data(ART+'result/HCSN_PUBLIC_RESULTS.json')
        cost = self.data(ART+'result/HCSN_COST.json')
        bundle = self.data(ART+'result/BUNDLE_EXECUTION.json')
        cached = self.data(ART+'result/CACHE_TRACE.json')
        proc = bundle['process']
        self.check('cost.enforced_profile',proc['profile']==self.data('PROTOCOL_V2.json')['actual_profile'] and
            public['environment']['address_space']==[536870912]*2 and public['environment']['cpu_seconds']==[210,211] and
            public['environment']['file_bytes']==[8388608]*2 and len(public['environment']['affinity'])==1)
        self.check('cost.normal_child_terminal_no_retry',
            proc['process_start_attempted']==proc['process_started']==1 and proc['child_exit_code']==0 and
            proc['child_terminal_received'] and proc['known_successful_exit'] and proc['complete_child_cost_available'] and
            proc['terminal_observed_stage']=='normal_wait' and not proc['terminal_unknown'] and
            not proc['wall_budget_exhausted'] and not proc['scientific_retry_performed'] and
            not proc['errors'] and not proc['cleanup_errors'] and proc['cleanup_attempted'] and proc['cleanup_completed'] and
            proc['cleanup_kill_attempted']==proc['cleanup_kill_sent']==0 and proc['descendants_authorized']==0)
        self.check('cost.wait4_cpu_sum',proc['whole_child_tree_cpu_seconds']==
            proc['observed_wait4_usage']['cpu_user_seconds']+proc['observed_wait4_usage']['cpu_system_seconds'])
        self.check('cost.prefix_and_complete_scopes',
            cost['core_body']==t['body_cost'] and cost['numeric_import']==public['binding']['import_cost'] and
            cost['cache_body_including_oracle']==cached['cost'] and
            cost['sum_cache_oracle_cpu_seconds']==sum(r.get('oracle_cpu_seconds',0.0) for r in cached['records']) and
            cost['self_cpu_seconds_before_final_artifacts']<=proc['whole_child_tree_cpu_seconds'] and
            cost['wall_seconds_before_final_artifacts']<=proc['whole_child_tree_wall_seconds']<=bundle['operator_cost_before_receipt_write']['wall_seconds'] and
            cached['cost']['cpu_seconds_including_oracle']<=t['body_cost']['cpu_seconds']<=cost['self_cpu_seconds_before_final_artifacts'] and
            cached['cost']['wall_seconds_including_oracle']<=t['body_cost']['wall_seconds']<180 and
            proc['whole_child_tree_wall_seconds']<240)
        io_rows = public['file_io']['file_events']
        self.check('cost.child_instrumented_read_ledger',
            len(io_rows)==public['file_io']['file_reads_attempted']==public['file_io']['file_reads_completed']==82 and
            all(r['attempted'] and r['completed'] for r in io_rows) and
            sum(r['bytes_returned'] for r in io_rows)==public['file_io']['instrumented_read_bytes']==cost['instrumented_file_read_bytes']==1929850)
        outer_io = bundle['file_io']
        self.check('cost.outer_instrumented_read_ledger',outer_io=={
            'source_before':{'attempted':41,'completed':41,'bytes_read':964925},
            'source_after':{'attempted':41,'completed':41,'bytes_read':964925},
            'artifacts':{'attempted':8,'completed':8,'bytes_read':487555}} and bundle['artifact_bytes_read']==487555)
        for name,pin in bundle['artifacts'].items():
            self.check('cost.outer_artifact_hash.'+name,identity(self.raw[ART+name])==pin)
        for name,pin in public['artifacts'].items():
            self.check('cost.child_artifact_hash.'+name,identity(self.raw[ART+'result/'+name])==pin)
        self.check('cost.stdout_equal_objects',parse(self.raw[ART+'CHILD_STDOUT.txt'])==public and
            parse(self.raw[ART+'provider_stdout.log'])==bundle and self.raw[ART+'CHILD_STDERR.txt']==self.raw[ART+'provider_stderr.log']==b'')
        self.check('cost.outer_child_claim_equal',bundle['child_claim']=={k:public[k] for k in bundle['child_claim']})
        self.check('scope.one_scientific_core',
            public['core_attempted']==public['core_returned']==1 and public['automatic_retries']==bundle['automatic_retries']==0 and
            all(public[k]==0 for k in ['Hessian_calls','TRUTHS_files_read','new_LLM_weights','old_target_solver_calls']))
        self.check('scope.fixed_goal_and_workers',public['goal_success'] and bundle['goal_success'] and
            public['status']=='target_reached' and bundle['status']=='passed' and
            public['physical_workers']==bundle['physical_workers']==t['physical_workers']==1 and
            public['logical_owners']==bundle['logical_owners']==t['logical_owners']==7 and
            not public['physical_network_measured'] and not t['physical_network_measured'] and not bundle['physical_network_measured'])
        original = self.data('baseline/PEER_AUDIT_RESULTS_V1.json')
        self.check('comparison.previous_audit_binding',
            identity(self.raw['baseline/PEER_AUDIT_RESULTS_V1.json'])['sha256']==
            'b677c8cce427c8557ad6f9637d8dde5705333a238c0fbd6b07f77faa5ba3f1a1' and
            original['status']=='passed' and original['checks_passed']==original['checks_attempted']==618 and
            original['source']['sha256']=='3824a573584bd8035ffc7a56f455dddedd524e09414f9bbc4f9bdf728cd98a1f')
        old = original['metrics']
        external_id = identity(self.raw['external/EXTERNAL_HCSN_COMMIT_AUDIT_V1_ZH.md'])
        self.check('comparison.external_static_review_identity',external_id['sha256']==
            '2d8b1c2a48a136afe77dc6acdcbbfb355b6495b2dff0011bbcd3e845f3d45747')
        old_cpu = old['costs']['complete_owned_child_cpu_seconds']
        old_wall = old['costs']['complete_owned_child_wall_seconds']
        new_cpu,new_wall = proc['whole_child_tree_cpu_seconds'],proc['whole_child_tree_wall_seconds']
        self.metrics['costs'] = {'complete_owned_child_cpu_seconds':new_cpu,
            'complete_owned_child_wall_seconds':new_wall,'owned_child_peak_rss_kib':proc['waited_process_peak_rss_kib'],
            'core_body':t['body_cost'],'child_prefix':cost,'outer_parent_prefix':bundle['operator_cost_before_receipt_write'],
            'disjoint_parent_prefix_plus_child_cpu_seconds':new_cpu+bundle['operator_cost_before_receipt_write']['self_cpu_seconds'],
            'instrumented_child_read_bytes':1929850,'instrumented_outer_read_bytes':2417405,
            'instrumented_both_process_read_bytes':4347255,'full_physical_io_bytes':None,
            'provider_total_cpu_seconds':None,'provider_billing_cost':None,
            'nested_point_cache_core_child_times_must_not_be_added':True,
            'parent_peak_RSS_and_child_peak_RSS_must_not_be_added':True,
            'audit_cost_is_separate_from_all_original_costs':True}
        self.metrics['comparison'] = {'baseline_audit':identity(self.raw['baseline/PEER_AUDIT_RESULTS_V1.json']),
            'baseline_science_reruns':0,'baseline_audit_reruns':0,
            'interpretation':'two recorded single runs; schedule and whole-point cache changed together; not a cache-only or statistical speedup estimate',
            'baseline':{'commits':old['trajectory']['commits'],'real_points':old['observations']['aggregate_counts']['point_returned'],
                'child_cpu_seconds':old_cpu,'child_wall_seconds':old_wall,
                'logical_bytes':old['trajectory']['logical_bytes']['total'],
                'final_posterior':old['trajectory']['diagnostics'][-1]['posterior_root_distance_upper']},
            'coalesced':{'commits':26,'real_points':5,'child_cpu_seconds':new_cpu,'child_wall_seconds':new_wall,
                'logical_bytes':public['logical_encoded_bytes'],'final_posterior':public['final_bounds']['posterior_root_distance_upper']},
            'observed_child_cpu_difference_seconds':new_cpu-old_cpu,
            'observed_child_wall_difference_seconds':new_wall-old_wall,
            'observed_child_cpu_ratio_new_over_old':new_cpu/old_cpu,
            'observed_child_wall_ratio_new_over_old':new_wall/old_wall,
            'actual_points_difference':5-old['observations']['aggregate_counts']['point_returned'],
            'logical_encoded_bytes_difference':public['logical_encoded_bytes']-old['trajectory']['logical_bytes']['total'],
            'physical_network_performance_measured':False,
            'external_static_review':external_id,
            'external_saved_results_not_executed_by_this_thread':[
                {'kind':'raw_binary_q_setup','new_derivative_graph_calls':2,'child_cpu_seconds':5.378357,
                    'child_wall_seconds':5.777305095},
                {'kind':'external_local_async','new_strict_points':29,'child_cpu_seconds':21.556816,
                    'child_wall_seconds':26.447008529},
                {'kind':'synchronous_fixed_A','new_strict_points':2,'child_cpu_seconds':0.905547,
                    'child_wall_seconds':0.918913223},
                {'kind':'structured_proposal_plus_original_gate','new_strict_points':1,'child_cpu_seconds':1.1022,
                    'child_wall_seconds':1.131408780}],
            'external_comparison_scope':'source cited from independent static review; local environment, not same-hardware comparison to this Colab run; no external code rerun here',
            'external_shared_setup_scope':'sync and structured reuse saved q/center; q setup is separate work, not free; original coalesced performs its own center admission',
            'prior_29_point_baseline_is_not_claimed_best_known':True,
            'raw_binary_q_strengthening':'posthoc conditional same-graph evidence; original freeze and displayed-guard execution provenance unchanged; root records separate acceptance'}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--manifest-sha256',required=True)
    parser.add_argument('--locators',type=Path,required=True)
    parser.add_argument('--locators-sha256',required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    start,cpu=time.perf_counter(),time.process_time()
    args.out.mkdir(parents=False,exist_ok=False)
    result={'schema':'pft.hcsn.coalesced.readonly-independent-audit.v2','status':'started',
        'source':identity(Path(__file__).read_bytes()),'checks':[],'metrics':{},'errors':[],
        'graph_imports':0,'graph_calls':0,'numeric_library_imports':0,'old_tests_or_solvers':0,
        'cloud_calls':0,'scientific_reruns':0,
        'scope':'saved rational values and source/provenance replay; no graph or numerical-library execution'}
    def save(name,value):
        body=json.dumps(wire(value),sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
        with (args.out/name).open('xb') as stream:
            stream.write(body);stream.flush();os.fsync(stream.fileno())
    save('AUDIT_STARTED_V2.json',result)
    manifest,locators,raw,audit=None,None,{},None
    try:
        raw_manifest,args_locator=args.manifest.read_bytes(),args.locators.read_bytes()
        result.update(input_manifest=identity(raw_manifest),input_locators_private_identity=identity(args_locator))
        need(result['input_manifest']['sha256']==args.manifest_sha256,'manifest_sha')
        need(result['input_locators_private_identity']['sha256']==args.locators_sha256,'locators_sha')
        manifest,locators=parse(raw_manifest),parse(args_locator)
        need(manifest['schema']=='pft.hcsn.coalesced.audit-inputs.v2' and
            locators['schema']=='pft.hcsn.coalesced.audit-locators.private.v2','manifest_schema')
        need(set(manifest['files'])==set(locators['files']),'full_locator_roster')
        need(1<=len(manifest['files'])<=128 and sum(p['bytes'] for p in manifest['files'].values())<=16777216,'bounded_input_set')
        result['audit_resource_limits']={'affinity':sorted(os.sched_getaffinity(0)),
            'address_space':list(resource.getrlimit(resource.RLIMIT_AS)),
            'cpu_seconds':list(resource.getrlimit(resource.RLIMIT_CPU)),
            'file_bytes':list(resource.getrlimit(resource.RLIMIT_FSIZE))}
        need(len(result['audit_resource_limits']['affinity'])==1,'one_cpu_affinity')
        need(result['audit_resource_limits']['address_space']==[536870912]*2 and
            result['audit_resource_limits']['cpu_seconds']==[30,31] and
            result['audit_resource_limits']['file_bytes']==[8388608]*2,'exact_audit_profile')
        result['input_loads']={'attempted':0,'completed':0,'bytes':0}
        for name,pin in manifest['files'].items():
            result['input_loads']['attempted']+=1
            path=Path(locators['files'][name])
            need(path.is_absolute() and not path.is_symlink() and path.is_file(),'regular_absolute_input')
            need(type(pin['bytes'])is int and 0<=pin['bytes']<=8388608,'input_size_cap')
            with path.open('rb') as stream:
                body=stream.read(pin['bytes']+1)
            result['input_loads']['bytes']+=len(body)
            need(identity(body)==pin,'bound_input_identity')
            raw[name]=body
            result['input_loads']['completed']+=1
        result['input_identities_verified_before']=len(raw)
        audit=Audit(raw)
        result['checks'],result['metrics']=audit.checks,audit.metrics
        for label,fn in [('source',audit.sources),('preparation',audit.prior_preparation),
            ('transport',audit.transport),('geometry',audit.geometry),('trajectory',audit.trajectory),
            ('cache',audit.cache_and_observers),('costs',audit.costs_and_comparison)]:
            audit.group(label,fn)
        save('PROVIDER_RECEIPTS_PUBLIC_PROJECTION_V2.json',audit.provider)
    except BaseException as error:
        result['errors'].append({'stage':'audit','error_type':type(error).__name__})
    finally:
        if manifest is not None and locators is not None:
            verified=0
            for name,pin in manifest['files'].items():
                try:
                    path=Path(locators['files'][name])
                    with path.open('rb') as stream: body=stream.read(pin['bytes']+1)
                    passed=identity(body)==pin
                    result['checks'].append({'check':'input_unchanged_after.'+name,'passed':passed})
                    verified+=passed
                except BaseException as error:
                    result['checks'].append({'check':'input_unchanged_after.'+name,'passed':False,
                        'error_type':type(error).__name__})
            result['input_identities_verified_after']=verified
        result['loaded_forbidden_numeric_modules']=sorted(k for k in sys.modules
            if k=='mpmath' or k.startswith('mpmath.') or k=='numpy' or k.startswith('numpy.'))
        result['checks'].append({'check':'audit.no_numeric_library_loaded','passed':not result['loaded_forbidden_numeric_modules']})
        for label,path,pin in [('source',Path(__file__),result['source']),
            ('manifest',args.manifest,result.get('input_manifest')),
            ('locators',args.locators,result.get('input_locators_private_identity'))]:
            try: passed=pin is not None and identity(path.read_bytes())==pin
            except BaseException: passed=False
            result['checks'].append({'check':'audit.own_'+label+'_unchanged','passed':passed})
        result['checks_attempted']=len(result['checks'])
        result['checks_passed']=sum(x['passed'] for x in result['checks'])
        result['status']='passed' if result['checks'] and not result['errors'] and result['checks_attempted']==result['checks_passed'] else 'failed'
        result['audit_cost_before_final_result_write']={'wall_seconds':time.perf_counter()-start,
            'self_cpu_seconds':time.process_time()-cpu,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'scope':'this independent audit only; not original experiment cost'}
        save('PEER_AUDIT_RESULTS_V2.json',result)
    print(json.dumps({'status':result['status'],'checks_attempted':result['checks_attempted'],
        'checks_passed':result['checks_passed'],'errors':result['errors'],
        'failed_checks':[r for r in result['checks'] if not r['passed']],
        'audit_cost':result['audit_cost_before_final_result_write']},sort_keys=True),flush=True)
    return 0 if result['status']=='passed' else 1

if __name__=='__main__':
    raise SystemExit(main())


