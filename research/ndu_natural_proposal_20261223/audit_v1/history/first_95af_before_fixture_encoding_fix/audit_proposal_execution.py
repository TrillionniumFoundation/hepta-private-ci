"""New complete execution report and bounded original namespace accounting."""
import re

from audit_bundle import digest, need
from audit_proposal_admission import loss_admission
from audit_proposal_bindings import CONTRACT_SHA, PROFILE
from audit_proposal_identity import verify_identity
from audit_proposal_numeric import finite_time, same

PARTITIONS = dict(actual=43036480, checkpoints=16542940, joint_gradients=6617176,
    head_gradients=2236928, moments=4473856, sites=65536, sources=1048576,
    metadata=4194304, finalization=3145728)
FINAL = {'identity_checks.json', 'failure_partial_tree.json', 'input_accesses.json',
         'verification.json', 'ARTIFACT_MANIFEST.json'}
STAGES = ('initial', 'supervised_08', 'supervised_32', 'joint_01', 'joint_02')


def resources(value, entry_sha):
    keys = {'profile', 'contract_sha256', 'actual_rlimits', 'affinity', 'nice',
        'cgroup_enforced', 'aggregate_memory_or_CPU_quota_claimed', 'source_sha256',
        'observed_free_storage_bytes', 'storage_reservation_claimed', 'native_identity',
        'before_input_attestation_verified', 'after_input_attestation_check_pending'}
    need(type(value) is dict and set(value) == keys, 'Complete process-resource observation schema')
    fixed = dict(profile=PROFILE, contract_sha256=CONTRACT_SHA, source_sha256=entry_sha,
        cgroup_enforced=False, aggregate_memory_or_CPU_quota_claimed=False,
        storage_reservation_claimed=False, before_input_attestation_verified=True,
        after_input_attestation_check_pending=True)
    for key, wanted in fixed.items():
        same(value[key], wanted, 'Unchanged private600 profile and scope')
    maxima = dict(CPU=[550, 560], AS=[17179869184]*2, FSIZE=[4194304]*2, NOFILE=[64]*2, CORE=[0, 0])
    need(type(value['actual_rlimits']) is dict and set(value['actual_rlimits']) == set(maxima),
         'All five original resource-limit pairs')
    for name, caps in maxima.items():
        pair = value['actual_rlimits'][name]
        need(type(pair) is list and len(pair) == 2
             and all(type(v) is int and 0 <= v <= cap for v, cap in zip(pair, caps)),
             'Each actual rlimit is within the fixed native profile')
    need(type(value['affinity']) is list and len(value['affinity']) == 1
         and type(value['affinity'][0]) is int and value['affinity'][0] >= 0
         and type(value['nice']) is int and value['nice'] >= 15
         and type(value['observed_free_storage_bytes']) is int
         and value['observed_free_storage_bytes'] >= 1073741824,
         'Recorded single-affinity/nice/free-storage admission')
    identity = value['native_identity']
    need(type(identity) is dict and set(identity) == {'job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id'}
         and all(type(v) is str and 0 < len(v) <= 4096 for v in identity.values())
         and digest(identity['payload_sha256']), 'Bounded native identity; outer proof remains separate')


def partition(name):
    if name in FINAL:
        return 'finalization'
    if name.startswith('evidence/source/'):
        return 'sources'
    if re.fullmatch(r'objects/[0-3]/[a-f0-9]{64}\.(txt|png|wav|avi)', name):
        return 'actual'
    if any(name.startswith('actual/'+stage+'/') for stage in STAGES):
        tail = name.rsplit('/', 1)[-1]
        need(tail in {'interval_input.json', 'interval.json', 'summary.json'}
             or re.fullmatch(r'tree_0[0-7]\.json', tail), 'Fixed complete actual-batch filename')
        return 'actual'
    if name in {'checkpoints/'+stage+'.f32le' for stage in STAGES}:
        return 'checkpoints'
    if name in {'gradients/joint_01.f32le', 'gradients/joint_02.f32le'}:
        return 'joint_gradients'
    if name in {'gradients/supervised_08.f32le', 'gradients/supervised_32.f32le'}:
        return 'head_gradients'
    if name in {'moments/supervised_%02d_%s.f32le' % (step, kind)
                for step in (8, 32) for kind in ('m', 'v')}:
        return 'moments'
    if name in {'sites/frozen_sites.json', 'sites/labels.json'}:
        return 'sites'
    need(name.endswith('.json'), 'No undeclared binary file can occupy metadata slack')
    return 'metadata'


