"""One target load, then immutable DEVELOPMENT training-target reuse.

Only the baseline192 payloads precede the first target release. Shared192 and
Direct128 are post-supervision outputs, not blind evaluation. Their new seals
ensure fresh complete generation, not absence of training exposure.
"""
import modal_finite_table as table


def check_payload_receipt(receipt, *, phase_id, kind):
    expected = (48, 192) if kind == 'full' else (32, 128)
    proof = receipt.get('payload_readback') if type(receipt) is dict else None
    if (type(proof) is not dict or receipt.get('durable') is not True
            or proof.get('schema') != 'ndu.modal4.payload-readback.v1'
            or proof.get('phase_id') != phase_id or proof.get('kind') != kind
            or (proof.get('bundles'), proof.get('payloads')) != expected
            or proof.get('verified') is not True):
        raise ValueError('Actual complete typed/payload readback before source access or cache reuse')
    ref = proof.get('record')
    if (type(ref) is not dict or set(ref) != {'name', 'bytes', 'sha256'}
            or type(ref['bytes']) is not int or ref['bytes'] <= 0
            or type(ref['name']) is not str or type(ref['sha256']) is not str
            or len(ref['sha256']) != 64):
        raise ValueError('Pinned actual payload readback report')
    return proof


def _immutable_targets(value):
    targets = value.get('targets') if type(value) is dict else None
    if type(targets) is not tuple or len(targets) != 2:
        raise TypeError('Two original target rows')
    for row in targets:
        if type(row) is not tuple or len(row) != 4:
            raise TypeError('Four ordered target decodes')
        for m, decoded in enumerate(row):
            if (type(decoded) is not tuple or len(decoded) != 3 or decoded[0] is not True
                    or type(decoded[1]) is not tuple or type(decoded[2]) is not str
                    or any(type(x) is not int for x in decoded[1])):
                raise TypeError('Immutable actual integer decoder returns')
            n = len(decoded[1])
            if (m == 0 and n > 63) or (m and n != (0, 3072, 16000, 12288)[m]):
                raise ValueError('Bounded complete target extent')
    return targets


class ReleasedTargets:
    def __init__(self, binding, admitted_reader):
        if type(binding) is not dict or binding.get('stage') != 'training' or not callable(admitted_reader):
            raise ValueError('Only the fixed previously exposed training cohort')
        self.binding = dict(binding); self.binding_identity = table._digest(binding)
        self._reader = admitted_reader; self.initial_attempted = False
        self.initial_return = None; self._committed = None; self._target_digest = None
        self._attempted_reuse = []; self._returned_reuse = []; self.target_law_identity = None

    def _check_full_request(self, request, phase_id):
        if (type(request) is not dict or set(request) != set(self.binding) | {'generation_seal', 'generation_receipt'}
                or any(request[k] != v for k, v in self.binding.items())
                or table._digest(self.binding) != self.binding_identity):
            raise ValueError('The exact fixed cohort/source/reader binding is required')
        check_payload_receipt(request['generation_receipt'], phase_id=phase_id, kind='full')

    def initial(self, request):
        if self.initial_attempted or self._committed is not None:
            raise ValueError('One source release, no retry after any outcome')
        self._check_full_request(request, 'baseline_generation'); self.initial_attempted = True
        value = self._reader(request)
        # The outer Recorder.call must retain the original return BEFORE the
        # commit routine inspects it. IO/codec inner returns have their own log.
        self.initial_return = value
        return value

    def commit_baseline(self, baseline):
        if not self.initial_attempted or self._committed is not None:
            raise ValueError('Commit once, only after the complete actual baseline returned')
        table.verify_closed(baseline['rows'], baseline['generation_close'])
        release = baseline['release']
        if (release['returned'] is not self.initial_return
                or release['binding_identity'] != self.binding_identity
                or release['generation_identity'] != baseline['generation_close']['identity']
                or release['target_return_receipt'].get('durable') is not True
                or release['stage'] != 'training'):
            raise ValueError('Actual retained baseline release, not reconstructed target values')
        _immutable_targets(self.initial_return)
        if (self.initial_return['observation_identities'] != self.binding['observation_identities']
                or self.initial_return['target_manifest_sha256'] != self.binding['target_manifest_sha256']):
            raise ValueError('Exact source target law')
        self.target_law_identity = self.initial_return['target_law_identity']
        self._target_digest = table._digest(self.initial_return)
        self._committed = {'generation_identity': release['generation_identity'],
            'actual_return_receipt': release['target_return_receipt'],
            'target_digest': self._target_digest, 'target_law_identity': self.target_law_identity}
        return dict(self._committed)

    def _reuse(self, phase_id, generation_identity, receipt, kind):
        if (self._committed is None or phase_id in self._attempted_reuse
                or phase_id not in ('shared', 'direct')
                or table._digest(self.initial_return) != self._target_digest):
            raise ValueError('One immutable cache reuse per fixed completed candidate')
        check_payload_receipt(receipt, phase_id=phase_id, kind=kind)
        if type(generation_identity) is not str or len(generation_identity) != 64:
            raise ValueError('Actual candidate closure identity')
        self._attempted_reuse.append(phase_id); _immutable_targets(self.initial_return)
        self._returned_reuse.append({'phase_id': phase_id, 'generation_identity': generation_identity,
                                     'generation_receipt': receipt, 'target_digest': self._target_digest})
        return self.initial_return

    def reuse_full(self, request):
        self._check_full_request(request, 'shared')
        return self._reuse('shared', request['generation_seal'], request['generation_receipt'], 'full')

    def reuse(self, request):
        expected = {'cohort_identity', 'observation_identities', 'generation_identity', 'generation_receipt',
                    'source_manifest_sha256', 'kind', 'binding_identity'}
        if (type(request) is not dict or set(request) != expected or request['kind'] != 'direct'
                or request['binding_identity'] != self.binding_identity
                or any(request[k] != self.binding[k] for k in
                       ('cohort_identity', 'observation_identities', 'source_manifest_sha256'))):
            raise ValueError('Exact independently trained Direct cache request')
        return self._reuse('direct', request['generation_identity'], request['generation_receipt'], 'direct')

    def record(self):
        return {'binding_identity': self.binding_identity, 'initial_attempted': self.initial_attempted,
            'baseline_committed': self._committed, 'attempted_reuse': tuple(self._attempted_reuse),
            'returned_reuse': tuple(self._returned_reuse), 'target_files_loaded_new_by_cache': 0,
            'source_loads': int(self.initial_attempted), 'immutable_original_target_return': True,
            'only_baseline_192_precede_first_target_release': True,
            'shared_192_and_direct_128_are_post_supervision_development': True,
            'one_development_training_law_not_unseen': True, 'automatic_retry': False}
