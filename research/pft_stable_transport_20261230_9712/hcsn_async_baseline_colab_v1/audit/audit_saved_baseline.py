"""Independent stdlib-only audit of immutable HCSN artifacts; no graph imports."""
import argparse
import base64
from collections import Counter
from datetime import datetime
from fractions import Fraction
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
import zipfile

F = Fraction
FREEZE_SHA = 'f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523'
REQUEST = 'pft971240-hcsn-async-baseline-colab-v1'
ART = 'actual_colab_v1/artifacts/'
N, BITS, Q, RHO, EPS = 7, 48, F(3, 10), F(1, 100000), F(1, 10**14)
TOL, E0 = F(1, 10**10), F(1, 140000)
SOURCE_CASES = [
    'exact_binary_and_decimal_codecs', 'nearest_even_and_signed_interval_oracle',
    'query_and_complete_seven_observations', 'one_positive_7D_affine_trajectory',
    'overwide_interval_no_commit', 'observed_asset_prefix_and_class_restore',
    'journal_start_zero_oracle', 'primary_oracle_secondary_journal']


def need(condition, label):
    if not condition:
        raise ValueError(label)


def unique(pairs):
    answer = {}
    for key, value in pairs:
        need(key not in answer, 'duplicate_json_key')
        answer[key] = value
    return answer


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite_json')))


def wire(value):
    if type(value) is F:
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, (list, tuple)):
        return [wire(x) for x in value]
    if isinstance(value, dict):
        return {k: wire(x) for k, x in value.items()}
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
    result = F(int(value[0]), int(value[1]))
    need(wire(result) == value, 'canonical_fraction')
    need(max(abs(result.numerator).bit_length(), result.denominator.bit_length()) <= 8192,
         'fraction_bit_cap')
    return result


def vector(value):
    need(type(value) is list and len(value) == N, 'vector_length')
    return tuple(rat(x) for x in value)


def intervals(value):
    need(type(value) is list and len(value) == N, 'interval_count')
    rows = []
    for pair in value:
        need(type(pair) is list and len(pair) == 2, 'interval_pair')
        lo, hi = map(rat, pair)
        need(lo <= hi, 'interval_order')
        rows.append((lo, hi))
    return tuple(rows)


def norm(interval_rows):
    return max(abs(x) for pair in interval_rows for x in pair)


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def grid(value):
    return abs(value) <= RHO and (value * (1 << BITS)).denominator == 1


def stat(values):
    return {'count': len(values), 'sum': sum(values), 'minimum': min(values),
            'median': statistics.median(values), 'maximum': max(values)}


