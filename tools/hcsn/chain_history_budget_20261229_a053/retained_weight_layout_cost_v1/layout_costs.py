"""Read-only retained artifact accounting, with no model or network calls."""
import csv, hashlib, io, json, pathlib, zipfile
root = pathlib.Path('/workspace/scratch/a05362eb1284/active_cell_persistent_v1')
out = pathlib.Path('/workspace/scratch/a05362eb1284/cell_weight_layout_cost_v1')
paths = [root/'retained-inputs/native-event-v1/actual/fixture/CURRENT_NUMPY_FIXTURE.npz', root/'actual-v1/edit_adopt_lease/MODEL1.npz']
expected = ['04574b932add5c475461c54cb873df410a9cf73c3c6962adcb1e61ad13601d05', '759766690b83bbfb42032e7a2cb7a406ad1a47ee7eacfa1a455ac80cb2b5b4b2']
raw = [p.read_bytes() for p in paths]
assert [hashlib.sha256(b).hexdigest() for b in raw] == expected
assert [len(b) for b in raw] == [156744, 156744]
arrays = []
for body in raw:
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        assert archive.testzip() is None and len(archive.infolist()) == 22
        assert all(x.compress_type == 0 for x in archive.infolist())
        arrays.append({n: archive.read(n) for n in archive.namelist()})
assert set(arrays[0]) == set(arrays[1])
changed = [n for n in arrays[0] if arrays[0][n] != arrays[1][n]]
assert changed == ['metadata.npy', 'readout.npy']
rows, details = [], []
for kind, pair, sizes in [('raw_npz', [{'model.npz': x} for x in raw], [4096,16384,65536,1048576,4194304]), ('per_npy_file', arrays, [4096,16384,65536])]:
    for size in sizes:
        parts, changed_parts, total, fresh = [], [], 0, 0
        for name in sorted(pair[1]):
            old, new = pair[0][name], pair[1][name]
            assert len(old) == len(new)
            restored = []
            for offset in range(0, len(new), size):
                a, b = old[offset:offset+size], new[offset:offset+size]
                item = {'file': name, 'offset': offset, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(), 'reuse': a == b}
                parts.append(item)
                total += len(b)
                restored.append(a if a == b else b)
                if a != b:
                    fresh += len(b)
                    changed_parts.append(item)
            assert b''.join(restored) == new
        row = {'layout':kind, 'chunk_bytes':size, 'payload_bytes':total, 'chunks':len(parts), 'changed_chunks':len(changed_parts), 'new_payload_bytes':fresh, 'reused_payload_bytes':total-fresh, 'new_payload_over_full_npz':fresh/156744}
        rows.append(row)
        details.append({'summary':row, 'all_parts':parts, 'changed_parts':changed_parts, 'reconstruction_equal':True})
for p, b in zip(paths, raw):
    assert p.read_bytes() == b
result = {'schema':'a053.cell-layout-cost.v1', 'source_library_id':'libfile_fde3_f-bacbce79aaf88191bb225820264f26d0_8da960a3c0b48191a74898256d846263', 'inputs':[{'path':str(p),'bytes':len(b),'sha256':h} for p,b,h in zip(paths,raw,expected)], 'changed_members':changed, 'raw_changed_byte_values':sum(a!=b for a,b in zip(*raw)), 'member_changed_byte_values':{n:sum(a!=b for a,b in zip(arrays[0][n],arrays[1][n])) for n in changed}, 'layouts':details, 'new_model_calls':0, 'network_calls':0, 'numpy_imports':0, 'scope':'Exact retained pair warm-cache payload accounting. 4KiB is internal cache granularity, not BEP52 piece size. No protocol, manifest, wire, durability, authenticity, availability or production throughput qualification.'}
(out/'LAYOUT_COSTS_ACTUAL_V1.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
with (out/'LAYOUT_COSTS_ACTUAL_V1.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
print(json.dumps({'raw_changed_byte_values':result['raw_changed_byte_values'], 'member_changed_byte_values':result['member_changed_byte_values'], 'layouts':rows, 'new_model_calls':0}))
