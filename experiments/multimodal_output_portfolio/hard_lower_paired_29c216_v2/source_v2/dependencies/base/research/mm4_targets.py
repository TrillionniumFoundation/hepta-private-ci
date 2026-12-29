"""One scientific source read of2 descriptors+8 payloads after baseline seal.

The descriptors themselves can contain text supervision. Their raw return is
retained BEFORE parsing/validation. Operator staging IO is an independent,
already disclosed ledger; this does not claim project-wide zero prior reads.
"""
import json
from pathlib import Path
import neural_media_codecs as codec
from actor72_io import relative
import modal_finite_table as table
from modal_recording import cost
from mm4_inputs import file_read
from mm4_contract import ORDINALS, EPISODES, GROUPS, SELECTED_SHA
from mm4_target_cache import check_payload_receipt


def _descriptor(value, expected, ordinal, episode, group):
    if type(value) is not dict or set(value) != {'row', 'source', 'targets', 'trace', 'partial_source'}:
        raise ValueError('Original Range target-return ABI')
    row, source, metadata = value['row'], value['source'], expected['metadata']
    if (row.get('id') != episode or row.get('candidate_index') != ordinal
            or row.get('participant_id') != metadata['participant_id'] or row.get('source_group') != group
            or row.get('experimental_split') != 'prospective'
            or row.get('annotation_source_split') != metadata['public_split']
            or row.get('source_url') != metadata['source_url']
            or row.get('target_or_annotation_visible_to_generator') is not False
            or source.get('episode_id') != episode or source.get('url') != metadata['source_url']
            or source.get('selection_sha256') != SELECTED_SHA
            or value['targets'] != expected['targets'] or len(value['targets']) != 4):
        raise ValueError('Exact old provenance, newly used only as development training')
    for item in value['targets']:
        if (type(item) is not dict or set(item) != {'name', 'bytes', 'sha256'}
                or type(item['bytes']) is not int or not 0 <= item['bytes'] <= 32768):
            raise ValueError('Original bounded target descriptor')
        relative(item['name'])
    return {'ordinal': ordinal, 'episode_id': episode, 'source': source, 'targets': value['targets'],
            'original_prospective_label_is_provenance_not_this_run_holdout': True,
            'descriptor_text_supervision_and_trace_exposure_disclosed': True}


