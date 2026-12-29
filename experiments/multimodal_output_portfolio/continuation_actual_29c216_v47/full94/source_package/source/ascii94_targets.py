"""New full94 endpoint consumer of the same already exposed exports."""
from pathlib import Path
import json
import direct_target_cache as old
import modal_finite_table as old_table
from mm4_target_cache import _immutable_targets
import supervised_terminal as smooth
import gc_contract as C
import ascii94_contract as R
import gh_io as io

class Targets:
    def __init__(self, paired, public, owner_source, *, source_sha, run_identity, retain):
        self.public, self.retain, self.run_identity = public, retain, run_identity
        self.owner_source, self.source_sha = owner_source, source_sha
        self.exports = io.read_json(Path(paired) / 'metadata/DIRECT_DEPENDENCIES.json', R.META_CAP)
        pins = io.read_json(Path(paired) / 'metadata/JOINT_TARGET_INPUT_PINS.json', R.META_CAP)
        self.target_manifest = old_table._digest(pins)
        self.attempts = []; self.failed = False; self.value = None
        self.value_digest = self.old_cache = self.terminal = self.evidence = None

    def release(self, sealed):
        if self.failed or len(self.attempts) >= 2:
            raise ValueError('Exactly two endpoint releases; no retry')
        i = len(self.attempts); value = sealed['value']; receipt = sealed['receipt']
        expected = R.ENDPOINTS[i]
        if (value['endpoint'] != expected or value['schema'] != 'ndu.text-slot0.full94-payload-map.v1'
                or value['source_manifest_sha256'] != self.source_sha
                or value['run_identity'] != self.run_identity
                or value['cohort_identity'] != self.public['cohort_identity']
                or value['observation_identities'] != tuple(p.identity for p in self.public['packets'])
                or value['bundles'] != 1692 or value['payload_references'] != 6768
                or value['actual_serializer_calls'] != 1746 or value['family_count'] != 18
                or len(value['families']) != 18
                or value['full_typed_readback_passed'] is not True
                or value['old_generation_gate_claimed'] is not False
                or C.value_identity('ascii94.complete-endpoint-generation', value) != sealed['identity']
                or receipt.get('durable') is not True or receipt.get('run_identity') != self.run_identity
                or receipt.get('phase_id') != expected + '_closed'
                or any(x['generation_identity'] == sealed['identity'] for x in self.attempts)):
            raise ValueError('This new normal, endpoint and actual complete full94 seal')
        request = {'endpoint': expected, 'generation_identity': sealed['identity'],
            'generation_receipt': receipt, 'source_manifest_sha256': self.source_sha,
            'original_owner_source_sha256': self.owner_source,
            'target_manifest_sha256': self.target_manifest,
            'cohort_identity': self.public['cohort_identity'],
            'observation_identities': value['observation_identities'], 'returned': False}
        self.attempts.append(request)
        req = C.keep(self.retain, 'ascii94.target_cache.request', dict(request))
        try:
            if self.value is None:
                loaded = old.load_exports(self.exports, self.public, self.owner_source, retain=self.retain)
                cache = loaded['cache']; binding = cache._binding; target = cache._value
                C.keep(self.retain, 'ascii94.old_export_loader.complete_plain_return', {
                    'value': target, 'old_binding': binding, 'evidence': loaded['evidence'],
                    'old_binding_values': loaded['binding_values'],
                    'old_terminal_identity': loaded['expected_terminal_identity'],
                    'old_cache_object_not_serialized_or_invoked': True})
                if (binding['source_manifest_sha256'] != self.owner_source
                        or binding['cohort_identity'] != self.public['cohort_identity']
                        or binding['observation_identities'] != value['observation_identities']
                        or binding['target_manifest_sha256'] != self.target_manifest
                        or binding['stage'] != 'training'):
                    raise ValueError('Same authorized original development target law')
                _immutable_targets(target)
                terminal = smooth.SmoothTerminal(old.TERMINAL_SOURCE,
                    tuple(smooth.TargetBinding(**b) for b in loaded['binding_values']))
                if terminal.identity != loaded['expected_terminal_identity']:
                    raise ValueError('Original fixed supervised surrogate and labels')
                self.value, self.value_digest, self.old_cache = target, old_table._digest(target), cache
                self.terminal, self.evidence = terminal, loaded['evidence']
            if (old_table._digest(self.value) != self.value_digest
                    or any(x['generation_identity'] in self.old_cache._old_seals for x in self.attempts)):
                raise ValueError('No historical generation seal or changed immutable target')
            _immutable_targets(self.value)
            returned = {'endpoint': expected, 'generation_identity': sealed['identity'],
                'request_receipt': req, 'value': self.value, 'value_digest': self.value_digest,
                'source_manifest_sha256': self.source_sha, 'target_manifest_sha256': self.target_manifest,
                'original_export_evidence': self.evidence, 'full_export_body_reads_so_far': 3,
                'new_private_target_source_reads': 0, 'new_target_decodes': 0,
                'old_holdout_or_blindness_claim': False,
                'old_exposed_development_targets_only': True}
            ack = C.keep(self.retain, 'ascii94.target_cache.return', returned)
            request['returned'] = True
            return dict(returned, receipt=ack)
        except BaseException as exc:
            self.failed = True
            C.failure(self.retain, 'ascii94.target_cache.failed_prefix', exc, {'attempts': tuple(self.attempts)})
            raise

    def record(self):
        return {'attempts': tuple(dict(x) for x in self.attempts), 'failed': self.failed,
            'returns': sum(x['returned'] for x in self.attempts),
            'full_export_body_reads': 0 if self.value is None else 3,
            'new_private_target_source_reads': 0, 'previous_exposure_not_erased': True,
            'value_digest': self.value_digest, 'target_manifest_sha256': self.target_manifest}
