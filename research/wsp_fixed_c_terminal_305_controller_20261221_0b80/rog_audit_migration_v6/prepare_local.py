"""Opaque one-time staging. No target import, graph decode, process or provider."""
import importlib.util
import os
from pathlib import Path
import platform
import resource
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import migration_common as m


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    start, cpu = time.monotonic(), time.process_time()
    os.umask(0o077)
    m.need(m.ROOT == m.EXPECTED_ROOT, 'fixed local migration directory')
    control = m.ROOT / 'control'
    m.mkdir(control)
    m.create(control / 'PREPARE_START.json', m.jb(dict(event=m.EVENT, pid=os.getpid(),
             Actor=0, DP=0, LP=0, provider_calls=0, input_copy_only=True)))
    plan_raw = m.read(m.ROOT / 'PREPARE_PLAN.json', 1 << 20)
    plan = m.unique(plan_raw)
    m.need(plan['event'] == m.EVENT and plan['old_root'] == str(m.OLD_ROOT), 'same opaque source root')
    for name, expected in plan['source_files'].items():
        m.read(m.ROOT / name, 1 << 20, expected)
    source = m.ROOT / 'original_source'
    m.mkdir(source)
    manifest_raw = m.read(m.OLD_ROOT / 'source' / 'SOURCE_MANIFEST_FROZEN.json', 1 << 20, m.OLD_SOURCE_SHA)
    manifest = m.unique(manifest_raw)
    m.create(source / 'SOURCE_MANIFEST_FROZEN.json', manifest_raw)
    for row in manifest['files']:
        destination = source / row['name']
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        m.create(destination, m.read(m.OLD_ROOT / 'source' / row['name'], 1 << 20, row))
    metadata = m.ROOT / 'metadata'
    m.mkdir(metadata)
    for row in plan['metadata_files']:
        m.create(metadata / row['name'], m.read(row['path'], row['cap'], row))
    prepared_raw = m.read(metadata / 'ORIGINAL_AUDIT_PREPARED.json', 1 << 20, m.PREPARED_SHA)
    prepared = m.unique(prepared_raw)
    seal_raw = m.read(metadata / 'GLOBAL_SEAL.json', 4 << 20, m.SEAL_SHA)
    seal = m.unique(seal_raw)
    m.need(seal['all_305_cases_sealed'] is True and seal['unknown_jobs'] == [] and
           [x['index'] for x in seal['cases']] == list(range(305)), 'all candidates fixed before evaluation')
    m.verify_retirement(m.read(metadata / 'A01_FINAL_ROUTER_RECORD.json', 65536))
    m.need(prepared['phase'] == 'audit' and prepared['exact_case_count'] == 305 and
           prepared['global_seal'] == m.pin(seal_raw), 'same post-seal audit inputs')
    helper_path = source / 'colab_private_protocol.py'
    m.read(helper_path, 65536, m.OFFICIAL_SHA)
    spec = importlib.util.spec_from_file_location('profile_format_only', helper_path)
    helper = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(helper)
    # No prepare_remote, stage_before_child, contract, allocation or auth call.
    owner = dict(host='rog', uid=os.geteuid(), resource_kind='local-supervised-process', event=m.EVENT)
    owner_sha = m.pin(m.jb(owner))['sha256']
    jobs = m.ROOT / 'jobs'
    m.mkdir(jobs)
    batches = []
    for index in range(1, 20):
        m.need(time.monotonic()-start <= 90 and time.process_time()-cpu <= 45, 'opaque staging budget')
        batch = prepared['batches'][index]
        expected = plan['batches'][index-1]
        m.need(batch['batch_index'] == index and batch['request_id'] == expected['scientific_batch_id'] and
               m.pin(m.jb(batch)) == expected['original_prepared_row'], 'explicit unmodified batch mapping')
        declaration_raw = m.read(batch['declaration_path'], 128 << 10, batch['declaration'])
        declaration = m.unique(declaration_raw)
        m.need([{k: row[k] for k in ('name', 'bytes', 'sha256')} for row in declaration['files']] ==
               batch['private_inventory'], 'original exact private inventory')
        job = jobs / ('audit_%02d' % index)
        m.mkdir(job)
        inputs, work = job / 'inputs', job / 'work'
        m.mkdir(inputs)
        m.mkdir(work)
        for row in declaration['files']:
            m.create(inputs / row['name'], m.read(row['path'], 4 << 20, row))
        entry = m.read(m.OLD_ROOT / 'audit' / 'stage_entry.py', 1 << 20, m.ENTRY_SHA)
        m.create(job / 'code.py', entry)
        local_id = expected['local_execution_id']
        input_manifest = dict(schema='hepta-local-fixedc-input-source-map-v1',
            local_execution_id=local_id, scientific_batch_id=batch['request_id'],
            files=[dict(row, path=str(inputs / row['name'])) for row in batch['private_inventory']],
            original_declaration=m.pin(declaration_raw), input_root=str(inputs), owner=owner)
        input_manifest_pin = m.create(job / 'LOCAL_INPUT_MANIFEST.json', m.jb(input_manifest))
        specification = dict(schema='hepta-local-fixedc-execution-spec-v1', event=m.EVENT,
            local_execution_id=local_id, scientific_batch_id=batch['request_id'],
            original_prepared_row=m.pin(m.jb(batch)), global_seal=m.pin(seal_raw),
            input_manifest=input_manifest_pin, source=m.pin(entry), profile=helper.PROCESS_PROFILE,
            execution_origin='ROG local subprocess; not a Colab/router/adapter execution', owner=owner)
        spec_pin = m.create(job / 'LOCAL_EXECUTION_SPEC.json', m.jb(specification))
        payload = dict(schema='hepta-local-fixedc-format-compatible-payload-v1',
            job_id=local_id, payload_sha256=spec_pin['sha256'],
            endpoint='local-process://rog/' + local_id,
            kernel_id='not-applicable/local-process', session_id=local_id + '/single-process-session',
            code_sha256=m.ENTRY_SHA,
            private_inputs=dict(process_profile=helper.PROCESS_PROFILE.copy(),
                manifest_sha256=input_manifest_pin['sha256'], files=batch['private_inventory'],
                total_bytes=sum(x['bytes'] for x in batch['private_inventory']),
                router_binding=dict(task_id=batch['request_id'], intent_sha256=spec_pin['sha256'],
                                    account_identity_sha256=owner_sha)),
            compatibility_names_do_not_claim_colab_authentication=True,
            legacy_task_field_is_scientific_batch_label_only=True)
        payload_pin = m.create(job / 'LOCAL_PAYLOAD.json', m.jb(payload))
        before = helper.attestation(payload, inputs, after=False)
        before_pin = m.create(work / helper.ATTESTATION, helper.canonical(before))
        bootstrap = helper.child_bootstrap(payload, work, inputs).encode()
        boot_pin = m.create(job / 'bootstrap.py', bootstrap)
        batches.append(dict(batch_index=index, cases=batch['cases'],
            scientific_batch_id=batch['request_id'], local_execution_id=local_id, directory=str(job),
            input_manifest=input_manifest_pin, execution_spec=spec_pin, payload=payload_pin,
            before_attestation=before_pin, bootstrap=boot_pin, code=m.pin(entry),
            files=batch['private_inventory'], original_prepared_row=m.pin(m.jb(batch))))
    profile = dict(python=sys.version, executable=sys.executable, platform=platform.platform(),
        uid=os.geteuid(), affinity_available=sorted(os.sched_getaffinity(0)), parent_nice=os.nice(0),
        numeric_operations_performed=False, helper_import_was_pure_format_generation=True)
    ready = dict(schema='fixed-c-local-audit-prepared-v6', event=m.EVENT,
        plan=m.pin(plan_raw), original_source_manifest=m.pin(manifest_raw),
        global_seal=m.pin(seal_raw), original_prepared=m.pin(prepared_raw),
        batches=batches, case_count=sum(len(b['cases']) for b in batches),
        scientific_execution_started=False, provider_calls=0, Actor=0, DP=0, LP=0,
        raw_evaluation_graphs_decoded=0, source_profile=profile,
        prepare_CPU_before_write=time.process_time()-cpu, prepare_wall_before_write=time.monotonic()-start)
    ready_pin = m.create(m.ROOT / 'PREPARED_LOCAL.json', m.jb(ready))
    m.create(control / 'PREPARE_END.json', m.jb(dict(complete=True, prepared=ready_pin,
             science_started=False, unchanged_scientific_bytes=True)))
    print(m.jb(dict(prepared=ready_pin, batches=19, cases=289, scientific_execution_started=False)).decode(), end='')


if __name__ == '__main__':
    main()