class TargetIO:
    def __init__(self, admitted, public, recorder, target_binding, *, operator_release):
        required = {'operator_ledger', 'stage_A_job_id', 'independent_readback_admission',
            'source_descriptor_full_returns', 'source_target_full_returns',
            'installer_local_validation_reads', 'new_private_body_reads_by_this_admission',
            'scientific_target_release_has_not_occurred_in_this_recovery',
            'prior_failed_B_target_source_record', 'prior_failed_B_job_id'}
        if (type(operator_release) is not dict or set(operator_release) != required
                or operator_release['source_descriptor_full_returns'] != 2
                or operator_release['source_target_full_returns'] != 8
                or operator_release['installer_local_validation_reads'] != 10
                or operator_release['new_private_body_reads_by_this_admission'] != 0
                or operator_release['scientific_target_release_has_not_occurred_in_this_recovery'] is not True
                or operator_release['prior_failed_B_job_id'] != '1a2b70297f3-d253-3ccb1'
                or operator_release['prior_failed_B_target_source_record']['descriptor_reads'] != 2
                or operator_release['prior_failed_B_target_source_record']['payload_reads'] != 0
                or operator_release['prior_failed_B_target_source_record']['decodes'] != 0
                or operator_release['independent_readback_admission']['passed'] is not True):
            raise ValueError('Actual already-admitted A/R/operator release return required')
        self.admitted = admitted; self.public = public; self.recorder = recorder
        self.operator_release = dict(operator_release)
        self.binding = target_binding; self.attempted = False; self.failed = False
        self.descriptor_reads = 0; self.payload_reads = 0; self.decodes = 0
        self.events = []; self.descriptors = []; self.values = {}

    def __call__(self, request):
        if self.attempted or self.failed:
            raise ValueError('One target release; no automatic source retry')
        if (type(request) is not dict or any(request[k] != v for k, v in self.binding.items())
                or request.get('stage') != 'training'):
            raise ValueError('The fixed existing development cohort target binding')
        check_payload_receipt(request['generation_receipt'], phase_id='baseline_generation', kind='full')
        if request['generation_seal'] != self.operator_release['independent_readback_admission']['generation_identity']:
            raise ValueError('Same independently read-back192 closure as the operator release')
        self.attempted = True; r = self.recorder
        try:
            r.snapshot('mm4.target.first_source_attempt', {'request': request,
                'operator_release_admission': self.operator_release,
                'baseline192_before_first_scientific_target_source_read': True,
                'subsequent_training_and_comparison_are_post_supervision_development': True})
            for i, ordinal in enumerate(ORDINALS):
                pin = self.admitted['binding']['target_rows'][i]['descriptor']
                self.events.append({'kind': 'descriptor_attempt', 'ordinal': ordinal, 'pin': pin})
                raw = r.call('mm4.target.descriptor_source_read', cost(), file_read, pin, 65536)
                self.descriptor_reads += 1
                value = r.call('mm4.target.descriptor_parse', cost(), json.loads, raw)
                checked = r.call('mm4.target.descriptor_admission', cost(), _descriptor, value,
                    self.admitted['selected'][i]['target_metadata'], ordinal, EPISODES[i], GROUPS[i])
                self.descriptors.append(checked)
                self.events.append({'kind': 'descriptor_complete', 'ordinal': ordinal, 'pin': pin})
            for i, ordinal in enumerate(ORDINALS):
                for m in range(4):
                    item = self.descriptors[i]['targets'][m]
                    staged = self.admitted['binding']['target_rows'][i]
                    # Source member name and transported destination are distinct.
                    if item['name'] != 'private/targets/' + str(m) + '.raw':
                        raise ValueError('Exact original descriptor member per modality')
                    pin = staged['payloads'][m]
                    if (set(pin) != {'path', 'bytes', 'sha256'}
                            or pin['path'] != str(Path(staged['files_root'])/'targets'/(str(m)+'.raw'))
                            or {k: pin[k] for k in ('bytes', 'sha256')}
                                != {k: item[k] for k in ('bytes', 'sha256')}):
                        raise ValueError('Verified destination and original payload identity')
                    self.events.append({'kind': 'payload_attempt', 'ordinal': ordinal, 'mode': m, 'pin': pin})
                    raw = r.call('mm4.target.payload_source_read', cost(), file_read, pin, 32768)
                    self.payload_reads += 1
                    value = r.call('mm4.target.original_decode', cost(decode=1), codec.decode, m, raw)
                    self.decodes += 1
                    if type(value) is not tuple or len(value) != 3 or value[0] is not True:
                        raise ValueError('Complete original target decoder return')
                    self.values[i, m] = value
                    self.events.append({'kind': 'payload_complete', 'ordinal': ordinal, 'mode': m, 'pin': pin})
            targets = tuple(tuple(self.values[i, m] for m in range(4)) for i in range(2))
            law = table._digest({'schema': 'ndu.modal4.actual-target-law.v1',
                'cohort_identity': self.public['cohort_identity'],
                'original_descriptor_pins': tuple(self.admitted['binding']['target_rows'][i]['descriptor'] for i in range(2)),
                'all_four_payload_pins': tuple(d['targets'] for d in self.descriptors),
                'target_manifest_sha256': self.binding['target_manifest_sha256'],
                'quality_implementation': 'pinned original natural400_media.exact_reward'})
            returned = {'targets': targets, 'observation_identities': self.binding['observation_identities'],
                'target_manifest_sha256': self.binding['target_manifest_sha256'], 'target_law_identity': law,
                'scientific_source_reads': {'descriptors': 2, 'payloads': 8, 'decodes': 8},
                'stage': 'previously_exposed_development_training', 'operator_IO_is_separate': True}
            r.snapshot('mm4.target.complete_source_return_before_counts', returned)
            if (self.descriptor_reads, self.payload_reads, self.decodes) != (2, 8, 8):
                raise ValueError('Fixed one-time complete target IO matrix')
            return returned
        except BaseException as error:
            self.failed = True
            r.snapshot('mm4.target.source_failed_prefix', {'record': self.record(),
                'partial_decoded_returns': self.values, 'error': (type(error).__name__, str(error))})
            raise

    def record(self):
        return {'attempted': self.attempted, 'failed': self.failed,
            'descriptor_reads': self.descriptor_reads, 'payload_reads': self.payload_reads,
            'decodes': self.decodes, 'events': tuple(self.events), 'source_retries': 0,
            'source_target_postcheck_rereads': 0,
            'initial_scientific_target_gate_does_not_erase_operator_or_historical_exposure': True,
            'source_retries_scope': 'this_once_only_recovery_attempt',
            'prior_failed_B_job_id': self.operator_release['prior_failed_B_job_id'],
            'prior_failed_B_target_source_record': self.operator_release['prior_failed_B_target_source_record']}
