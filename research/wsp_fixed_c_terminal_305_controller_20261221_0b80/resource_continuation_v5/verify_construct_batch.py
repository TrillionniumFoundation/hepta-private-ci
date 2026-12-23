"""Apply the frozen seal checks to one collected batch; no new scientific call."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import time


def main(a):
    start, cpu = time.monotonic(), time.process_time()
    root = Path(a.task_root)
    source = root / 'source'
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source))
    import controller_common as c
    import seal_construct as seal
    source_raw = c.read(source / 'SOURCE_MANIFEST_FROZEN.json', 1 << 20)
    c.need(c.pin(source_raw)['sha256'] ==
           '37e2ff4ec03d86f81f29230f83af2e8819dc77d73ca5e3add4f9ea1cca76ae78',
           'original frozen source manifest')
    manifest = c.unique(source_raw)
    for row in manifest['files']:
        c.read(source / row['name'], 1 << 20, row)
    prep_raw = c.read(root / 'construct' / 'PREPARED_INDEX.json', 1 << 20)
    c.need(c.pin(prep_raw)['sha256'] ==
           'e196de3c6ae7c4aa579f6716918b684d37a9779b6e5b40ba029d343113971122',
           'complete original rebound index')
    prep = c.unique(prep_raw)
    batch = prep['batches'][a.index]
    c.need(batch['batch_index'] == a.index and batch['request_id'] == c.task_id('construct', a.index),
           'fixed ordered original batch')
    _metadata, cases = c.load_master(root / 'metadata' / 'DATA_INTERFACE_PLAN.json')
    axis = cases[a.index * 16:min(305, (a.index + 1) * 16)]
    directory = root / 'control' / f'construct_{a.index:02d}'
    item_raw = c.read(directory / 'formal_receipts' / 'ITEM.json', 1 << 20)
    item = c.unique(item_raw)
    raw, docs, binding = seal.verify_job(item, batch, manifest, 'construct')
    report, decoded = c.read_case_archive(raw['result'], a.index, axis)
    c.need(report['phase'] == 'construct' and report['request_id'] == batch['request_id'] and
           report['batch_input'] == batch['batch'] and
           report['entry_sha256'] == manifest['entry']['sha256'] and
           report['modules'] == manifest['modules'], 'child source and exact batch identity')
    inventory = {r['name']: r for r in batch['private_inventory']}
    c.need(report['payload_input'] == {k: inventory['PAYLOAD.zip'][k] for k in ('bytes', 'sha256')} and
           report['runtime_identity_sha256'] == binding['runtime_identity_sha256'] and
           report['input_attestation_sha256'] == binding['before_attestation_sha256'] and
           report['resources_sha256'] == binding['resources_sha256'] and
           report['global_release'] is None, 'private child receipt chain')
    c.need(all(r['permitted'] is True for r in report['source_open_audit']) and
           all(report['counts'][k] == 0 for k in ('Actor', 'Bellman_max_DP', 'new_worlds')),
           'own-only audited execution scope')
    totals = Counter()
    for (record, candidate, expanded), case in zip(decoded, axis):
        c.need(candidate['outcome'] in seal.OUTCOMES, 'closed construction outcome')
        scientific = candidate['outcome'] in ('OPTIMAL', 'INFEASIBLE', 'INCOMPLETE')
        if scientific:
            c.need(candidate['schema'] == 'fixed-c-candidate-v2' and
                   candidate['inputs'] == case['candidate_files'] and
                   candidate['zero_own_mass_default'] == 'STOP' and
                   candidate['alpha'] == '19/20' and candidate['extra_price'] == '0' and
                   candidate['production_NDU'] is False and
                   candidate['original_196_weight_equivalence'] is False,
                   'fixed candidate domain')
            c.need(candidate['solution']['status'] == candidate['outcome'] and
                   candidate['solution']['information_collection_or_stopping_changes'] == 0,
                   'immutable fixed-C outcome')
        else:
            c.need(candidate['phase'] == 'construct', 'administrative outcome phase')
        totals[candidate['outcome']] += 1
    c.need(time.monotonic() - start < 30 and time.process_time() - cpu < 20,
           'metadata receipt verification budget')
    result = dict(schema='fixed-c-individual-construction-receipt-check-v1',
                  request_id=batch['request_id'], batch_index=a.index,
                  source_manifest=c.pin(source_raw), prepared_index=c.pin(prep_raw),
                  receipt_item=c.pin(item_raw), artifact=c.pin(raw['result']),
                  all_required_original_seal_checks_passed=True, binding=binding,
                  outcomes=dict(totals), cases=len(axis), original_counts=report['counts'],
                  original_scientific_cpu_before_final_archive=report['cpu_seconds_before_final_archive'],
                  original_scientific_wall_before_final_archive=report['wall_seconds_before_final_archive'],
                  global_seal_not_created=True, independent_law_not_released=True,
                  own_runtime_released=docs['router_record']['receipts']['release']['phase'] == 'released',
                  new_Actor=0, new_DP=0, new_LP=0,
                  verification_cpu_before_write=time.process_time()-cpu,
                  verification_wall_before_write=time.monotonic()-start)
    output = directory / 'VERIFIED.json'
    c.create(output, c.jb(result))
    print(json.dumps(dict(batch_index=a.index, cases=len(axis), outcomes=dict(totals),
                          counts=report['counts'], verified=str(output),
                          binding=binding, artifact=c.pin(raw['result'])), sort_keys=True))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--task-root', required=True)
    p.add_argument('--index', type=int, required=True)
    main(p.parse_args())
