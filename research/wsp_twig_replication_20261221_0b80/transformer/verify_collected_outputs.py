"""Byte-only verification: no upstream imports, compilation, model or forward."""
import base64
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
EXPECTED_SHA = '66713ace823d7f6b126443160e5d1ec6f3893c57bd93a3f1bbc372e628b95926'
EXPECTED_SIZE = 805969
EXPECTED_FINAL = '196c9b6c4e598830d889d2c12190a4a888a1595d33facb027d00ba02210b69ea'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write_new(path, raw):
    with path.open('xb') as stream:
        stream.write(raw)

def main():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    chunks, cursor, version = [], 0, None
    for path in sorted((ROOT/'archive_transfer').glob('CHUNK_*.json')):
        row = json.loads(path.read_bytes())
        raw = base64.b64decode(row['data_base64'], validate=True)
        assert row['offset'] == cursor and row['size'] == EXPECTED_SIZE
        assert sha(raw) == row['chunk_sha256'] and len(raw) <= 65536
        assert row['next_offset'] == cursor + len(raw)
        version = version or row['version']
        assert row['version'] == version
        cursor += len(raw)
        assert row['eof'] == (cursor == EXPECTED_SIZE)
        chunks.append(raw)
    assert len(chunks) == 13 and cursor == EXPECTED_SIZE
    raw = b''.join(chunks)
    assert sha(raw) == EXPECTED_SHA
    target = ROOT/'TWIG_TRANSFORMER_REBUILD_OUTPUTS.zip'
    write_new(target, raw)
    out = ROOT/'outputs'
    out.mkdir()
    expected = {'BOOTSTRAP_RECEIPT.json','CANDIDATE_IDENTITIES.json','FINAL_WEIGHTS_SPARSE.json',
                'INPUT_MANIFEST.json','PHYSICAL_CALLS.jsonl','PROTOCOL.json','RESULT.json',
                'UPSTREAM_STDOUT.txt','OUTPUT_MANIFEST.json'}
    with zipfile.ZipFile(target) as archive:
        info = archive.infolist()
        assert len(info) == 9 and {i.filename for i in info} == expected
        assert all(i.compress_type == zipfile.ZIP_STORED and i.file_size <= 2 << 20 for i in info)
        logical = sum(i.file_size for i in info)
        assert logical <= 1536 << 10 and logical + len(raw) <= 3 << 20
        for name in sorted(expected):
            write_new(out/name, archive.read(name))
    manifest = json.loads((out/'OUTPUT_MANIFEST.json').read_bytes())
    assert {x['path'] for x in manifest['files']} == expected - {'OUTPUT_MANIFEST.json'}
    for item in manifest['files']:
        body = (out/item['path']).read_bytes()
        assert len(body) == item['bytes'] and sha(body) == item['sha256']
    for name in ['INPUT_MANIFEST.json','PROTOCOL.json']:
        assert (out/name).read_bytes() == (ROOT/name).read_bytes()
    result = json.loads((out/'RESULT.json').read_bytes())
    assert result['status'] == 'ALL_51_PUBLISHED_IDENTITIES_REBUILT'
    assert result['counts'] == dict(zero_bank_initializations=1,compile_edit_entered=46,compile_edit_returned=46,
        plan_entered=92,plan_returned=92,initial_plan_returned=46,replay_plan_returned=46,
        apply_entered=46,apply_returned=46,upstream_bank_calls=143,published_identity_checks=51,edits=46,keeps=5)
    assert all(result[k] == 0 for k in ['scientific_forward_calls','games','optimizer_steps','gradient_steps','author_model_calls'])
    logs_raw = (out/'PHYSICAL_CALLS.jsonl').read_bytes()
    logs = [json.loads(line) for line in logs_raw.splitlines()]
    assert sha(logs_raw) == result['physical_call_log']['sha256']
    assert len(logs) == result['physical_call_log']['events'] <= 1024
    assert all(item['sequence'] == i for i,item in enumerate(logs))
    frequencies = Counter(x['kind'] for x in logs)
    assert frequencies['plan_entered'] == frequencies['plan_returned'] == 92
    assert frequencies['apply_entered'] == frequencies['apply_returned'] == 46
    assert frequencies['published_identity'] == 51
    candidates = json.loads((out/'CANDIDATE_IDENTITIES.json').read_bytes())['records']
    golden = (ROOT.parent/'source/reproducibility/twigformer/trajectory.txt').read_text().splitlines()
    assert len(candidates) == len(golden) == 51
    for candidate,line in zip(candidates,golden):
        turn,action,digest = line.split()
        assert candidate == dict(turn=int(turn),action=action,sha256=digest,actual_sha256=digest,equal=True)
    sparse = json.loads((out/'FINAL_WEIGHTS_SPARSE.json').read_bytes())
    assert sparse['schema'] == 'hepta.twig.lossless-sparse-f32.v1'
    arrays = sparse['arrays']
    assert len(arrays) == len({x['name'] for x in arrays}) == 26
    tensors, total, nonzero, negative = {}, 0, 0, 0
    for entry in arrays:
        n = entry['words']
        assert n == math.prod(entry['shape']) and 0 < n <= 1479938
        indices = list(struct.iter_unpack('<I',base64.b64decode(entry['indices_u32le_base64'],validate=True)))
        values = list(struct.iter_unpack('<I',base64.b64decode(entry['values_u32le_base64'],validate=True)))
        mask = base64.b64decode(entry['negative_zero_little_bit_order_base64'],validate=True)
        assert len(indices) == len(values) == entry['numeric_nonzero'] and len(mask) == (n+7)//8
        if n % 8:
            assert mask[-1] >> (n % 8) == 0
        words, zero_count = bytearray(4*n), 0
        for j,byte in enumerate(mask):
            if byte:
                for bit in range(8):
                    if byte & (1 << bit):
                        index = 8*j+bit
                        assert index < n
                        struct.pack_into('<I',words,4*index,0x80000000)
                        zero_count += 1
        assert zero_count == entry['negative_zero']
        previous = -1
        for (index,),(value,) in zip(indices,values):
            assert previous < index < n and value & 0x7fffffff
            assert value & 0x7f800000 != 0x7f800000
            assert not mask[index//8] & (1 << (index % 8))
            struct.pack_into('<I',words,4*index,value)
            previous = index
        assert sha(words) == entry['original_words_sha256'] == entry['decoded_words_sha256']
        tensors[entry['name']] = dict(shape=entry['shape'],dtype='f32',data=base64.b64encode(words).decode())
        total += n
        nonzero += len(indices)
        negative += zero_count
    assert (total,nonzero,negative) == (1479938,38011,sparse['negative_zero'])
    document = dict(format='wsp.packed_tensor.v1',graph=dict(kind='opaque',label='Go transformer v1'),tensors=tensors)
    canonical = json.dumps(document,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    assert sha(canonical) == EXPECTED_FINAL == sparse['artifact_sha256']
    totals = {}
    for phase in ['initial','apply_replay']:
        rows = [r for r in logs if r['kind']=='plan_returned' and r['phase']==phase]
        assert len(rows)==46
        totals[phase] = {key:sum(row['resources'][key] for row in rows) for key in ['statements','loop_iterations','operations']}
        totals[phase]['rounded_values'] = sum(row['rounded_values'] for row in rows)
    report = dict(schema='hepta.twig.collected-artifact-independent-check.v1',status='PASS',
        archive_bytes=len(raw),archive_sha256=sha(raw),chunks=len(chunks),version=version,
        members=9,logical_output_bytes=logical,physical_output_bytes=logical+len(raw),
        all_member_bytes_verified=True,all51_published_identities_verified=True,
        final_stdlib_reconstructed_artifact_sha256=sha(canonical),array_count=26,
        parameter_words=total,numeric_nonzero=nonzero,negative_zero=negative,
        physical_call_event_counts=dict(frequencies),compiler_resource_counts=totals,
        new_compiler_calls=0,new_upstream_artifact_calls=0,new_forward_calls=0,new_model_calls=0,
        cpu_seconds_before_report=(time.process_time_ns()-cpu)/1e9,
        wall_seconds_before_report=(time.monotonic_ns()-start)/1e9,
        max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write_new(ROOT/'COLLECTED_ARTIFACT_INDEPENDENT_CHECK.json',(json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps(report,sort_keys=True))

if __name__=='__main__':
    main()
