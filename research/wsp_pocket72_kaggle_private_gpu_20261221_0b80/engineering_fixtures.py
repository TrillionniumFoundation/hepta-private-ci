"""Synthetic receipt bytes only. None are observations of a real GPU/provider job."""
import copy
import io
import json
import stat
import zipfile


def jb(v): return (json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def fixture(c, profile):
    protocol = {'private_files': {'toy_%d.bin' % i: c.pin(bytes([i])) for i in range(6)}}
    protocol_pin = c.pin(jb(protocol)); inventory = c.complete_inventory(protocol, protocol_pin)
    files = [{'name': n, **p} for n, p in sorted(inventory.items())]
    native = dict(schema='hepta-input-attestation-v1', request_id=c.EVENT, intent_sha256='1'*64,
        manifest_sha256='2'*64, dataset_ref='toyowner/hepta-input-'+'a'*24, files=files,
        all_file_bytes_verified=True, before_task_execution=True)
    binding = c.native_binding(native, protocol, protocol_pin)
    instance = dict(kind='read_only_ancestor_cgroup_memory_max',
        memory=dict(MemTotal=32<<30, MemAvailable=12<<30, SwapTotal=0),
        finite_ancestor_memory_max=32<<30, finite_ancestor_headroom_bytes=12<<30,
        vendor='toy', product='toy', cgroup_write_count=0, provider_api_ram_quota_observed=False)
    resources = dict(schema='hepta-private-gpu-resources-v1', profile=profile, binding=binding,
        phase='final', scientific_source_entered=True, scientific_source_returned=True,
        torch_import_attempts=1, torch_import_returned=1, child_cuda_visible_devices='0',
        cgroup_enforced_by_this_runner=False, actual_rlimits=dict(AS=[-1,-1], CPU=[240,241],
            FSIZE=[1<<30]*2, NOFILE=[256]*2, CORE=[0,0]), affinity=[0,1], nice=15, pid=424242,
        instance_before=copy.deepcopy(instance), instance_after=copy.deepcopy(instance),
        gpu=dict(name='Tesla T4', major=7, minor=5, total_bytes=16<<30, free_before_bytes=8<<30,
                 allocator_budget_is_not_all_driver_allocations=True),
        torch_peak_allocated_bytes=1024, torch_peak_reserved_bytes=2048, self_peak_rss_bytes=4096,
        self_cpu_seconds_before_receipt=.1, reaped_child_cpu_seconds_before_receipt=0.,
        wall_seconds_before_receipt=.2)
    supervision = dict(schema='hepta-private-gpu-supervision-v1', profile=profile, binding=binding,
        reason=None, cloud_execution_stopped=True, cloud_process_group_alive=False, child_exit_code=0,
        popen_attempts=1, popen_returned=1, owned_pid=424242, root_start_ticks=99, samples=2,
        child_wall_before_cleanup_seconds=.25, peak_group_rss_sample_bytes=4096,
        peak_group_cpu_sample_seconds=.1, peak_group_process_count=1, max_proc_entries_scanned=10,
        output_truncated=False, streams={n:dict(stored=c.pin(b''),seen_bytes=0,eof=True,truncated=False) for n in c.STREAMS})
    ledger = {k:6 for k in ('full_model_started','full_model_returned','observers_completed',
        'encoder_host_started','encoder_host_returned','scorer_host_started','scorer_host_returned',
        'ACT_host_started','ACT_host_returned')}
    science = dict(schema='hepta-pocket72-private-t4-sixff-report-v1', event=c.EVENT,
        scientific_attempt_reported=True, production_adoption=False, model_accuracy_claimed=False,
        WATCH226_used=False, training_or_parameter_edits=0, science_completed=True,
        new_epoch_repeat_qualification_passed=True, failure=None, ledger=ledger,
        result=dict(encoder_features_are_new_full_forward_outputs=True,
                    capture=dict(all_repeat_word_checks_passed=True)))
    spec = dict(event=c.EVENT, protocol_pin=protocol_pin, framework_files={'TOY.py':c.pin(b'# toy\n')},
        framework_archive=c.pin(b'toy archive'), source_pin=c.pin(b'toy source'),
        manifest_pin=dict(bytes=1,sha256='2'*64), private_files=files,
        intent={'fixture_only':True}, intent_sha256='1'*64)
    record = dict(request_id=c.EVENT, provider='kaggle', account='qiqian', intent=spec['intent'],
        digest=spec['intent_sha256'], state='COLLECTED', lease_until=0, outcome=dict(compute_succeeded=True),
        provider_request_id='hc-'+40*'b', private_input_receipt=dict(dataset_ref=native['dataset_ref']),
        account_identity_sha256=binding['account_identity_sha256'],
        input_verification=dict(state='all_mounted_bytes_verified_before_task'))
    return dict(protocol=protocol, protocol_pin=protocol_pin, native=native, binding=binding,
                resources=resources, supervision=supervision, science=science, spec=spec, record=record)


def bundle(c, result, *, wrong_manifest=False):
    body = jb(result)
    manifest = dict(schema='hepta-pocket72-cloud-output-v1',files=[dict(name='RESULT.json',**c.pin(body))])
    if wrong_manifest: manifest['files'][0]['sha256']='0'*64
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_STORED) as z:
        for name, raw in [('RESULT.json',body),('OUTPUT_MANIFEST.json',jb(manifest))]:
            info=zipfile.ZipInfo(name);info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
            z.writestr(info,raw)
    return stream.getvalue()


def collection(c, result_module, f, manifest_name):
    record=copy.deepcopy(f['record']);spec=f['spec'];binding=f['binding']
    files={c.NATIVE_INPUT_NAME:jb(f['native']),c.RESOURCE_NAME:jb(f['resources']),
        c.SUPERVISION_NAME:jb(f['supervision']),c.BUNDLE_NAME:bundle(c,f['science']),
        c.LOCK_NAME:jb(dict(event=c.EVENT,framework_archive=spec['framework_archive'],
                           protocol=spec['protocol_pin'],one_science_child_max=1)),
        c.INPUT_AFTER_NAME:jb(dict(schema='hepta-kaggle-sixff-input-postcheck-v1',event=c.EVENT,
            binding=binding,passed=True,before_copy_files=spec['private_files'],after_files=spec['private_files']))}
    files.update({name:b'' for name in c.STREAMS})
    attempt=dict(schema='hepta-kaggle-sixff-attempt-v1',event=c.EVENT,binding=binding,
        profile=f['resources']['profile'],framework_files=spec['framework_files'],protocol=spec['protocol_pin'],
        science_qualification_passed=True,failures=[],resource_passed=True,input_postcheck_passed=True,
        parent_budget_passed=True,bundle_validation=result_module.science_bundle(files[c.BUNDLE_NAME]),
        published_except_attempt={n:c.pin(b) for n,b in files.items()},parent_cpu_before_attempt_receipt=.3,
        wall_seconds_before_attempt_receipt=.4,reaped_child_cpu_seconds=.1,
        production_adoption=False,unpriced_NDU_or_accuracy_claimed=False)
    files[c.ATTEMPT_NAME]=jb(attempt)
    files[manifest_name]=jb(dict(schema='hepta-artifact-manifest-v1',request_id=record['provider_request_id'],
        files=[dict(path=n,**c.pin(b)) for n,b in sorted(files.items())]))
    record['outputs']=dict(files=[dict(name=n,**c.pin(b)) for n,b in sorted(files.items())])
    return record,files


def set_path(root, path, value):
    for key in path[:-1]: root=root[key]
    root[path[-1]]=value
