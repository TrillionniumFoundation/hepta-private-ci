"""Independent stdlib-only full transport/archive/parameter-word verification."""
import array
import ast
import base64
import gzip
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import stat
import struct
import sys
import zipfile

ROOT = Path('/tmp/hepta-checkpoint-export-29c21622-v2')
OUT = Path(__file__).resolve().parent / 'root_modal4_checkpoint_export_actual_v2'
SIZE = 7555399
VERSION = '66306:33183739:7555399:1798371340578766898:1798371340578766898'
GZ_SHA = '8414272f6834fb6b3e549fcc2f0c7e4c6ee65de0b195e6c40714fe9613ac41af'
ZIP_PIN = {'bytes':16544849,'sha256':'562be4437d2a7459cd51b827daaf43cea5b46ca24c441ffeff0afb258f592235'}
MF_PIN = {'bytes':6107,'sha256':'79597567c9443dd8f4359f0490b87df9a5d4dc53d6f879f542c2651cff350b81'}

def pin(data):
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def write_same(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, str(path)
    else:
        with path.open('xb') as f:
            f.write(data)

def save(path, value):
    write_same(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode())

def npy_words(raw):
    assert raw[:6] == b'\x93NUMPY'
    version = tuple(raw[6:8])
    if version == (1,0):
        count = struct.unpack('<H', raw[8:10])[0]; pos = 10
    else:
        assert version in ((2,0),(3,0))
        count = struct.unpack('<I', raw[8:12])[0]; pos = 12
    assert count <= 65536
    header = ast.literal_eval(raw[pos:pos+count].decode('utf-8' if version == (3,0) else 'latin1'))
    assert set(header) == {'descr','fortran_order','shape'}
    assert header['descr'] == '<f8' and header['fortran_order'] is False
    assert all(type(n) is int and n >= 0 for n in header['shape'])
    words = raw[pos+count:]
    assert len(words) == math.prod(header['shape'])*8
    values = array.array('d', words)
    if sys.byteorder != 'little': values.byteswap()
    assert all(math.isfinite(v) for v in values)
    return header, words, values

def main():
    normal_originals = {}
    for name in ('STATUS.latest.tool.json','LOGS.latest.tool.json'):
        raw = (OUT/name).read_bytes(); outer = json.loads(raw)
        assert not outer.get('isError',False)
        normal_originals[name] = {'outer':pin(raw),'value':json.loads(outer['content'][0]['text'])}
    status = normal_originals['STATUS.latest.tool.json']['value']
    logs = normal_originals['LOGS.latest.tool.json']['value']
    assert status['job_id'] == logs['job_id'] == '1a2b742e59a-d253-3d4b6'
    assert status['state'] == 'succeeded' and status['exit_code'] == 0 and not status['timed_out'] and not status['cancelled']
    assert status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
    for stream, size in (('stdout',70),('stderr',0)):
        x = logs[stream]
        assert status['log_bytes'][stream] == {'seen':size,'stored':size}
        assert status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None
        assert x['offset'] == 0 and x['next_offset'] == x['size'] == size and x['eof']
        assert len(bytes.fromhex(x['bytes_hex'])) == size
    assert json.loads(bytes.fromhex(logs['stdout']['bytes_hex'])) == {'error':None,'new_model_native_solver_targets':0,'passed':True}
    chunk_rows = []; pieces = []; errors = []
    for offset in range(0,SIZE,65536):
        prefix = ROOT/'chunks'/f'{offset:010d}'
        data = prefix.with_suffix('.bin').read_bytes()
        assert len(data) == min(65536,SIZE-offset)
        originals = []; matched = 0
        for p in sorted(prefix.parent.glob(prefix.name+'*.tool.json')):
            raw = p.read_bytes(); outer = json.loads(raw)
            originals.append({'path':str(p),**pin(raw)})
            if outer.get('isError',False):
                errors.append({'offset':offset,'original':originals[-1],'error':outer});continue
            x = json.loads(outer['content'][0]['text'])
            assert x['version'] == VERSION and x['size'] == SIZE and x['offset'] == offset
            assert x['path'].endswith('/root_checkpoint_transport_source_v1/EXPORT.original.zip.gz')
            assert x['next_offset'] == offset+len(data) and x['eof'] is (offset+len(data)==SIZE)
            assert x['chunk_sha256'] == pin(data)['sha256']
            assert base64.b64decode(x['data_base64'],validate=True) == data
            matched += 1
        assert matched >= 1
        chunk_rows.append({'offset':offset,**pin(data),'successful_originals':matched,'originals':originals})
        pieces.append(data)
    compressed = b''.join(pieces)
    assert pin(compressed) == {'bytes':SIZE,'sha256':GZ_SHA}
    write_same(ROOT/'EXPORT.original.zip.gz',compressed)
    raw_zip = gzip.decompress(compressed);assert pin(raw_zip) == ZIP_PIN
    write_same(ROOT/'EXPORT.original.zip',raw_zip)
    members = {}; expanded = ROOT/'expanded'
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as z:
        infos = z.infolist();assert len(infos) == 39
        names = [x.filename for x in infos];assert len(names) == len(set(names))
        mf_raw = z.read('FILE_MANIFEST.json');assert pin(mf_raw) == MF_PIN
        mf = json.loads(mf_raw);assert set(mf) == {'files','inventory_errors'} and mf['inventory_errors'] == []
        expected = dict(mf['files'], **{'FILE_MANIFEST.json':MF_PIN})
        assert set(names) == set(expected)
        for item in infos:
            rel = PurePosixPath(item.filename)
            assert not rel.is_absolute() and '..' not in rel.parts and str(rel) == item.filename and '\\' not in item.filename
            assert not item.is_dir() and not item.flag_bits & 1 and item.compress_type == zipfile.ZIP_STORED
            assert stat.S_IFMT(item.external_attr >> 16) in (0,stat.S_IFREG)
            assert item.file_size == expected[item.filename]['bytes']
            data = z.read(item);assert pin(data) == expected[item.filename]
            write_same(expanded/item.filename,data);members[item.filename] = pin(data)
    assert sum(p['bytes'] for p in members.values()) == 16538951
    assert set(p.relative_to(expanded).as_posix() for p in expanded.rglob('*') if p.is_file()) == set(members)
    for name in ('CHECKPOINT_WORDS.json','MODEL_FREEZE.proposed.json','EXPORT_RESULT.json','PROCESS.json'):
        assert (expanded/name).read_bytes() == (OUT/'export_originals'/name).read_bytes()
    freeze = json.loads((expanded/'MODEL_FREEZE.proposed.json').read_bytes())
    canonical = json.dumps(freeze['value'],sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
    assert hashlib.sha256(canonical).hexdigest() == freeze['identity'] == 'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9'
    checkpoint = json.loads((expanded/'CHECKPOINT_WORDS.json').read_bytes())
    assert checkpoint == freeze['value']['checkpoint']
    npz_raw = (expanded/'CHECKPOINT_WORDS.npz').read_bytes()
    assert pin(npz_raw) == {k:checkpoint[k] for k in ('bytes','sha256')}
    arrays = {}; rows = {}; deltas = {}
    with zipfile.ZipFile(io.BytesIO(npz_raw)) as z:
        assert len(z.infolist()) == 58 and set(z.namelist()) == {k+'.npy' for k in checkpoint['arrays']}
        for name, expected in checkpoint['arrays'].items():
            header, words, values = npy_words(z.read(name+'.npy'))
            assert header['descr'] == expected['dtype'] and list(header['shape']) == expected['shape']
            assert pin(words) == expected['raw_words']
            rows[name] = {'dtype':header['descr'],'shape':list(header['shape']),'raw_words':pin(words),'finite':True}
            arrays[name] = (words,values)
    suffixes = sorted(k.split('__',1)[1] for k in arrays if k.startswith('baseline__'))
    assert len(suffixes) == 11
    for phase in ('shared','direct'):
        deltas[phase] = {}
        for suffix in suffixes:
            old, a = arrays['baseline__'+suffix];new,b = arrays[phase+'__'+suffix]
            assert len(old) == len(new)
            differences = [y-x for x,y in zip(a,b)]
            deltas[phase][suffix] = {'elements':len(a),'changed_words':sum(x!=y for x,y in zip(array.array('Q',old),array.array('Q',new))),
                'max_abs_update':max(map(abs,differences),default=0.0),'l2_update':math.sqrt(math.fsum(v*v for v in differences)),
                'baseline_raw':pin(old),'phase_raw':pin(new)}
    report = {'schema':'ndu.modal4.checkpoint-export.local-complete-review.v1','passed':True,
        'new_generation_training_encoder_target_calls':0,'compressed':pin(compressed),'archive':pin(raw_zip),
        'archive_members':members,'archive_manifest':MF_PIN,'all39_members_full_SHA_EOF_CRC':True,
        'model_freeze_identity':freeze['identity'],'checkpoint_npz':pin(npz_raw),'arrays':rows,
        'all58_array_words_and_finiteness_checked':True,'phase_parameter_deltas_from_baseline':deltas,
        'arms':freeze['value']['arms'],'download_successful_chunks':len(chunk_rows),'download_errors_retained':len(errors),
        'original_ROG_paths_rewritten':False,'owner_reconstruction_or_model_forward_executed':False,
        'normal_export_job':status['job_id'],'normal_exit0_complete70_0_and_durable':True,
        'normal_originals':{k:v['outer'] for k,v in normal_originals.items()}}
    save(OUT/'CHUNK_READBACK_INDEX.json',{'chunks':chunk_rows,'errors':errors,'full_originals_root':str(ROOT/'chunks')})
    save(OUT/'ROOT_FULL_ARCHIVE_REVIEW.json',report)
    print(json.dumps({'passed':True,'chunks':len(chunk_rows),'historical_read_errors':len(errors),'members':len(members),'arrays':len(rows),'freeze':freeze['identity'],
        'phase_changes':{p:{k:v['changed_words'] for k,v in d.items()} for p,d in deltas.items()},'report':pin((OUT/'ROOT_FULL_ARCHIVE_REVIEW.json').read_bytes())}))

if __name__ == '__main__':
    main()
