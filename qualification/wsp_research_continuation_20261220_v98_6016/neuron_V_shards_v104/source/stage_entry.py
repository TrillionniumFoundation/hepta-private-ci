"""Single official private60 stage. No scheduler, retry, or unreviewed fallback."""
from pathlib import Path
import importlib
import json
import os
import resource
import signal
import sys
import time
from shared import need, pin, bounded_read, Inputs, Outputs
import runtime_contract


def run(cfg, source_root, own_sources, cloud_path):
    stage = cfg['stage']
    need(cfg['runtime_image_contract_id'] == runtime_contract.IMAGE_CONTRACT,
         'explicit new runtime image contract before actual stage admission')
    need(stage in ('G', 'E', 'V') and cfg['key'] == Path(cfg['key']).name, 'one frozen stage/key')
    receipt = runtime_contract.official(cfg, cloud_path)
    identity = runtime_contract.process_identity()
    hz = os.sysconf('SC_CLK_TCK')
    need(type(hz) is int and hz > 0 and hasattr(time, 'CLOCK_BOOTTIME'), 'actual Linux child start clock')
    def age():
        return time.clock_gettime(time.CLOCK_BOOTTIME)-identity['start_ticks']/hz
    need(0 <= age() < 55, 'original child still within fixed science wall before entry')
    checkpoint, counts = {}, {}
    def budget(phase, ordinal):
        checkpoint.update(phase=phase, ordinal=ordinal)
        need(time.process_time() <= 40 and age() <= 55, 'same whole-child40CPU55wall success gate')
    def finish_budget():
        need(time.process_time() <= 44 and age() <= 58, 'bounded finalization before official45CPU60wall')
    def deadline(_signum, _frame):
        raise TimeoutError('fixed original private process deadline')
    signal.signal(signal.SIGALRM, deadline); signal.signal(signal.SIGXCPU, deadline)
    signal.alarm(max(1, int(58-age())))
    output_root = receipt['work']/cfg['key']
    output_root.mkdir(mode=0o700, exist_ok=False)
    outputs = Outputs(output_root, budget, cfg['artifact_names'])
    inputs = Inputs(receipt['input_root'], cfg['inputs'])
    outputs.json('BOOT.json', {'schema':'fresh64-stage-boot-v1', 'stage':stage,'key':cfg['key'],
        'process':identity,'clock_ticks_per_second':hz,'source_cloud':receipt['cloud_pin'],
        'protocol_sha256':cfg['protocol_sha256'], 'actual_child_age':age(),
        'runtime_image_contract_id':cfg['runtime_image_contract_id'],
        'official_resources':receipt['resource_receipt'],
        'official_before_child_input_receipt':receipt['input_receipt'],
        'official_resources_raw_pin':pin(receipt['resource_receipt_raw']),
        'official_before_child_input_receipt_raw_pin':pin(receipt['input_receipt_raw']),
        'automatic_retry':False, 'new_metadata_job':False, 'zero_research_tape_draws_before_stage_G_run':True}, 1 << 20)
    own_pins = {name:{'bytes':size,'sha256':sha} for name,(_raw,size,sha) in own_sources.items()}
    def own_readback():
        for ordinal, (name, expected) in enumerate(sorted(own_pins.items())):
            budget('own_source_readback', ordinal)
            bounded_read(Path(source_root)/name, 256 << 10, expected)
    def original_readback(prepared):
        root = prepared.get('source_root')
        if root is not None:
            for ordinal, (name, expected) in enumerate(sorted(cfg['original_source_members'].items())):
                budget('original_source_readback', ordinal)
                bounded_read(Path(root)/name, 2 << 20, expected)

    before = after = prepared = science = failure = None
    before_ref = after_ref = None
    profiles = {}
    try:
        for key in runtime_contract.THREAD_KEYS:
            need(os.environ.get(key) == '1', 'frozen thread controls set before NumPy imports')
        import encodings.cp437
        np = importlib.import_module('numpy')
        importlib.import_module('numpy.random')
        importlib.import_module('numpy.random._pickle')
        importlib.import_module('threadpoolctl')
        # Identical definition/import closure across G/E, with no module.run
        # called here. np.random constructors are not invoked in preparation.
        modules = {letter:importlib.import_module(name) for letter,name in
            (('G','generate_once'),('E','evaluate_once'),('V','verify_once'))}
        worker = modules[stage]
        own_readback()
        parent_sources = {}
        if stage in ('G','E'):
            interface = cfg['interface_member']
            # The interface bytes are available in the separately frozen source
            # ZIP. Read only that exact member before worker.prepare extracts
            # and verifies the complete20-member original closure.
            import io, zipfile
            original_zip = inputs.read('original_sources')
            with zipfile.ZipFile(io.BytesIO(original_zip)) as z:
                info = z.getinfo(interface)
                need(info.file_size == cfg['original_source_members'][interface]['bytes'] <= 2 << 20,
                     'fixed interface member size')
                raw = z.read(info)
                need(pin(raw) == cfg['original_source_members'][interface], 'exact original interface bytes')
                parent_sources['fresh_interfaces_4304.py'] = raw
        budget('before_stage_preparation_no_draw_or_forward', 0)
        prepared = worker.prepare(np, cfg, inputs, outputs, budget, parent_sources, counts)
        counts['stage_preparation_completed'] = True
        original_readback(prepared)
        excludes = [source_root]
        if prepared.get('source_root') is not None: excludes.append(prepared['source_root'])
        before = runtime_contract.observe(np, excludes, outputs, 'BEFORE', budget)
        before_ref = outputs.json('RUNTIME_BEFORE.json', before, 1 << 20)
        profiles = {'before_frozen':True, 'numerical_contract':before['numerical_contract']}
        budget('before_unique_scientific_stage_run', 0)
        counts['stage_run_calls'] = 1
        science = worker.run(np, cfg, prepared, inputs, outputs, budget, counts, profiles)
        need(science['completed'], 'whole scientific stage result')
        after = runtime_contract.observe(np, excludes, outputs, 'AFTER', budget)
        need(before['numerical_contract'] == after['numerical_contract']
             and before['process'] == after['process'] == identity
             and before['affinity'] == after['affinity'] and before['nice'] == after['nice'],
             'complete original module/image/control closure stable across stage')
        after_ref = outputs.json('RUNTIME_AFTER.json', after, 1 << 20)
        original_readback(prepared)
        own_readback()
        inputs.check_unchanged(budget)
        need(bounded_read(receipt['attestation_path'], 1 << 20)[0] == receipt['input_receipt_raw']
             and bounded_read(receipt['resource_path'], 1 << 20)[0] == receipt['resource_receipt_raw'],
             'official before-phase receipts unchanged inside running child')
        need(runtime_contract.process_identity() == identity, 'same actual scientific child at finish')
        budget('all_stage_source_and_input_readbacks_done', len(inputs.reads))
    except BaseException as exc:
        failure = {'type':type(exc).__name__,'message':str(exc)[:2000],
                   'last_checkpoint':dict(checkpoint)}

    # Failure prefixes and empty declared placeholders remain collectable. Full
    # content verification occurs before the final success bit is chosen.
    artifacts = {}
    try:
        artifacts = outputs.readback_all(lambda phase,i: finish_budget())
        if failure is None:
            budget('all_declared_artifact_bytes_read_back', len(artifacts))
    except BaseException as exc:
        failure = failure or {'type':type(exc).__name__,'message':str(exc)[:2000],
                              'last_checkpoint':dict(checkpoint)}
    completed = failure is None and science is not None and before is not None and after is not None
    result = {'schema':'fresh64-stage-result-v1','stage':stage,'key':cfg['key'],
        'completed':completed,'eligible_for_next_stage':completed and stage in ('G','E'),
        'error':failure,'counts':counts,'scientific_result':science,
        'process':identity,'clock_ticks_per_second':hz,'protocol_sha256':cfg['protocol_sha256'],
        'cloud_sha256':receipt['cloud_pin']['sha256'],'upstream':cfg.get('upstream',{}),
        'numerical_contract':None if before is None else before['numerical_contract'],
        'runtime_before':before_ref,'runtime_after':after_ref,
        'actual_runtime_before_entropy_or_Actor':before is not None,
        'runtime_image_contract_id':cfg['runtime_image_contract_id'],
        'legacy_inventory_source_preserved_but_not_used_for_this_new_contract':True,
        'original_sources_and_inputs_checked_after':completed,
        'artifacts_before_result':{n:p for n,p in artifacts.items() if n not in ('RESULT.json','FINALIZATION.json')},
        'all_declared_prefix_bytes_read_back':len(artifacts) == len(cfg['artifact_names']),
        'initial_official_receipts':{'input':pin(receipt['input_receipt_raw']),
                                     'resource':pin(receipt['resource_receipt_raw'])},
        'CPU_before_result':time.process_time(),'child_wall_before_result':age(),
        'max_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'automatic_retry':False,'scientific_budget_expanded':False,
        'population_risk_success_not_implied_by_stage_completion':True}
    finish_budget()
    result_ref = outputs.json('RESULT.json', result, 2 << 20)
    finish_budget()
    final = {'schema':'fresh64-stage-finalization-v1','stage':stage,'key':cfg['key'],
        'completed':completed,'result':result_ref,'process':identity,
        'all_previous_completed_output_bytes_read_back':True,
        'CPU_before_finalization':time.process_time(),'child_wall_before_finalization':age(),
        'authority_exit0_and_normal_collected_released_required':True}
    final_ref = outputs.json('FINALIZATION.json', final, 65536)
    finish_budget()
    print(json.dumps({'key':cfg['key'],'stage':stage,'completed':completed,
        'RESULT':result_ref,'FINALIZATION':final_ref,'CPU_through_final_readback':time.process_time(),
        'child_wall_through_final_readback':age()},sort_keys=True))
    return 0 if completed else 2
