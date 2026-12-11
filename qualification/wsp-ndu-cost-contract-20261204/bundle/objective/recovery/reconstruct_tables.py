"""Recover four lost deterministic tables from frozen responses; no model call."""
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import lzma
import resource
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    need(not sys.flags.optimize, 'optimized interpreter is unsupported')
    seal_path = ROOT/'objective/recovery/SEAL.json'
    seal_raw = seal_path.read_bytes()
    seal = json.loads(seal_raw)
    for name, pin in seal['files'].items():
        raw = (ROOT/name).read_bytes()
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'recovery input '+name)
    output = ROOT/'objective/tables'
    output.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 90))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    started, cpu = time.monotonic(), time.process_time()
    result = {'schema':'hepta.cost-objective-table-record-recovery.v1', 'status':'RUNNING',
              'seal_sha256':sha(seal_raw), 'original_seal_preserved':True,
              'new_native_calls':0, 'new_optimizer_calls':0, 'new_worlds':0,
              'recalculated_frozen_graph_tables':True,
              'new_quality_experiment':False, 'tables':[]}
    try:
        source = load_module(ROOT/'objective/original/diagnose.py', 'frozen_original_diagnose')
        exact = load_module(ROOT/'native/verify_cost_only.py', 'frozen_original_exact_auditor')
        original = json.loads((ROOT/'objective/original/RESULT.json').read_bytes())
        old_seal = json.loads((ROOT/'objective/original/SEAL.json').read_bytes())
        need(original['status'] == 'COMPLETE', 'original completed record')
        need(original['seal_sha256'] == sha((ROOT/'objective/original/SEAL.json').read_bytes()), 'original seal binding')
        for item in old_seal['inputs']:
            packed = (ROOT/'objective/inputs'/Path(item['path']).name).read_bytes()
            need(sha(packed) == item['compressed_sha256'], 'original packed response')
            raw = gzip.decompress(packed)
            need(sha(raw) == item['response_sha256'], 'original raw response')
            response = json.loads(raw)
            need(response['original_sha256'] == old_seal['original_sha256'] and
                 response['source_identity']['implementation_sha256'] == old_seal['implementation_sha256'], 'native identity')
            need(response['quality']['environment_law'] == item['law'] and
                 response['quality']['complete_requested_cohort_evaluated'] and
                 response['quality']['worlds_requested'] == response['quality']['worlds_checked'] ==
                 len(response['quality']['worlds']) == 2, 'law and complete cohort')
            for ordinal, world in enumerate(response['quality']['worlds']):
                summary, table = source.analyze(world, exact)
                summary['law'] = item['law']
                name = item['law']+'.world'+str(ordinal)+'.all_actions.json.gz'
                prior = next(w for w in original['worlds'] if w['table']['path'] == name)
                need(summary == {k:v for k,v in prior.items() if k != 'table'}, 'all original summary fields '+name)
                payload = source.encoded(table)
                need(sha(payload) == prior['table']['sha256'], 'original raw table SHA '+name)
                need(len(table) == prior['table']['contexts'], 'original table population')
                # One complete semantic table per XZ object. No byte chunking.
                packed_xz = lzma.compress(payload, preset=6)
                need(len(packed_xz) <= 512000, 'whole-table blob size')
                destination = output/(name.removesuffix('.gz')+'.xz')
                with destination.open('xb') as stream:
                    stream.write(packed_xz)
                regenerated_gzip = gzip.compress(payload, mtime=0)
                result['tables'].append({'law':item['law'], 'world_ordinal':ordinal,
                    'path':str(destination.relative_to(ROOT)), 'bytes':len(packed_xz),
                    'sha256':sha(packed_xz), 'raw_bytes':len(payload), 'raw_sha256':sha(payload),
                    'original_gzip_sha256':prior['table']['compressed_sha256'],
                    'regenerated_gzip_sha256':sha(regenerated_gzip),
                    'regenerated_gzip_matches_original':sha(regenerated_gzip) == prior['table']['compressed_sha256'],
                    'all_original_mathematical_summary_fields_equal':True,
                    'contexts':len(table)})
        need(len(result['tables']) == 4, 'all four tables')
        for name, pin in seal['files'].items():
            raw = (ROOT/name).read_bytes()
            need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'unchanged recovery input '+name)
        need(seal_path.read_bytes() == seal_raw, 'recovery seal unchanged')
        result['status'] = 'PASS'
    except Exception as error:
        result.update(status='FAIL', error=repr(error), traceback=traceback.format_exc())
    result.update(wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu)
    destination = ROOT/'objective/recovery/RESULT.json'
    with destination.open('xb') as stream:
        stream.write(encoded(result))
    print(json.dumps(result))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
