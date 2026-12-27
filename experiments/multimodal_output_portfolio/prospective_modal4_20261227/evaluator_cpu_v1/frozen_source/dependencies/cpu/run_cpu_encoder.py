"""One CPU-28 attempt, original F32 scientific body and qualified group recorder."""
import os
import gc
from pathlib import Path
import resource
import time
import traceback
from gpu_io import Work, canonical, checked, descriptor, need, parse, stable, write
from cpu_artifacts import archive
from cpu_environment import observe, source_gate
from cpu_inputs import inputs, MODES
from cpu_readback import complete_readback
from n4_retention import Store
from n4_return_pack import PURE_PROFILE


def main():
    source = Path(__file__).resolve().parent
    plan = parse(stable(source / 'CPU_PLAN.json', 65536))
    output = Path.cwd() / 'science'; output.mkdir(mode=0o700, exist_ok=False)
    work = Work(plan['work_seconds']); start_cpu = time.process_time()
    store = None; encoder = None; result = None; ledger = None; error = None; failures = []
    before = None; after = None; actual_forwards = 0
    try:
        source_before = source_gate(source, os.environ['CPU28_SOURCE_MANIFEST_SHA256'])
        write(output / 'SOURCE_BEFORE.json', canonical(source_before))
        public_root = Path(os.environ['HEPTA_PUBLIC_INPUT_ROOT'])
        raw = stable(public_root / 'CPU_BINDING.json', 1 << 20)
        need(descriptor(raw)['sha256'] == os.environ['CPU28_BINDING_SHA256'], 'Exact actual CPU request binding')
        binding = parse(raw)
        need(binding['backend'] == 'desktop-cpu-f32'
             and binding['encoder_source_manifest_sha256'] == source_before['source_manifest_sha256'], 'Independent CPU backend source')
        env_raw = checked(source / 'ENVIRONMENT_REQUIREMENT.json', binding['environment_requirement'], 65536)
        before = observe(parse(env_raw), work.check)
        need(len(before['affinity']) == 1, 'One actual CPU affinity')
        write(output / 'ENVIRONMENT_BEFORE.json', canonical(before))
        public, payloads = inputs(public_root, binding)
        store = Store(output / 'returns', pure_profile=PURE_PROFILE,
                      seconds=max(1, work.deadline-time.monotonic()), raw_cap=plan['return_raw_bytes'])
        store.capture('cpu_complete_public_inputs', {'manifest': public, 'binding': binding,
                      'binding_original': raw,
                      'public_manifest_original': stable(public_root/'GPU_INPUT_MANIFEST.json',256<<10),
                      'source_public_manifest_original': stable(public_root/'SOURCE_PUBLIC_MANIFEST.json',256<<10),
                      'original_observed_payloads': tuple(payloads)})
        from cpu_encode_calls import Encoder
        api = stable(source / 'MODEL_API.original.json', 1 << 20)
        lock = stable(source / 'RUNTIME_LOCK.original.json', 65536)
        encoder = Encoder(Path(plan['model_root']), api, lock, store=store,
                          check=lambda: (work.check(), store.gate()))
        image_processor = encoder.session['processor'].image_processor
        need(type(image_processor).__module__ == 'transformers.models.gemma4.image_processing_gemma4'
             and type(image_processor).__name__ == 'Gemma4ImageProcessor', 'Actual additional image processor implementation')
        rows = []
        for ordinal, source_row in enumerate(public['rows']):
            exported = {}
            for mode, name in enumerate(MODES):
                raw_pair, detail = encoder.one(mode, payloads[ordinal*4+mode])
                filename = 'embeddings/%02d_%s.f32' % (ordinal, name)
                write(output / filename, raw_pair)
                exported[name] = {**detail, 'file': {'path': filename, **descriptor(raw_pair)}}
                encoder.calls.measure('pair_group_flush', lambda: store.flush('complete_public_input_pair'))
                encoder.calls.promote()
            rows.append({k: source_row[k] for k in ('episode_id','participant_id','window_identity',
                'source_asset_identity','public_producer_identity','observation_source_identity')} | {'embeddings': exported})
        final = encoder.finish()
        after = observe(parse(env_raw), work.check)
        need(before == after, 'Whole declared CPU environment before and after')
        write(output / 'ENVIRONMENT_AFTER.json', canonical(after))
        result = {'schema': 'ndu.modal4.prospective-cpu-encoder-seven.v1', 'passed': True,
            'backend': 'desktop-cpu-f32', 'model_revision': binding['model_revision'],
            'public_manifest': binding['public_manifest'], 'binding': descriptor(stable(public_root/'CPU_BINDING.json',1<<20)),
            'model_freeze_identity': public['model_freeze_identity'], 'rows': rows, 'final': final,
            'preparation_plan_identity': binding['preparation_plan_identity'],
            'new_target_reads': 0, 'new_media_reads': 0, 'candidate_updates': 0,
            'actual_normal_job': os.environ['HEPTA_RUNTIME_JOB_ID']}
        store.capture('complete_cpu_encoder_return', result)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        if encoder is not None:
            actual_forwards = encoder.forward_index
            try: encoder.close()
            except BaseException as exc: failures.append({'stage':'encoder_close','error':repr(exc)})
        if store is not None:
            try: write(output/'CLOSE_RETURN.original.json', canonical(store.close()))
            except BaseException as exc: failures.append({'stage':'group_close','error':repr(exc)})
        if encoder is not None:
            try:
                ledger = encoder.calls.report(); write(output/'ACTUAL_CALLS.json', canonical(ledger))
            except BaseException as exc: failures.append({'stage':'call_ledger','error':repr(exc)})
        if store is not None:
            try: write(output/'ACTUAL_STORAGE.json', canonical(store.timing_report()))
            except BaseException as exc: failures.append({'stage':'storage_prefix','error':repr(exc)})
        if result is not None:
            try: write(output/'RESULT.json', canonical(result))
            except BaseException as exc: failures.append({'stage':'result','error':repr(exc)})
        # Remove all task-owned model/processor and old writer references before
        # constructing a separate full readback graph. This does not claim that
        # a library allocator or the OS immediately releases resident pages.
        encoder = None; store = None
        try:
            collected = gc.collect()
            write(output/'MODEL_REFERENCE_RELEASE.json',canonical({'task_model_and_store_references_cleared':True,
                'garbage_collected_objects':collected,'before_complete_typed_readback':True,
                'operating_system_page_release_claimed':False,'new_scientific_calls':0}))
        except BaseException as exc: failures.append({'stage':'reference_release','error':repr(exc)})
        if error is None and not failures:
            try: write(output/'COMPLETE_TYPED_READBACK.json', canonical(complete_readback(output,result,ledger)))
            except BaseException as exc: failures.append({'stage':'complete_readback','error':repr(exc)})
        try: write(output/'SOURCE_AFTER.json', canonical(source_gate(source,os.environ['CPU28_SOURCE_MANIFEST_SHA256'])))
        except BaseException as exc: failures.append({'stage':'source_after','error':repr(exc)})
        usage = resource.getrusage(resource.RUSAGE_SELF)
        process = {'schema':'ndu.cpu28.process.v1','passed':error is None and not failures,'error':error,
            'finalization_errors':failures,'normal_job':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
            'wall_seconds':time.monotonic()-work.start,'self_cpu_seconds':time.process_time()-start_cpu,
            'max_rss_kib_linux':usage.ru_maxrss,'actual_forwards':actual_forwards,
            'scope':'computation_and_full_readback_before_archive','archive_success_claimed':False,
            'actual_calls':None if ledger is None else ledger['counts'],'new_targets_or_downloads':0}
        write(output/'PROCESS.json',canonical(process))
        record = None; archive_failures = []
        try: record = archive(output,Path.cwd()/'CPU_ENCODER.original.zip')
        except BaseException as exc:
            archive_failures.append({'stage':'archive','error':repr(exc)})
        write(Path.cwd()/'CPU_ENCODER_RECEIPT.json',canonical({'schema':'ndu.cpu28.archive-receipt.v1',
            'passed':process['passed'] and record is not None and not archive_failures,
            'archive_finalization_errors':archive_failures,'process':process,'archive':record,
            'source_manifest_sha256':os.environ['CPU28_SOURCE_MANIFEST_SHA256']}))
    if not process['passed'] or record is None or archive_failures:
        raise RuntimeError('CPU-28 did not complete; original prefix retained')


if __name__ == '__main__': main()
