"""Original-archive readback, with no actor import or regenerated trajectory."""
from array import array
import ast
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent
RAW_SHA = '35cc2560dc18c6f499bff285f5623245687052fc470d9e75d33e93ec77501379'
METHODS = ('rho_1_128', 'rho_0')
SHAPES = {'decomposition.npy': (2,256,64,10), 'forecast.npy': (2,256,64),
          'log_joint.npy': (2,256,65,12,2), 'oracle_forecast.npy': (256,64),
          'oracle_posterior.npy': (256,65), 'outputs.npy': (2,256,64,2)}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def array_read(raw, shape):
    assert raw[:8] == b'\x93NUMPY\x01\x00'
    n = struct.unpack('<H', raw[8:10])[0]
    assert ast.literal_eval(raw[10:10+n].decode('ascii')) == {
        'descr': '<f8', 'fortran_order': False, 'shape': shape}
    assert len(raw) == 10+n+8*math.prod(shape)
    values = array('d'); values.frombytes(raw[10+n:])
    if sys.byteorder != 'little': values.byteswap()
    assert all(map(math.isfinite, values))
    return values

def read_original():
    raw = (ROOT/'RAW.zip').read_bytes()
    assert len(raw) == 10648243 and sha(raw) == RAW_SHA
    with zipfile.ZipFile(ROOT/'RAW.zip') as z:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist())) == 13
        mr = z.read('MANIFEST.json')
        assert sha(mr) == 'fe833d879ecb7b5266dc854e79fcec1f2a58bbc7c5df2e963bd4d9b4a4b6825c'
        manifest = json.loads(mr)
        assert set(manifest) == set(z.namelist())-{'MANIFEST.json'}
        for name, identity in manifest.items():
            b = z.read(name)
            assert len(b) == identity['bytes'] and sha(b) == identity['sha256']
        inputs = [json.loads(x) for x in z.read('INPUTS.jsonl').splitlines()]
        records = [json.loads(x) for x in z.read('RECORDS.jsonl').splitlines()]
        result = json.loads(z.read('RESULT.json'))
        arrays = {n: array_read(z.read(n), s) for n,s in SHAPES.items()}
    assert len(inputs) == len(records) == 256
    assert result['accepted_diagnostic'] and not result['production_adoption']
    assert tuple(result['methods']) == METHODS
    groups = {}
    for i,(source,record) in enumerate(zip(inputs, records)):
        assert all(source[k] == record[k] for k in ('family','pair','seed','mirror'))
        fi = ('markov_iid','markov_high_hazard').index(source['family'])
        assert source['seed'] == 20261231050100+100000*fi+source['pair']
        assert source['hazard_denominator'] == (8,4)[fi]
        for k in ('observations','latent_truth'):
            assert len(source[k]) == 64 and all(x in (-1,1) for x in source[k])
        groups.setdefault((source['family'],source['pair']), []).append(i)
    assert len(groups) == 128
    comparisons = 0; directions = {}
    for family,group in result['families'].items():
        assert [row['pair'] for row in group['pairs']] == list(range(64))
        for pair in range(64):
            ii = groups[(family,pair)]; assert len(ii) == 2
            a,b = (inputs[i] for i in ii); assert [a['mirror'],b['mirror']] == [1,-1]
            for k in ('observations','latent_truth'): assert a[k] == [-x for x in b[k]]
            stored = group['pairs'][pair]['values']
            for method in (*METHODS,'oracle'):
                for metric,value in stored[method].items():
                    assert value == math.fsum(records[i]['metrics'][method][metric] for i in ii)/2
                    comparisons += 1
            for metric,value in stored['rho_1_128_minus_rho_0'].items():
                assert value == stored[METHODS[0]][metric]-stored[METHODS[1]][metric]
                comparisons += 1
        for method,metrics in group['means'].items():
            for metric,value in metrics.items():
                assert value == math.fsum(r['values'][method][metric] for r in group['pairs'])/64
                comparisons += 1
        directions[family] = {}
        for metric in group['means'][METHODS[0]]:
            ds = [r['values']['rho_1_128_minus_rho_0'][metric] for r in group['pairs']]
            directions[family][metric] = dict(positive=sum(x>0 for x in ds), zero=sum(x==0 for x in ds),
                negative=sum(x<0 for x in ds), minimum=min(ds), maximum=max(ds))
    return inputs,records,result,arrays,groups,comparisons,directions

def main():
    start = time.monotonic()
    inputs,records,result,arrays,groups,comparisons,directions = read_original()
    report = dict(schema='hepta.pred_fresh_r1.saved_only_root_readback.v1',status='passed',
        source_sha256=sha(Path(__file__).read_bytes()),raw_archive_sha256=RAW_SHA,
        raw_archive_bytes=10648243,members=13,verified_member_hashes=12,zip_crc_valid=True,
        finite_saved_array_values=sum(len(v) for v in arrays.values()),record_count=256,
        independent_original_seed_pairs=128,mirrors_add_independent_samples=False,
        exact_aggregation_comparisons=comparisons,pair_delta_direction_counts=directions,
        original_metric_means={k:v['means'] for k,v in result['families'].items()},
        new_actor_imports=0,new_model_calls=0,new_random_trajectories=0,new_HIA_or_native_calls=0,
        production_adoption=False,elapsed_readback_seconds_before_publication=time.monotonic()-start)
    with (ROOT/'ROOT_SAVED_READBACK.json').open('x') as f:
        json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({k:report[k] for k in ('status','verified_member_hashes','finite_saved_array_values',
        'exact_aggregation_comparisons','pair_delta_direction_counts','elapsed_readback_seconds_before_publication')},sort_keys=True))

if __name__ == '__main__': main()
