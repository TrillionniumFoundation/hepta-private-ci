"""Archive only already completed files; no scientific module is imported."""
from pathlib import Path
import base64
import hashlib
import json
import os
import resource
import stat
import sys
import time
import zipfile


def main():
    c0, t0 = time.process_time(), time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    x = json.load(sys.stdin)
    archive = Path(x['archive'])
    total = 0
    entries = []
    names = set()

    def read(path, expected=None):
        p = Path(path)
        st = p.lstat()
        assert stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= (4 << 20)
        b = p.read_bytes()
        assert (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) == (
            p.stat().st_dev, p.stat().st_ino, p.stat().st_size, p.stat().st_mtime_ns)
        if expected is not None:
            assert len(b) == expected['bytes'] and hashlib.sha256(b).hexdigest() == expected['sha256']
        return b

    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        def put(name, b, source):
            nonlocal total
            assert name not in names and not name.startswith('/') and '..' not in Path(name).parts
            assert time.monotonic()-t0 < 40 and time.process_time()-c0 < 18
            assert total+len(b) <= (12 << 20)
            names.add(name); total += len(b)
            z.writestr(name, b, compress_type=zipfile.ZIP_STORED if name.endswith('.gz') else zipfile.ZIP_DEFLATED)
            entries.append(dict(name=name, source=source, bytes=len(b), sha256=hashlib.sha256(b).hexdigest()))

        for event in x['events']:
            root = Path(event['root'])
            protocol = read(root/event['protocol_name'], event['protocol_pin'])
            spec = json.loads(protocol)
            put(event['label']+'/'+event['protocol_name'], protocol, str(root/event['protocol_name']))
            for name, pin in spec['sources'].items():
                put(event['label']+'/source/'+name, read(root/name, pin), str(root/name))
            for row in event.get('extra_sources', []):
                put(event['label']+'/source/'+row['name'], read(root/row['name'], row), str(root/row['name']))
            out = root/event['output_directory']
            manifest_raw = read(out/'OUTPUT_MANIFEST.json', event['manifest_pin'])
            manifest = json.loads(manifest_raw)
            put(event['label']+'/output/OUTPUT_MANIFEST.json', manifest_raw, str(out/'OUTPUT_MANIFEST.json'))
            for row in manifest:
                name = row['name']
                assert Path(name).name == name
                put(event['label']+'/output/'+name, read(out/name, row), str(out/name))
            for name in event.get('locks', []):
                put(event['label']+'/'+name, read(root/name), str(root/name))
        for row in x['receipts']:
            b = base64.b64decode(row['base64'], validate=True)
            assert len(b) == row['bytes'] and hashlib.sha256(b).hexdigest() == row['sha256']
            put('operator_receipts/'+row['name'], b, 'retained local original H request/response')
        payload = dict(schema='hepta.retained-output-archive.v1', full_files=entries,
                       scientific_modules_imported=0, new_Actor=0, new_DP=0,
                       original_input_references='Original private own-law inputs stay under the pinned reward177 input manifest; no input is regenerated.',
                       library_status='Quota blocked; archive stays private on ROG and is not published to GitHub.')
        z.writestr('BUNDLE_MANIFEST.json', json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2)+'\n')
    os.chmod(archive, 0o600)
    with archive.open('rb') as f:
        os.fsync(f.fileno())
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist()) == len(entries)+1 and z.testzip() is None
        for row in entries:
            b = z.read(row['name'])
            assert len(b) == row['bytes'] and hashlib.sha256(b).hexdigest() == row['sha256']
    b = archive.read_bytes()
    receipt = dict(complete=True, path=str(archive), bytes=len(b), sha256=hashlib.sha256(b).hexdigest(),
                   members=len(entries)+1, raw_file_bytes=total, every_member_full_readback=True,
                   CPU_after_readback=time.process_time()-c0, wall_after_readback=time.monotonic()-t0,
                   new_science=0, library_upload_attempted=False, private_state_outputs_in_Git=False)
    p = archive.with_suffix('.receipt.json')
    with p.open('x') as f:
        json.dump(receipt, f, sort_keys=True, indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
    print(json.dumps(receipt, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