class Audit:
    def __init__(self, raw):
        self.raw = raw
        self.checks, self.metrics, self.provider = [], {}, {}
        self.max_bits = 0

    def check(self, label, condition):
        self.checks.append({'check': label, 'passed': bool(condition)})

    def group(self, label, function):
        start, cpu = time.perf_counter(), time.process_time()
        try:
            function()
        except BaseException as error:
            # Public output contains no raw paths, requests, or provider error strings.
            self.checks.append({'check': label + '.completed', 'passed': False,
                                'error_type': type(error).__name__})
        else:
            self.checks.append({'check': label + '.completed', 'passed': True})
        self.metrics.setdefault('audit_group_costs', {})[label] = {
            'wall_seconds': time.perf_counter() - start, 'cpu_seconds': time.process_time() - cpu}

    def data(self, name):
        return parse(self.raw[name])

    def track(self, value):
        self.max_bits = max(self.max_bits, abs(value.numerator).bit_length(), value.denominator.bit_length())
        return value

    def residual(self, row, target, observations):
        # Direct Minkowski interval sum, including all seven nonzero coefficients.
        lower, upper = F(0), F(0)
        for a, y, (lo, hi) in zip(row, target, observations):
            left, right = self.track(y - hi), self.track(y - lo)
            products = self.track(a * left), self.track(a * right)
            lower = self.track(lower + min(products))
            upper = self.track(upper + max(products))
        return lower, upper

    def sources(self):
        freeze = self.data('SOURCE_FREEZE_V1.json')
        self.check('source.root_freeze_identity', identity(self.raw['SOURCE_FREEZE_V1.json'])['sha256'] == FREEZE_SHA)
        pins = freeze['files']
        self.check('source.frozen_roster_33', len(pins) == 33)
        for name, pin in pins.items():
            self.check('source.byte_identity.' + name, identity(self.raw[name]) == pin)
        auth = self.data('prepared_actual_v1/ACTUAL_AUTHORIZATION_V1.json')
        self.check('source.authorization', auth['request_id'] == REQUEST and auth['source_freeze_sha256'] == FREEZE_SHA
                   and auth['actual_runs_authorized'] == 1 and auth['method'] == 'root-reviewed-single-dispatch')
        bound = pins | auth['qualification'] | auth['root_review'] | {
            'SOURCE_FREEZE_V1.json': identity(self.raw['SOURCE_FREEZE_V1.json']),
            'admission/ACTUAL_AUTHORIZATION_V1.json': identity(self.raw['prepared_actual_v1/ACTUAL_AUTHORIZATION_V1.json'])}
        archive_raw = self.raw['prepared_actual_v1/HCSN_FROZEN_SOURCE.zip']
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
            self.check('source.archive_exact_roster', len(z.infolist()) == len(bound) == 38 and set(z.namelist()) == set(bound))
            members = {name: z.read(name) for name in z.namelist()}
        for name, pin in bound.items():
            self.check('source.archive_member.' + name, identity(members[name]) == pin)
        self.check('source.archive_local_frozen_match', all(members[n] == self.raw[n] for n in pins))
        self.check('source.admission_local_bytes',
                   members['admission/STUB_CONTROLS.json'] == self.raw['qualification_v1/STUB_CONTROLS.json'] and
                   members['admission/STUB_OPERATOR_RECEIPT.json'] == self.raw['qualification_v1/STUB_OPERATOR_RECEIPT.json'] and
                   members['admission/ROOT_ACTUAL_REVIEW.md'] == self.raw['ROOT_ACTUAL_REVIEW_V1.md'])
        source = self.raw['bounded_hcsn_bundle.py.in'].decode()
        replacements = {'__ARCHIVE_B64__': base64.b64encode(archive_raw).decode(),
            '__ARCHIVE_SHA256__': identity(archive_raw)['sha256'], '__FREEZE_SHA256__': FREEZE_SHA,
            '__AUTHORIZATION_SHA256__': identity(members['admission/ACTUAL_AUTHORIZATION_V1.json'])['sha256'],
            '__REQUEST_ID__': REQUEST}
        for old, new in replacements.items():
            need(source.count(old) == 1, 'unique_template_marker')
            source = source.replace(old, new)
        runtime_raw = self.raw['prepared_actual_v1/hcsn_colab_once.py']
        self.check('source.actual_entry_exact_template_expansion', source.encode() == runtime_raw)
        self.check('source.executable_size_cap', len(runtime_raw) <= 262144)
        public = self.data(ART + 'result/HCSN_PUBLIC_RESULTS.json')
        bundle = self.data(ART + 'result/BUNDLE_EXECUTION.json')
        self.check('source.child_before_33_after_38', public['source_before'] == pins and public['source_after'] == bound)
        self.check('source.outer_before_after_38', bundle['source_before'] == bundle['source_after'] == bound)
        self.check('source.no_reported_changes', all(x['source_unchanged'] and not x['source_before_errors'] and
                   not x['source_after_errors'] and not x['errors'] for x in [public, bundle]))
        self.check('source.outer_archive', bundle['archive'] == identity(archive_raw) and
                   bundle['archive_members'] == 38 and bundle['archive_unpacked_bytes'] == sum(map(len, members.values())))
        prep = self.data('prepared_actual_v1/BUNDLE_PREPARATION.json')
        self.check('source.builder_bindings', prep['archive_members'] == bound and prep['archive'] == identity(archive_raw)
                   and prep['runtime_source'] == identity(runtime_raw) and prep['source_unchanged'] and not prep['errors'])
        controls, receipt = (self.data('qualification_v1/' + n) for n in ['STUB_CONTROLS.json', 'STUB_OPERATOR_RECEIPT.json'])
        self.check('qualification.one_dispatch_passed_eight_groups', controls['attempted'] == controls['passed'] == 8 and
                   [x['name'] for x in controls['cases']] == SOURCE_CASES and
                   all(x['passed'] and x['completed'] for x in controls['cases']) and
                   receipt['qualification_dispatches_attempted'] == 1 and receipt['status'] == 'passed' and
                   receipt['process']['known_successful_exit'] and not receipt['errors'])
        self.check('qualification.same_source_and_no_real_graph', controls['source_freeze_sha256'] == FREEZE_SHA and
                   receipt['source_freeze_sha256'] == FREEZE_SHA and not controls['real_numeric_library_imported'] and
                   controls['real_graph_imports'] == controls['real_graph_calls'] == controls['actual_runs'] == controls['cloud_runs'] == 0)
        self.metrics['source'] = {'frozen_files': len(pins), 'archive_members': len(bound),
            'archive': identity(archive_raw), 'runtime_source': identity(runtime_raw),
            'archive_unpacked_bytes': sum(map(len, members.values())), 'source_changes_observed': 0 if public['source_unchanged'] and bundle['source_unchanged'] else None}

    def transport(self):
        local = self.data('actual_colab_v1/LOCAL_MATERIALIZATION_V1.json')
        remote = self.data('actual_colab_v1/REMOTE_RECEIPTS.private.json')
        transfer = self.data('actual_colab_v1/TRANSFER.private.json')
        plan = remote['hcsn_baseline_colab_plan_body_v1']['result']
        executed = remote['hcsn_baseline_colab_execution_body_v1']['result']
        collected = transfer['collect']['result']
        self.check('transport.provider_identity_chain', all(x['request_id'] == REQUEST and x['provider'] == 'colab'
                   and x['digest'] == plan['digest'] for x in [plan, executed, collected]))
        self.check('transport.provider_terminal_released', plan['state'] == 'PLANNED' and
                   executed['state'] == 'REMOTE_TERMINAL' and collected['state'] == 'COLLECTED' and
                   collected['outcome']['compute_succeeded'] and collected['outcome']['provider_terminal_state'] == 'succeeded' and
                   collected['receipts']['release']['phase'] == 'released')
        source_id = identity(self.raw['prepared_actual_v1/hcsn_colab_once.py'])
        self.check('transport.provider_exact_source', all(x['intent']['source_sha256'] == source_id['sha256']
                   for x in [plan, executed, collected]) and collected['receipts']['run']['code_sha256'] == source_id['sha256'])
        receipts = collected['receipts']
        self.check('transport.one_scientific_submit', receipts['run']['submit_attempts'] == 1 and
                   receipts['observation']['submit_attempts'] == 1 and receipts['submit_local']['submit_attempts'] == 0 and
                   receipts['run']['job_id'] == receipts['observation']['job_id'] == receipts['submit_local']['job_id'] and
                   receipts['run']['payload_sha256'] == receipts['observation']['payload_sha256'] == receipts['submit_local']['payload_sha256'])
        self.check('transport.one_runtime_kernel_release', receipts['allocate']['runtime_submit_attempts'] == 1 and
                   receipts['bind']['kernel_submit_attempts'] == 1 and receipts['release']['release_submit_attempts'] == 1)
        self.check('transport.execution_stopped', receipts['run']['cloud_execution_stopped'] and
                   receipts['observation']['cloud_execution_stopped'] and not receipts['run']['local_only_cancel'] and
                   receipts['run']['error_code'] is None)
        for role in ['execute', 'collect']:
            status = remote['hcsn_baseline_colab_' + role + '_body_0_v1']
            self.check('transport.controller_terminal.' + role, status['exit_code'] == 0 and not status['timed_out'] and
                       not status['cancelled'] and not status['automatic_retry'] and status['terminal_publication_confirmed'] and
                       status['output_complete'] and status['output_durable'])
        local_pins = {x['path']: {k: x[k] for k in ['bytes', 'sha256']} for x in local['files']}
        local_versions = {x['path']: x['remote_version'] for x in local['files']}
        self.check('transport.ten_artifacts_total', len(local_pins) == len(transfer['rows']) == 10 and
                   local['total_bytes'] == sum(x['bytes'] for x in local_pins.values()) == 579302)
        chunks_total = 0
        for row in transfer['rows']:
            meta, chunks = row['file'], row['chunks']
            name = meta['name']
            leaf = name.removeprefix('pft971240_hcsn_async_cells_v1/')
            path = 'artifacts/' + leaf
            pin = {k: meta[k] for k in ['bytes', 'sha256']}
            self.check('transport.file.' + leaf, pin == local_pins[path] == identity(self.raw['actual_colab_v1/' + path]))
            offset, pieces, versions = 0, [], set()
            for i, chunk in enumerate(chunks):
                body = base64.b64decode(chunk['data_base64'], validate=True)
                self.check('transport.chunk.' + leaf + '.' + str(i), chunk['offset'] == offset and
                           chunk['next_offset'] == offset + len(body) and chunk['size'] == meta['bytes'] and
                           chunk['path'] == meta['path'] and identity(body)['sha256'] == chunk['chunk_sha256'] and
                           chunk['eof'] == (i == len(chunks) - 1))
                offset += len(body); pieces.append(body); versions.add(chunk['version']); chunks_total += 1
            self.check('transport.full_chunk_concat.' + leaf, offset == meta['bytes'] and len(versions) == 1 and
                       versions == {local_versions[path]} and b''.join(pieces) == self.raw['actual_colab_v1/' + path])
            provider_name = {'provider_stdout.log': 'stdout', 'provider_stderr.log': 'stderr'}.get(name, name)
            provider_pin = collected['artifact_manifest'][provider_name]
            self.check('transport.provider_manifest.' + leaf, provider_pin['size'] == pin['bytes'] and provider_pin['sha256'] == pin['sha256'])
        self.check('transport.no_missing_expected_artifacts', collected['outputs']['missing_expected_artifacts'] == [] and
                   executed['artifact_manifest'] == collected['artifact_manifest'])
        events = collected['events']
        self.check('transport.unique_run_effect', sum(x['event'] == 'effect_intent_persisted' and x.get('stage') == 'run' for x in events) == 1)
        durations = {}
        for stage in ['allocate', 'bind', 'submit_local', 'run', 'release']:
            starts = [x['at'] for x in events if x['event'] == 'effect_intent_persisted' and x.get('stage') == stage]
            ends = [x['at'] for x in events if x['event'] == 'effect_response_received' and x.get('stage') == stage]
            self.check('transport.effect_pair.' + stage, len(starts) == len(ends) == 1)
            if len(starts) == len(ends) == 1:
                durations[stage] = (datetime.fromisoformat(ends[0]) - datetime.fromisoformat(starts[0])).total_seconds()
        self.provider = {'schema': 'pft.hcsn.baseline.provider-public-projection.v1',
            'original_receipt_identities': {n: identity(self.raw['actual_colab_v1/' + n]) for n in ['REMOTE_RECEIPTS.private.json', 'TRANSFER.private.json']},
            'request_id': REQUEST, 'provider': 'colab', 'request_digest': plan['digest'],
            'source': source_id, 'state': collected['state'], 'outcome': collected['outcome'],
            'release_phase': receipts['release']['phase'], 'scientific_submit_attempts': receipts['run']['submit_attempts'],
            'runtime_submit_attempts': receipts['allocate']['runtime_submit_attempts'],
            'kernel_submit_attempts': receipts['bind']['kernel_submit_attempts'],
            'release_submit_attempts': receipts['release']['release_submit_attempts'],
            'cloud_execution_stopped': receipts['run']['cloud_execution_stopped'],
            'resource_contract': collected['intent']['colab_resource_contract'],
            'controller_effect_elapsed_seconds_not_compute_or_billing': durations,
            'events': [{k: x[k] for k in ['at', 'event', 'stage'] if k in x} for x in events],
            'provider_billing_cost': None, 'provider_total_cpu_seconds': None,
            'ancillary_staging_failure_recorded': remote['hcsn_baseline_source_stage_v1'].get('isError') is True,
            'ancillary_unknown_processes_not_closed_by_this_audit': True}
        self.metrics['transport'] = {'artifact_files': 10, 'chunks_verified': chunks_total,
            'artifact_bytes': 579302, 'scientific_submissions_in_bound_receipts': 1,
            'release_confirmed': receipts['release']['phase'] == 'released'}

    def geometry(self):
        design_name = 'fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json'
        prior_name = 'fixture_root/tools/hcsn/feature_centered_inverse_20261230_r2/RESULTS.json'
        design, prior = self.data(design_name), self.data(prior_name)
        selected = [x for x in self.data('TARGETS_ORIGINAL.json')['targets'] if x['name'] == 'clean_d2']
        need(len(selected) == 1, 'unique_clean_d2')
        self.matrix = tuple(tuple(F(x) for x in row) for row in design['preconditioner'])
        self.target = tuple(F(x) for x in selected[0]['target'])
        for value in [x for row in self.matrix for x in row] + list(self.target): self.track(value)
        trajectory = self.data(ART + 'result/CORE_TRAJECTORY.json')
        profile, protocol = trajectory['profile'], self.data('PROTOCOL_V1.json')
        self.check('geometry.full_exact_49_matrix', len(self.matrix) == 7 and all(len(row) == 7 for row in self.matrix)
                   and all(x != 0 for row in self.matrix for x in row) and profile['matrix'] == wire(self.matrix))
        self.check('geometry.exact_original_target', profile['target'] == wire(self.target) and
                   profile['sources']['target_exact_decimals'] == selected[0]['target'] and
                   profile['sources']['target_name'] == protocol['target'] == 'clean_d2')
        self.check('geometry.chart_and_outputs', profile['sources']['center'] == design['center'] and
                   profile['sources']['coordinate_scales'] == design['coordinate_scales'] and
                   profile['sources']['observation_order'] == [[x['asset'], x['channel']] for x in design['observations']] and
                   design['fixed_maturity'] == profile['sources']['fixed_maturity'] == '1' and
                   design['fixed_coupon'] == profile['sources']['fixed_coupon'] == '6.39')
        expected = {'B': 7, 'tau': 6, 'grid_bits': 48, 'rho': wire(RHO), 'q': wire(Q), 'epsilon': wire(EPS),
            'root_tolerance': wire(TOL), 'initial_envelope': wire(E0), 'initial_state': wire([F(0)] * 7),
            'internal_wall_seconds': 180, 'max_events': 130, 'max_observations': 141,
            'ownership': list(range(7)), 'schedule': 'owner=k%7; stamps[j]=max(0,k-((k+j)%7))'}
        self.check('geometry.fixed_profile_constants', all(profile[k] == v for k, v in expected.items()))
        self.check('geometry.protocol_fixed_budget', protocol['epoch_events'] == 13 and protocol['max_events'] == 130 and
                   protocol['max_graph_observations'] == 141 and protocol['automatic_retries'] == 0 and
                   protocol['whole_point_cache'] is False and protocol['mpmath_version'] == '1.3.0' and
                   protocol['interval_decimal_precision'] == 80 and protocol['mode'] == 'one_serial_process_seven_logical_owners')
        chosen = [x for x in prior['radius_attempts'] if x['radius_z'] == '1e-5']
        guard = self.data('proof_snapshots/RAW_Q_AUDIT_V1.json')
        source_pins = self.data('SOURCE_FREEZE_V1.json')['files']
        pin_names = ['TARGETS_ORIGINAL.json', prior_name, design_name,
            'fixture_root/tools/hcsn/feature_centered_inverse_20261230_r2/centered.py',
            'fixture_root/tools/hcsn/feature_identifiability_20261230_r2/model.py',
            'fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/interval_ad.py',
            'proof_snapshots/RAW_Q_AUDIT_V1.json', 'proof_snapshots/BRIDGE_THEORY_V1_ZH.md',
            'proof_snapshots/FORMATTER_STATIC_SOURCE_EXCERPTS_V1.json',
            'proof_snapshots/NEXT_EXPERIMENT_PROTOCOL_DRAFT_V1_ZH.md']
        auth = self.data('prepared_actual_v1/ACTUAL_AUTHORIZATION_V1.json')
        sources = {'fixed_repository_ref': '020b83f3208b06d1413e1da5642c6003ea6dd35f',
            'fixed_files': {k: source_pins[k] for k in pin_names},
            'center': design['center'], 'coordinate_scales': design['coordinate_scales'],
            'fixed_maturity': '1', 'fixed_coupon': '6.39',
            'observation_order': [[x['asset'], x['channel']] for x in design['observations']],
            'target_name': 'clean_d2', 'target_exact_decimals': selected[0]['target'],
            'A_exact_decimals': design['preconditioner'], 'mpmath_required': '1.3.0', 'iv_dps': 80,
            'endpoint_codec': 'exact _mpi_ binary tuples',
            'input_codec': 'exact finite decimal of the dyadic grid point',
            'q_inference_assumption': guard['guard_assumption'],
            'source_freeze': identity(self.raw['SOURCE_FREEZE_V1.json']),
            'protocol': identity(self.raw['PROTOCOL_V1.json']), 'request_id': REQUEST,
            'authorization': identity(self.raw['prepared_actual_v1/ACTUAL_AUTHORIZATION_V1.json']),
            'qualification': auth['qualification'], 'root_review': auth['root_review']}
        self.check('geometry.complete_source_context_and_profile', profile == expected | {
            'schema': 'hepta.hcsn.async.context.v1', 'sources': sources,
            'matrix': wire(self.matrix), 'target': wire(self.target)})
        need(len(chosen) == 1, 'unique_prior_radius')
        displayed = chosen[0]['q_upper']
        endpoints = [F(x.strip()) for x in displayed.strip('[]').split(',')]
        guarded = endpoints[1] + F(1, 10**70)
        self.check('geometry.guard_q_exact', displayed == guard['raw_q_display'] and endpoints[0] == endpoints[1] and
                   guarded == rat(guard['guarded_q_upper']) < Q and Q - guarded == rat(guard['strict_slack_to_new_q']))
        self.check('geometry.prior_source_chain', prior['accepted'] and chosen[0]['accepted'] and
                   all(prior['checks'].values()) and all(chosen[0]['checks'].values()) and
                   prior['fixed_design_sha256'] == identity(self.raw[design_name])['sha256'] and
                   all(identity(self.raw['fixture_root/' + n])['sha256'] == sha for n, sha in prior['source_sha256'].items()
                       if 'fixture_root/' + n in self.raw))
        self.check('geometry.context_digest', digest(profile) == trajectory['context'])
        packet = canonical({'context': trajectory['context'], 'profile': profile})
        self.check('geometry.initial_distribution', trajectory['initial_distribution'] == {
            'per_recipient_bytes': len(packet), 'recipients': 7, 'total_bytes': 7 * len(packet), 'sha256': identity(packet)['sha256']})
        public = self.data(ART + 'result/HCSN_PUBLIC_RESULTS.json')
        self.check('geometry.numeric_library_contract', public['binding']['numeric_library'] == {
            'backend': 'python', 'formal_library_verification': False, 'iv_dps': 80, 'iv_prec': 269, 'version': '1.3.0'} and
            public['binding']['import_counts'] == {'centered_module_attempted': 1, 'centered_module_completed': 1,
            'numeric_library_attempted': 1, 'numeric_library_completed': 1})
        self.metrics['geometry'] = {'guarded_q_upper': wire(guarded), 'q_used': wire(Q),
            'smallest_nonzero_absolute_A': wire(min(abs(x) for row in self.matrix for x in row)),
            'scope': 'fixed original 7D chart; original whole-box and mpmath display-guard assumptions retained'}

    def trajectory(self):
        t = self.data(ART + 'result/CORE_TRAJECTORY.json')
        observed = self.data(ART + 'result/OBSERVER_TRACE.json')
        public = self.data(ART + 'result/HCSN_PUBLIC_RESULTS.json')
        history = [vector(x) for x in t['history']]
        self.check('trajectory.shape', len(history) == 27 and len(t['events']) == 26 and
                   len(t['observations']) == len(observed['points']) == 29 and len(t['diagnostics']) == 2)
        self.check('trajectory.initial_zero_and_all_history_in_grid_box', history[0] == (F(0),) * 7 and all(grid(x) for h in history for x in h))
        expected_purposes = ['center_admission']
        for k in range(26):
            expected_purposes.append('coordinate_' + str(k))
            if (k + 1) % 13 == 0: expected_purposes.append('epoch_diagnostic_' + str((k + 1) // 13))
        reply_bytes, all_intervals = 0, []
        for i, (rec, point) in enumerate(zip(t['observations'], observed['points'])):
            x, vals = vector(rec['input']), intervals(rec['intervals'])
            for a, b in vals: self.track(a); self.track(b)
            all_intervals.append(vals)
            self.check('observation.identity.' + str(i), rec['index'] == point['index'] == i and
                       rec['purpose'] == point['purpose'] == expected_purposes[i] and
                       rec['input_digest'] == point['input_digest'] == digest(x))
            self.check('observation.completed_exact_point.' + str(i), rec['status'] == point['status'] == 'completed' and
                       point['point_attempted'] and point['point_returned'] and point['class_restored'] and
                       all(grid(v) for v in x) and tuple(F(s) for s in point['exact_decimal_input']) == x)
            self.check('observation.dyadic_endpoints.' + str(i), all(v.denominator & (v.denominator - 1) == 0 for pair in vals for v in pair))
            packet = canonical({'schema': 'hepta.hcsn.async.reply.v1', 'context': t['context'],
                'input_digest': digest(x), 'observation_index': i,
                'intervals': [{'observation': j, 'bounds': pair} for j, pair in enumerate(vals)]})
            self.check('observation.complete_reply.' + str(i), packet == rec['reply_utf8'].encode() and len(packet) == rec['reply_bytes'] <= 262144)
            reply_bytes += len(packet)
        center = [self.residual(row, self.target, all_intervals[0]) for row in self.matrix]
        self.check('trajectory.center_admission', t['center_admission'] == wire({'transformed_intervals': center, 'upper': norm(center)}) and norm(center) <= F(5, 10**6))
        self.check('trajectory.root_initial_and_box_margin', E0 >= max(norm(center), EPS)/(1-Q) and norm(center) + Q*RHO + EPS <= RHO)
        errors, widths, quantization, ages, changes = [], [], [], [], 0
        query_bytes = commit_bytes = 0
        for k, event in enumerate(t['events']):
            owner = k % 7
            stamps = [max(0, k - ((k + j) % 7)) for j in range(7)]
            x = tuple(history[s][j] for j, s in enumerate(stamps))
            oi = 1 + k + k//13
            self.check('event.schedule_and_complete_old_point.' + str(k), event['event'] == k and event['owner'] == owner and
                       event['stamps'] == stamps and vector(event['input']) == x and event['observation_index'] == oi and
                       vector(t['observations'][oi]['input']) == x and all(0 <= k-s <= 6 for s in stamps))
            ages.extend(k-s for s in stamps)
            query = canonical({'schema': 'hepta.hcsn.async.query.v1', 'context': t['context'], 'event': k, 'owner': owner,
                'reads': [{'coordinate': j, 'state_index': stamps[j], 'value': x[j]} for j in range(7)]})
            self.check('event.query_bytes.' + str(k), query == event['query_utf8'].encode() and len(query) == event['query_bytes'] <= 32768)
            query_bytes += len(query)
            res = self.residual(self.matrix[owner], self.target, all_intervals[oi])
            bounds = tuple(self.track(x[owner] + z) for z in res)
            midpoint = self.track(self.track(bounds[0] + bounds[1]) / 2)
            stored = F(round(midpoint * (1 << BITS)), 1 << BITS)
            self.track(stored)
            error = max(abs(self.track(stored-bounds[0])), abs(self.track(stored-bounds[1])))
            self.check('event.independent_interval_quantization_gate.' + str(k), wire(bounds) == event['T_interval'] and
                       wire(midpoint) == event['midpoint'] and wire(stored) == event['stored'] and
                       wire(error) == event['total_error_upper'] and error <= EPS and grid(stored))
            want = tuple(stored if j == owner else history[k][j] for j in range(7))
            self.check('event.only_owner_commit.' + str(k), event['status'] == 'committed' and history[k+1] == want and
                       event['before_digest'] == digest(history[k]) and event['after_digest'] == digest(want))
            commit = canonical({'schema': 'hepta.hcsn.async.commit.v1', 'context': t['context'], 'event': k,
                'owner': owner, 'before_digest': digest(history[k]), 'after_digest': digest(want), 'stored': stored})
            self.check('event.commit_bytes.' + str(k), commit == event['commit_utf8'].encode() and len(commit) == event['commit_bytes'])
            commit_bytes += len(commit)
            errors.append(error); widths.append(bounds[1]-bounds[0]); quantization.append(abs(stored-midpoint))
            changes += history[k+1] != history[k]
        self.check('trajectory.every_seven_commits_cover_all_owners', all(
            {x['owner'] for x in t['events'][i:i+7]} == set(range(7)) for i in range(20)))
        envelope, diagnostics = E0, []
        for m, item in enumerate(t['diagnostics'], 1):
            k, oi = 13*m, 14*m
            vals = all_intervals[oi]
            transformed = [self.residual(row, self.target, vals) for row in self.matrix]
            upper = norm(transformed)
            posterior = self.track(upper / self.track(1-Q))
            envelope = self.track(self.track(Q*envelope) + EPS)
            raw = [(self.track(lo-y), self.track(hi-y)) for y, (lo, hi) in zip(self.target, vals)]
            want = {'epoch': m, 'committed': k, 'state': history[k], 'observation_index': oi,
                'raw_observation_residuals': raw, 'transformed_intervals': transformed,
                'transformed_residual_upper': upper, 'posterior_root_distance_upper': posterior,
                'apriori_root_distance_upper': envelope, 'root_tolerance_met': posterior <= TOL}
            self.check('diagnostic.exact_recalculation.' + str(m), wire(want) == item and
                       vector(t['observations'][oi]['input']) == history[k])
            diagnostics.append({'epoch': m, 'committed': k, 'posterior_root_distance_upper': wire(posterior),
                'posterior_decimal_approximation': float(posterior), 'transformed_residual_upper': wire(upper),
                'apriori_root_distance_upper': wire(envelope), 'raw_residual_intervals': wire(raw),
                'raw_residual_approximations': [[float(a), float(b)] for a, b in raw],
                'root_tolerance_met': posterior <= TOL})
        self.check('trajectory.stopped_at_first_checked_success', not diagnostics[0]['root_tolerance_met'] and
                   diagnostics[1]['root_tolerance_met'] and t['status'] == 'target_reached' and t['root_tolerance_met'] and
                   vector(t['final_state']) == history[-1])
        counts = {'commit_bytes': commit_bytes, 'query_bytes': query_bytes, 'reply_bytes': reply_bytes,
            'events_attempted': 26, 'events_committed': 26, 'observation_attempts': 29,
            'observations_completed': 29, 'oracle_attempted': 29, 'oracle_returned': 29}
        self.check('trajectory.all_core_counts', t['counts'] == public['core_counts'] == counts)
        logical = 7*t['initial_distribution']['per_recipient_bytes'] + query_bytes + reply_bytes + commit_bytes
        self.check('trajectory.logical_bytes', logical == t['logical_encoded_bytes'] == public['logical_encoded_bytes'])
        arithmetic = {'attempted': 7*7*6 + 26*(7*6+6) + 2*(7*7*6+18),
            'rounds': 26, 'number_checks': 3*2166 + 56 + 29*28 + 26*7 + 26*2, 'max_bits': self.max_bits}
        arithmetic['completed'] = arithmetic['executed'] = arithmetic['attempted']
        self.check('trajectory.explicit_arithmetic_ledger', arithmetic == t['arithmetic'] and arithmetic['attempted'] <= 500000 and self.max_bits <= 8192)
        last = t['diagnostics'][-1]
        self.check('trajectory.public_final_bounds', public['final_bounds'] == {k: v for k, v in last.items() if k not in ['state', 'observation_index']})
        posterior = rat(last['posterior_root_distance_upper'])
        scales = tuple(F(x) for x in t['profile']['sources']['coordinate_scales'])
        self.check('trajectory.physical_coordinate_error_scaling', public['physical_parameter_distance_upper_by_coordinate'] == wire([abs(s)*posterior for s in scales]))
        expected_journal = [{'kind': 'actual_start', 'request_id': REQUEST, 'source_freeze_sha256': FREEZE_SHA}]
        for i, purpose in enumerate(expected_purposes):
            expected_journal.extend([{'kind': 'observation_started', 'index': i, 'purpose': purpose},
                                     {'kind': 'observation_finished', 'index': i, 'status': 'completed'}])
            if purpose.startswith('coordinate_'):
                k = int(purpose.split('_')[1]); expected_journal.append({'kind': 'event_finished', 'event': k, 'status': 'committed', 'committed': k+1})
        journal = b''.join(canonical(x)+b'\n' for x in expected_journal)
        self.check('trajectory.complete_ordered_journal', self.raw[ART + 'result/HCSN_JOURNAL.jsonl'] == journal and
                   public['journal'] == {'entries_attempted': len(expected_journal), 'entries_completed': len(expected_journal), 'bytes_written': len(journal)})
        self.metrics['trajectory'] = {'commits': 26, 'actual_state_changes': changes, 'history_states': len(history),
            'owner_counts': dict(Counter(x['owner'] for x in t['events'])), 'read_age_counts': dict(Counter(ages)),
            'maximum_read_age': max(ages), 'diagnostics': diagnostics,
            'maximum_total_coordinate_error': wire(max(errors)), 'maximum_coordinate_interval_width': wire(max(widths)),
            'maximum_quantization_error': wire(max(quantization)), 'center_transformed_residual_upper': wire(norm(center)),
            'final_state_exact': wire(history[-1]), 'final_state_decimal_approximations': list(map(float, history[-1])),
            'physical_parameter_distance_upper_by_coordinate': public['physical_parameter_distance_upper_by_coordinate'],
            'arithmetic': arithmetic, 'journal_entries': len(expected_journal),
            'logical_bytes': {'initial_seven_copies': 7*t['initial_distribution']['per_recipient_bytes'],
                              'queries': query_bytes, 'replies': reply_bytes, 'commits': commit_bytes, 'total': logical}}

    def observations_and_costs(self):
        t = self.data(ART + 'result/CORE_TRAJECTORY.json')
        obs = self.data(ART + 'result/OBSERVER_TRACE.json')
        public = self.data(ART + 'result/HCSN_PUBLIC_RESULTS.json')
        cost = self.data(ART + 'result/HCSN_COST.json')
        bundle = self.data(ART + 'result/BUNDLE_EXECUTION.json')
        wanted = {k: 29 for k in ['constructors_attempted', 'constructors_completed', 'entries', 'observer_returned', 'point_attempted', 'point_returned']}
        wanted.update({k: 116 for k in ['equity_attempted', 'equity_completed', 'first_hit_attempted', 'first_hit_completed']})
        wanted['selected_intervals_decoded'] = 203
        self.check('observer.all_aggregate_counts', obs['counts'] == public['observed_counts'] == wanted and obs['whole_point_cache_hits'] == public['whole_point_cache_hits'] == 0)
        for i, p in enumerate(obs['points']):
            self.check('observer.method_ledger.' + str(i), p['constructor']['attempted'] == p['constructor']['completed'] == 1 and
                       p['asset_cache_blocks_completed'] == 4 and p['selected_values_returned'] == p['selected_intervals_decoded'] == 7 and
                       [a['asset'] for a in p['assets']] == ['80', '90', '100', '150'] and
                       all(a[k] is True for a in p['assets'] for k in ['equity_attempted', 'equity_completed', 'first_hit_attempted', 'first_hit_completed']))
            self.check('observer.codec_ledger.' + str(i), all(p['codec'][k] == v for k, v in {
                'binary_endpoint_attempted': 14, 'binary_endpoint_completed': 14, 'decimal_encode_attempted': 7,
                'decimal_encode_completed': 7, 'graph_input_encode_attempted': 1, 'graph_input_encode_completed': 1,
                'interval_decode_attempted': 7, 'interval_decode_completed': 7}.items()) and
                p['codec']['maximum_fraction_bits_observed'] <= 8192)
            self.check('observer.CDF_counts.' + str(i), p['CDF_requests_observed'] == 120 and p['CDF_cache_entries_observed'] == 30)
            numbers = [p['wall_seconds'], p['cpu_seconds'], p['constructor']['wall_seconds'], p['constructor']['cpu_seconds']]
            numbers += [a[k] for a in p['assets'] for k in ['equity_wall_seconds', 'equity_cpu_seconds', 'first_hit_wall_seconds', 'first_hit_cpu_seconds']]
            self.check('observer.finite_nonnegative_costs.' + str(i), all(finite_nonnegative(x) for x in numbers))
        proc = bundle['process']
        profile = self.data('PROTOCOL_V1.json')['actual_profile']
        self.check('cost.profile_and_enforced_limits', proc['profile'] == profile and public['environment']['address_space'] == [536870912]*2 and
                   public['environment']['cpu_seconds'] == [210, 211] and public['environment']['file_bytes'] == [8388608]*2 and
                   len(public['environment']['affinity']) == 1)
        self.check('cost.normal_owned_terminal', proc['process_start_attempted'] == proc['process_started'] == 1 and
                   proc['child_exit_code'] == 0 and proc['child_terminal_received'] and proc['known_successful_exit'] and
                   proc['complete_child_cost_available'] and proc['terminal_observed_stage'] == 'normal_wait' and
                   not proc['terminal_unknown'] and not proc['wall_budget_exhausted'] and not proc['scientific_retry_performed'] and
                   not proc['errors'] and not proc['cleanup_errors'] and proc['cleanup_kill_attempted'] == proc['cleanup_kill_sent'] == 0)
        self.check('cost.exact_wait4_cpu_sum', proc['whole_child_tree_cpu_seconds'] ==
                   proc['observed_wait4_usage']['cpu_user_seconds'] + proc['observed_wait4_usage']['cpu_system_seconds'])
        self.check('cost.prefix_and_complete_scopes', cost['core_body'] == t['body_cost'] and cost['numeric_import'] == public['binding']['import_cost'] and
                   cost['self_cpu_seconds_before_final_artifacts'] <= proc['whole_child_tree_cpu_seconds'] and
                   cost['wall_seconds_before_final_artifacts'] <= proc['whole_child_tree_wall_seconds'] <= bundle['operator_cost_before_receipt_write']['wall_seconds'] and
                   t['body_cost']['wall_seconds'] < 180 and proc['whole_child_tree_wall_seconds'] < 240)
        io_rows = public['file_io']['file_events']
        self.check('cost.child_instrumented_read_ledger', len(io_rows) == public['file_io']['file_reads_attempted'] == public['file_io']['file_reads_completed'] == 76 and
                   all(x['attempted'] and x['completed'] for x in io_rows) and sum(x['bytes_returned'] for x in io_rows) ==
                   public['file_io']['instrumented_read_bytes'] == cost['instrumented_file_read_bytes'] == 1807542)
        outer_io = bundle['file_io']
        self.check('cost.outer_instrumented_read_ledger', outer_io == {
            'source_before': {'attempted': 38, 'completed': 38, 'bytes_read': 903771},
            'source_after': {'attempted': 38, 'completed': 38, 'bytes_read': 903771},
            'artifacts': {'attempted': 7, 'completed': 7, 'bytes_read': 529616}})
        for name, pin in bundle['artifacts'].items():
            self.check('cost.outer_artifact_binding.' + name, identity(self.raw[ART + name]) == pin)
        for name, pin in public['artifacts'].items():
            self.check('cost.child_artifact_binding.' + name, identity(self.raw[ART + 'result/' + name]) == pin)
        self.check('cost.stdout_matches_written_objects', parse(self.raw[ART + 'CHILD_STDOUT.txt']) == public and
                   parse(self.raw[ART + 'provider_stdout.log']) == bundle and
                   self.raw[ART + 'CHILD_STDERR.txt'] == self.raw[ART + 'provider_stderr.log'] == b'')
        self.check('cost.outer_claim_matches_child', bundle['child_claim'] == {k: public[k] for k in bundle['child_claim']})
        self.check('scope.one_actual_no_scientific_retry', public['core_attempted'] == public['core_returned'] == 1 and
                   public['real_graph_point_calls_attempted'] == public['real_graph_point_calls_returned'] == 29 and
                   public['automatic_retries'] == bundle['automatic_retries'] == 0 and
                   all(public[k] == 0 for k in ['Hessian_calls', 'TRUTHS_files_read', 'new_LLM_weights', 'old_target_solver_calls']))
        self.check('scope.fixed_goal_and_worker_count', public['goal_success'] and bundle['goal_success'] and
                   public['status'] == 'target_reached' and bundle['status'] == 'passed' and
                   public['physical_workers'] == bundle['physical_workers'] == 1 and
                   public['logical_owners'] == bundle['logical_owners'] == 7 and not public['physical_network_measured'])
        points = obs['points']
        asset_rows = [a for p in points for a in p['assets']]
        costs = {'point_wall': stat([p['wall_seconds'] for p in points]), 'point_cpu': stat([p['cpu_seconds'] for p in points]),
            'constructor_wall': stat([p['constructor']['wall_seconds'] for p in points]),
            'constructor_cpu': stat([p['constructor']['cpu_seconds'] for p in points])}
        for method in ['equity', 'first_hit']:
            for clock in ['wall', 'cpu']:
                costs[method + '_' + clock] = stat([a[method + '_' + clock + '_seconds'] for a in asset_rows])
        self.metrics['observations'] = {'aggregate_counts': wanted, 'asset_blocks': 116,
            'selected_values': 203, 'binary_endpoints_decoded': 406,
            'CDF_requests': sum(p['CDF_requests_observed'] for p in points),
            'CDF_cache_entries_created': sum(p['CDF_cache_entries_observed'] for p in points),
            'intra_point_CDF_hits_derived_from_source': sum(p['CDF_requests_observed']-p['CDF_cache_entries_observed'] for p in points),
            'unique_exact_point_inputs': len({p['input_digest'] for p in points}),
            'repeated_input_groups': [ids for ids in [[p['index'] for p in points if p['input_digest'] == d]
                for d in dict.fromkeys(p['input_digest'] for p in points)] if len(ids) > 1],
            'whole_point_cache_hits': 0, 'nested_costs_not_additive_to_core_or_child': costs}
        self.metrics['costs'] = {'core_body': t['body_cost'], 'child_prefix': cost,
            'complete_owned_child_wall_seconds': proc['whole_child_tree_wall_seconds'],
            'complete_owned_child_cpu_seconds': proc['whole_child_tree_cpu_seconds'],
            'owned_child_peak_rss_kib': proc['waited_process_peak_rss_kib'],
            'outer_parent_prefix': bundle['operator_cost_before_receipt_write'],
            'disjoint_parent_prefix_plus_child_cpu_seconds': bundle['operator_cost_before_receipt_write']['self_cpu_seconds'] + proc['whole_child_tree_cpu_seconds'],
            'instrumented_child_read_bytes': 1807542, 'instrumented_outer_read_bytes': 2337158,
            'instrumented_both_process_read_bytes': 4144700, 'full_physical_io_bytes': None,
            'provider_total_cpu_seconds': None, 'provider_bill': None,
            'qualification_cost_separate': self.data('qualification_v1/STUB_OPERATOR_RECEIPT.json')['process']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    args.out.mkdir(parents=False, exist_ok=False)
    raw_manifest = args.manifest.read_bytes()
    result = {'schema': 'pft.hcsn.baseline.readonly-independent-audit.v1', 'status': 'started',
        'source': identity(Path(__file__).read_bytes()), 'input_manifest': identity(raw_manifest),
        'graph_imports': 0, 'graph_calls': 0, 'numeric_library_imports': 0, 'old_tests_or_solvers': 0,
        'cloud_calls': 0, 'scientific_reruns': 0, 'checks': [], 'metrics': {}, 'errors': [],
        'scope': 'exact replay of stored rational evidence; no graph re-evaluation or library formal verification'}
    def save(name, value):
        body = json.dumps(wire(value), sort_keys=True, indent=2, allow_nan=False).encode() + b'\n'
        with (args.out / name).open('xb') as stream:
            stream.write(body); stream.flush(); os.fsync(stream.fileno())
    save('AUDIT_STARTED_V1.json', result)
    manifest, raw, audit = None, {}, None
    try:
        need(identity(raw_manifest)['sha256'] == args.manifest_sha256, 'manifest_identity')
        manifest = parse(raw_manifest)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
        resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
        result['audit_resource_limits'] = {'affinity': sorted(os.sched_getaffinity(0)),
            'address_space': list(resource.getrlimit(resource.RLIMIT_AS)),
            'cpu_seconds': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'file_bytes': list(resource.getrlimit(resource.RLIMIT_FSIZE))}
        for name, pin in manifest['files'].items():
            path = args.source_root / name
            need(not path.is_symlink() and path.is_file(), 'regular_frozen_input')
            data = path.read_bytes()
            need(identity(data) == pin, 'input_identity:' + name)
            raw[name] = data
        result['input_identities_verified_before'] = len(raw)
        audit = Audit(raw)
        result['checks'], result['metrics'] = audit.checks, audit.metrics
        for label, function in [('source', audit.sources), ('transport', audit.transport),
                ('geometry', audit.geometry), ('trajectory', audit.trajectory), ('costs', audit.observations_and_costs)]:
            audit.group(label, function)
        save('PROVIDER_RECEIPTS_PUBLIC_PROJECTION_V1.json', audit.provider)
    except BaseException as error:
        result['errors'].append({'stage': 'audit', 'error_type': type(error).__name__})
    finally:
        if manifest is not None:
            verified = 0
            for name, pin in manifest['files'].items():
                try:
                    passed = identity((args.source_root / name).read_bytes()) == pin
                    result['checks'].append({'check': 'input_unchanged_after.' + name, 'passed': passed})
                    verified += passed
                except BaseException as error:
                    result['checks'].append({'check': 'input_unchanged_after.' + name, 'passed': False,
                                             'error_type': type(error).__name__})
            result['input_identities_verified_after'] = verified
        result['loaded_forbidden_numeric_modules'] = sorted(k for k in sys.modules if k == 'mpmath' or k.startswith('mpmath.') or k == 'numpy' or k.startswith('numpy.'))
        result['checks'].append({'check': 'audit.no_numeric_library_loaded', 'passed': not result['loaded_forbidden_numeric_modules']})
        result['checks'].append({'check': 'audit.source_unchanged', 'passed': identity(Path(__file__).read_bytes()) == result['source']})
        result['checks'].append({'check': 'audit.input_manifest_unchanged', 'passed': identity(args.manifest.read_bytes()) == result['input_manifest']})
        result['checks_attempted'] = len(result['checks'])
        result['checks_passed'] = sum(x['passed'] for x in result['checks'])
        result['status'] = 'passed' if result['checks'] and not result['errors'] and result['checks_passed'] == result['checks_attempted'] else 'failed'
        result['audit_cost_before_final_result_write'] = {'wall_seconds': time.perf_counter()-start,
            'self_cpu_seconds': time.process_time()-cpu, 'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'scope': 'this independent stdlib readonly audit only; excluded from original experiment costs'}
        save('PEER_AUDIT_RESULTS_V1.json', result)
    print(json.dumps({'status': result['status'], 'checks_attempted': result['checks_attempted'],
                      'checks_passed': result['checks_passed'], 'errors': result['errors'],
                      'failed_checks': [x['check'] for x in result['checks'] if not x['passed']],
                      'audit_cost': result['audit_cost_before_final_result_write']}, sort_keys=True))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
