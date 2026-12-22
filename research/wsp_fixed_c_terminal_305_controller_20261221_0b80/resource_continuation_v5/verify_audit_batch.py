"""Verify collected audit bytes against the frozen global seal, without a new DP."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import time


def main(a):
    start, cpu = time.monotonic(), time.process_time()
    root = Path(a.task_root)
    source = root / 'source'
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source))
    import controller_common as c
    from seal_construct import verify_job
    c.need(re.fullmatch('[0-9a-f]{64}', a.prepared_sha256) is not None,
           'exact saved audit-index identity')
    source_raw = c.read(source / 'SOURCE_MANIFEST_FROZEN.json', 1 << 20)
    c.need(c.pin(source_raw)['sha256'] ==
           '37e2ff4ec03d86f81f29230f83af2e8819dc77d73ca5e3add4f9ea1cca76ae78',
           'same frozen source manifest')
    manifest = c.unique(source_raw)
    for row in manifest['files']:
        c.read(source / row['name'], 1 << 20, row)
    _metadata, cases = c.load_master(root / 'metadata' / 'DATA_INTERFACE_PLAN.json')
    seal_raw = c.read(root / 'global_seal' / 'GLOBAL_SEAL.json', 4 << 20)
    seal = c.unique(seal_raw)
    c.need(seal['event'] == c.EVENT and seal['all_305_cases_sealed'] is True and
           seal['unknown_jobs'] == [] and [x['index'] for x in seal['cases']] == list(range(305)),
           'complete same pre-evaluation candidate seal')
    prepared_raw = c.read(root / 'audit' / 'PREPARED_INDEX.json', 1 << 20)
    c.need(c.pin(prepared_raw)['sha256'] == a.prepared_sha256, 'fixed new audit preparation')
    prepared = c.unique(prepared_raw)
    c.need(prepared['schema'] == 'fixed-c-prepared-batches-v2' and prepared['phase'] == 'audit' and
           prepared['event'] == c.EVENT and prepared['source_manifest'] == c.pin(source_raw) and
           prepared['global_seal'] == c.pin(seal_raw) and len(prepared['batches']) == 20,
           'exact authorized audit input axis')
    batch = prepared['batches'][a.index]
    c.need(batch['batch_index'] == a.index and batch['request_id'] == c.task_id('audit', a.index),
           'fixed original audit batch')
    directory = root / 'control' / f'audit_{a.index:02d}'
    item_raw = c.read(directory / 'formal_receipts' / 'ITEM.json', 1 << 20)
    item = c.unique(item_raw)
    raw, docs, binding = verify_job(item, batch, manifest, 'audit')
    axis = cases[a.index*16:min(305, (a.index+1)*16)]
    report, decoded = c.read_case_archive(raw['result'], a.index, axis)
    c.need(report['phase'] == 'audit' and report['request_id'] == batch['request_id'] and
           report['batch_input'] == batch['batch'] and
           report['entry_sha256'] == manifest['entry']['sha256'] and
           report['modules'] == manifest['modules'] and
           report['runtime_identity_sha256'] == binding['runtime_identity_sha256'] and
           report['input_attestation_sha256'] == binding['before_attestation_sha256'] and
           report['resources_sha256'] == binding['resources_sha256'],
           'audit source and original receipt chain')
    c.need(report['global_release'] == dict(global_seal=c.pin(seal_raw),
           candidate_artifact=seal['batches'][a.index]['artifact'],
           all_case_byte_pins_verified_before_law_read=True), 'same globally frozen candidate release')
    c.need(all(x['permitted'] is True for x in report['source_open_audit']) and
           all(report['counts'][k] == 0 for k in ('Actor', 'Bellman_max_DP', 'new_worlds')),
           'fixed audit scope')
    for k, v in report['counts'].items():
        c.need(type(v) is int and v >= 0, 'exact nonnegative work count')
    totals = Counter()
    for (_record, value, _expanded), case in zip(decoded, axis):
        c.need(value['group'] == case['group'] and value['split'] == case['split'],
               'same original unfiltered groups/splits')
        if value['outcome'] == 'AUDITED':
            c.need(value['candidate_outcome'] == seal['cases'][case['index']]['record']['outcome'] and
                   value['extra_price'] == '0' and value['production_NDU'] is False and
                   value['all_state_gate_claim'] is False and
                   value['independent_law_used_for_construction'] is False,
                   'unchanged frozen candidate and audit claims')
        totals[value['outcome']] += 1
    c.need(time.monotonic()-start < 30 and time.process_time()-cpu < 20,
           'metadata verification budget')
    result = dict(schema='fixed-c-individual-audit-receipt-check-v1', batch_index=a.index,
                  request_id=batch['request_id'], source_manifest=c.pin(source_raw),
                  prepared_index=c.pin(prepared_raw), global_seal=c.pin(seal_raw),
                  receipt_item=c.pin(item_raw), artifact=c.pin(raw['result']), binding=binding,
                  all_required_original_audit_receipt_checks_passed=True,
                  aggregate_quality_gate_not_evaluated=True, cases=len(axis), outcomes=dict(totals),
                  original_counts=report['counts'],
                  original_scientific_cpu_before_final_archive=report['cpu_seconds_before_final_archive'],
                  original_scientific_wall_before_final_archive=report['wall_seconds_before_final_archive'],
                  own_runtime_released=docs['router_record']['receipts']['release']['phase'] == 'released',
                  new_Actor=0, new_DP=0, new_LP=0,
                  verification_cpu_before_write=time.process_time()-cpu,
                  verification_wall_before_write=time.monotonic()-start)
    c.create(directory / 'VERIFIED.json', c.jb(result))
    print(json.dumps(dict(batch_index=a.index, cases=len(axis), outcomes=dict(totals),
                          counts=report['counts'], artifact=c.pin(raw['result']),
                          aggregate_quality_gate_not_evaluated=True), sort_keys=True))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--task-root', required=True)
    p.add_argument('--index', type=int, required=True)
    p.add_argument('--prepared-sha256', required=True)
    main(p.parse_args())
