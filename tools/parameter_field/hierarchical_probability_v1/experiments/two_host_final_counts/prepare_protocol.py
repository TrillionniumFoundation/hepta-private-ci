"""Freeze source, exact saved parent, extracted training data, and shard protocol.

This preparation script performs no shard counting and no training. After it
creates FROZEN.json, any rerun refuses; science uses the resulting fixed bytes.
"""
import ast
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
import numpy as np
from wire import canonical, require, sha, write_new


def main():
    start, cpu = time.perf_counter(), time.process_time()
    directory = Path(__file__).resolve().parent
    evidence = Path('/workspace/scratch/80a60dcb04f5/evidence/digits_first_run')
    require(not (directory / 'FROZEN.json').exists(), 'protocol already frozen')
    report = json.loads((evidence / 'result.json').read_bytes())
    raw_npz = (evidence / 'frozen_data.npz').read_bytes()
    require(sha(raw_npz) == report['frozen_data_sha256'], 'original NPZ hash')
    original = np.load(evidence / 'frozen_data.npz', allow_pickle=False)
    ids = [int(v) for v in original['train_ids']]
    gates = original['train_gates']
    labels = original['train_labels']
    require(gates.shape == (1347,8) and labels.shape == (1347,) and len(ids) == 1347,
            'frozen digits dimensions')
    require(len(set(ids)) == 1347 and set(ids).isdisjoint(int(v) for v in original['test_ids']),
            'training/testing split')
    require(all(int(row.sum()) == 1 << 24 for row in gates) and int(gates.min()) >= 0,
            'dyadic gate grid')
    data = {'schema': 'hepta.two-host-digits.train-data.v1',
            'original_npz_sha256': sha(raw_npz), 'original_train_ids': ids,
            'rows': [[[int(v) for v in gate], int(label), '1']
                     for gate, label in zip(gates, labels)]}
    write_new(directory / 'train_data.json', data)
    for name in ('final.json','final.f64'):
        write_new(directory / name, (evidence / name).read_bytes())
    selected = ['__init__.py','arithmetic.py','model.py','statistics.py',
                'interval_statistics.py','saving.py','solver.py']
    frozen_package = directory / 'frozen_hpv1'
    frozen_package.mkdir(exist_ok=False)
    source_records = {}
    for name in selected:
        raw = (evidence / 'execution_source' / name).read_bytes()
        require(sha(raw) == report['source_sha256'][name], 'historical source hash: '+name)
        ast.parse(raw, filename=name)
        write_new(frozen_package / name, raw)
        source_records['frozen_hpv1/'+name] = {'bytes': len(raw), 'sha256': sha(raw),
            'origin': 'evidence/digits_first_run/execution_source/'+name}
    for name in ('wire.py','shard_worker.py','bootstrap.py','collector.py','prepare_protocol.py'):
        raw = (directory/name).read_bytes()
        ast.parse(raw, filename=name)
        source_records[name] = {'bytes': len(raw), 'sha256': sha(raw),
                                'origin': 'this task, frozen before first shard execution'}
    source_manifest = {'schema': 'hepta.two-host-digits.source-manifest.v1',
                       'files': source_records}
    write_new(directory / 'SOURCE_MANIFEST.json', source_manifest)
    protocol = {'schema': 'hepta.two-host-digits.protocol.v1',
        'task': '80a60dcb04f5-distributed-digits-v1',
        'declared_before_first_shard_execution': True,
        'frozen_at_utc': datetime.now(timezone.utc).isoformat(),
        'parent_identity': report['final']['identity'],
        'original_npz_sha256': sha(raw_npz),
        'final_manifest_sha256': sha((directory/'final.json').read_bytes()),
        'final_parameter_sha256': sha((directory/'final.f64').read_bytes()),
        'data_json_sha256': sha((directory/'train_data.json').read_bytes()),
        'source_manifest_sha256': sha((directory/'SOURCE_MANIFEST.json').read_bytes()),
        'historical_digits_protocol_sha256': report['protocol_sha256'],
        'rows': 1347, 'components': 8, 'tokens': 10,
        'gate_bits': 24, 'count_bits': 96, 'gap_bits': 96, 'saved_node_bits': 53,
        'raw_weights': 'integer 1 for every original training row; unchanged',
        'node_floor': '1/16', 'leaf_path_semantics': 'exact products of saved binary64 dyadic nodes',
        'shards': {'rog': {'positions': list(range(337)), 'rows': 337, 'raw_W': '337'},
                   'desktop': {'positions': list(range(337,1347)), 'rows': 1010, 'raw_W': '1010'}},
        'partition_semantics': 'positions in frozen train_ids order; approx 1:3; full disjoint coverage',
        'execution': {'entry': 'h.process_start configured host standard executable argv',
                      'python': '/usr/bin/python3', 'science_executions_per_host': 1,
                      'cpu_only': True, 'nice': 10, 'supervisor_timeout_seconds': 180,
                      'worker_timeout_seconds': 120,
                      'raw_arithmetic_budget_per_host_including_admission': 2000000,
                      'collector_core_arithmetic_budget_including_admission': 2000000,
                      'independent_oracle_bounds': '1347 rows, K=8, V=10, depth<=4, <=2048-bit intermediates',
                      'remote_directory': '/home/qian-qi/pft-research-80a60dcb04f5-distributed-digits-v1'},
        'saved_final_gap': report['trace'][-1]['gap'],
        'acceptance': ['both durable jobs finish zero', 'download actual raw counts and receipts',
                       'matching source/protocol/data/parent', 'complete exact-once train positions and IDs',
                       'sum raw counts and true raw W', 'full core interval recomputation',
                       'independent byte decoder/per-row enclosure/directed DP',
                       'gap exactly equals saved final gap', 'rejection controls pass'],
        'cost_scope': ['local preparation and any capacity/readiness blockage',
                       'per-host launch-with-upload round trip and stdin/base64 bytes',
                       'host bootstrap/admission/count/write time', 'state polling and download round trips',
                       'raw downloaded artifact bytes', 'local collector and independent verification time'],
        'limitations': ['both hosts receive full public frozen gates for common dataset admission',
                        'count work is disjoint; data staging is duplicated',
                        'not privacy-preserving, adversarial attestation, native HIA or end-to-end speedup',
                        'no model or dataset edits; no training; no other jobs adopted or released']}
    require(report['trace'][-1]['parent'] == protocol['parent_identity'], 'saved final gap parent')
    write_new(directory / 'PROTOCOL.json', protocol)
    paths = sorted(source_records) + ['SOURCE_MANIFEST.json','PROTOCOL.json',
                                     'train_data.json','final.json','final.f64']
    bundle_records = {name: {'bytes': (directory/name).stat().st_size,
                            'sha256': sha((directory/name).read_bytes())} for name in paths}
    bundle = {'schema': 'hepta.two-host-digits.bundle.v1',
              'protocol_sha256': sha((directory/'PROTOCOL.json').read_bytes()),
              'files': bundle_records}
    write_new(directory / 'BUNDLE_MANIFEST.json', bundle)
    files = {name: base64.b64encode((directory/name).read_bytes()).decode('ascii')
             for name in paths+['BUNDLE_MANIFEST.json']}
    request_receipts = {}
    for host in protocol['shards']:
        request = {'task': protocol['task'], 'host': host,
                   'remote_directory': protocol['execution']['remote_directory'],
                   'bundle_manifest_sha256': sha((directory/'BUNDLE_MANIFEST.json').read_bytes()),
                   'files': files}
        raw = canonical(request)
        require(len(raw) <= 1 << 20, 'bounded h stdin')
        request_receipts[host] = write_new(directory / ('request_'+host+'.json'), raw)
    receipt = {'schema': 'hepta.two-host-digits.frozen.v1',
               'frozen_at_utc': datetime.now(timezone.utc).isoformat(),
               'protocol_sha256': bundle['protocol_sha256'],
               'source_manifest_sha256': protocol['source_manifest_sha256'],
               'bundle_manifest_sha256': sha((directory/'BUNDLE_MANIFEST.json').read_bytes()),
               'requests': request_receipts,
               'decoded_bundle_bytes': sum(v['bytes'] for v in bundle_records.values())
                                       +(directory/'BUNDLE_MANIFEST.json').stat().st_size,
               'prepare_wall_seconds': time.perf_counter()-start,
               'prepare_cpu_seconds': time.process_time()-cpu,
               'preparation_performed_no_scientific_shard_counting': True,
               'local_storage': str(directory),
               'storage_exception': 'coordinator authorized /tmp after shared /workspace ENOSPC'}
    write_new(directory / 'FROZEN.json', receipt)
    print(json.dumps(receipt, indent=2), flush=True)


if __name__ == '__main__':
    main()