def capacity(bundle, config, report):
    need(len(bundle.files) <= 4096 and bundle.original_bytes <= 95944704,
         'Actual complete original namespace/raw cap')
    fields = {'completed_file_count', 'completed_file_bytes', 'raw_cap_bytes',
        'zip_header_reserve_bytes', 'private_scientific_outputs', 'transport_profile',
        'original_store_source_unchanged', 'original_scientific_worker_unchanged',
        'full_actual_directory_collection_required_even_on_partial_write'}
    expected = dict(raw_cap_bytes=95944704, zip_header_reserve_bytes=2097152,
        private_scientific_outputs=True, original_store_source_unchanged=True,
        original_scientific_worker_unchanged=False,
        full_actual_directory_collection_required_even_on_partial_write=True)
    if config['mode'] == 'qualify-only':
        fields.add('training_partition_bound_claimed')
        expected.update(transport_profile='private600-proposal-qualification-v1',
                        training_partition_bound_claimed=False)
        totals = None
    else:
        fields |= {'proposal_planned_raw_cap_bytes', 'proposal_partition_caps',
                   'proposal_partition_bytes_before_verification', 'proposal_partition_files_before_verification'}
        sizes, counts = dict.fromkeys(PARTITIONS, 0), dict.fromkeys(PARTITIONS, 0)
        complete_sizes, complete_counts = dict(sizes), dict(counts)
        for name, item in bundle.files.items():
            kind = partition(name)
            complete_sizes[kind] += item['bytes']
            complete_counts[kind] += 1
            if name not in ('verification.json', 'ARTIFACT_MANIFEST.json'):
                sizes[kind] += item['bytes']
                counts[kind] += 1
        need(sum(PARTITIONS.values()) == 81361524 and bundle.original_bytes <= 81361524
             and all(complete_sizes[k] <= cap for k, cap in PARTITIONS.items())
             and complete_counts['sources'] <= 128 and complete_counts['metadata'] <= 256,
             'Every original byte/file fits its predeclared training partition')
        expected.update(transport_profile='private600-proposal-stream-v1',
            proposal_planned_raw_cap_bytes=81361524, proposal_partition_caps=PARTITIONS,
            proposal_partition_bytes_before_verification=sizes,
            proposal_partition_files_before_verification=counts)
        totals = dict(complete_bytes=complete_sizes, complete_files=complete_counts,
                      total_planned_raw_cap=81361524)
    for name, value in expected.items():
        same(report[name], value, 'Actual complete Store capacity record')
    return fields, dict(raw_files=len(bundle.files), raw_bytes=bundle.original_bytes,
                        full_zip_bytes=bundle.before[4], training_partitions=totals)


def verify_execution(bundle, config, report, binding):
    identity = verify_identity(bundle, config, binding)
    resources(report['resources'], binding['entry_sha256'])
    prior = loss_admission(bundle, config, report)
    expected = dict(schema='natural-proposal-private-worker-v1', completed=True,
        foundation_encoder_loaded=False, encoder_forward_calls=0,
        population_improvement_claimed=False, deployment_accepted=False,
        original_scientific_run_function_unchanged=False,
        original_actual_generator_source_unchanged=True,
        scientific_worker='proposal_worker.run', scientific_store_selected_by_mode=True,
        mode=config['mode'], arm='phase_trainable',
        source_manifest_sha256=config['core_manifest_sha256'],
        qualification=config['environment']['qualification'],
        proposal_source_manifest_sha256=config['proposal_source_manifest_sha256'],
        proposal_protocol_sha256=config['proposal_protocol_sha256'],
        numerical_protocol_sha256=config['numerical_protocol_sha256'],
        independent_reader_manifest_sha256=config['independent_reader_manifest_sha256'],
        process_CPU_measurement='RUSAGE_SELF cumulative without subtraction of baseline')
    for name, value in expected.items():
        same(report[name], value, 'Exact complete new execution report field')
    used = set(expected)|{'resources', 'external_loss_admission', 'last_stage',
        'actual_trees', 'actual_batches', 'whole_scientific_seconds', 'process_CPU_seconds', 'RSS_high_water_bytes'}
    for name in ('whole_scientific_seconds', 'process_CPU_seconds'):
        finite_time(report[name])
    need(type(report['RSS_high_water_bytes']) is int and report['RSS_high_water_bytes'] > 0,
         'Recorded positive process RSS high-water measurement')
    expected_stage = ('new-loss-gradient-qualification' if config['mode'] == 'qualify-only' else
                      'actual/supervised_32' if report['actual_batches'] == 3 else 'actual/joint_02')
    same(report['last_stage'], expected_stage, 'Final original scientific stage')
    store_fields, store = capacity(bundle, config, report)
    used |= store_fields
    return dict(**identity, prior_loss_admission=prior, capacity=store,
        report_fields_checked=sorted(used),
        clocks=dict(recorded_whole_scientific_seconds=report['whole_scientific_seconds'],
            recorded_process_CPU_seconds=report['process_CPU_seconds'],
            CPU_scope='RUSAGE_SELF process lifetime; no baseline subtraction',
            wall_scope='ENTRY STARTED before embedded extraction through science/postchecks; excludes final packing',
            recorded_RSS_high_water_bytes=report['RSS_high_water_bytes'],
            independent_kernel_or_timing_replay=False),
        outer_native_after_attestation_and_precollect_gate_required=True)
