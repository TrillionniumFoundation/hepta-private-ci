#!/usr/bin/env python3
"""Create a task-private, exact-wheel Z3 environment; no shared changes or proofs."""
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import stat
import sys
import time
import urllib.request
import zipfile

ROOT = Path('/home/qian/hepta-circuit-stability-0910-20261209-v1/z3-private-002')
OLD = Path('/home/qian/hepta-hia-release-321daf28-6d5c/venv/lib/python3.12/site-packages/z3')
URL = 'https://files.pythonhosted.org/packages/21/c9/bb51a96af0091324c81b803f16c49f719f9f6ea0b0bb52200f5c97ec4892/z3_solver-4.15.4.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl'
SHA = '7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e'
SIZE = 29268352
PREFIX = Path('/home/qian/hepta-circuit-stability-0910-20261209-v1/z3-private-001/z3_solver.whl')
PREFIX_BYTES = 3145728
PREFIX_SHA = 'cd46e6cac0e299b561fa1cf7115d34c8bcfc264c8570300816d05be02ce835ad'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def main():
    start = time.monotonic()
    check(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'Exact Linux host')
    check(len(sys.argv) == 2 and digest(Path(__file__).read_bytes()) == sys.argv[1], 'Exact preparation source')
    ROOT.mkdir(parents=True, exist_ok=False)
    check(os.statvfs(ROOT).f_bavail * os.statvfs(ROOT).f_frsize >= 256 << 20, 'Private disk headroom')
    original = {p.name: digest(p.read_bytes()) for p in OLD.glob('*.py')}
    check(original.get('z3core.py') == '801867d32d0eb6525c00a3dfeff2a877590c74fc0cb776d6cde1d4e7b8aa6d7f', 'Original failed Python binding')
    original_system = digest(Path('/lib/x86_64-linux-gnu/libz3.so').read_bytes())
    record = {'schema': 'hia-task-private-z3-preparation-v2', 'source_sha256': sys.argv[1],
              'wheel_url': URL, 'wheel_expected_sha256': SHA, 'wheel_expected_bytes': SIZE,
              'shared_python_before': original, 'shared_system_library_before': original_system,
              'ready': False, 'solver_queries': 0, 'native_candidate_calls': 0, 'model_calls': 0,
              'global_installation_changes': 0, 'automatic_retry': False}
    try:
        wheel = ROOT / 'z3_solver.whl'
        prefix = PREFIX.read_bytes()
        check(len(prefix) == PREFIX_BYTES and digest(prefix) == PREFIX_SHA, 'Exact immutable first timed-out prefix')
        record['original_timeout_job_id'] = '1a25ad4f8da-e37d-22f3c'
        record['prefix_bytes'] = PREFIX_BYTES
        record['prefix_sha256'] = PREFIX_SHA
        record['range_attempts'] = []
        intervals = []
        for i in range(4):
            lo = PREFIX_BYTES + (SIZE - PREFIX_BYTES) * i // 4
            hi = PREFIX_BYTES + (SIZE - PREFIX_BYTES) * (i + 1) // 4 - 1
            intervals.append((i, lo, hi))

        def download(interval):
            i, lo, hi = interval
            path = ROOT / ('range_' + str(i) + '.part')
            row = {'index': i, 'start': lo, 'end': hi, 'expected_bytes': hi-lo+1, 'complete': False}
            count = 0
            try:
                request = urllib.request.Request(URL, headers={'Range': 'bytes='+str(lo)+'-'+str(hi), 'Accept-Encoding':'identity'})
                with urllib.request.urlopen(request, timeout=20) as response, path.open('xb') as out:
                    row['status'] = response.status
                    row['content_range'] = response.headers.get('Content-Range')
                    row['etag'] = response.headers.get('ETag')
                    check(response.status == 206 and response.geturl() == URL, 'Exact range response, no full-body fallback')
                    check(row['content_range'] == 'bytes '+str(lo)+'-'+str(hi)+'/'+str(SIZE), 'Exact range offset/length/total')
                    check(response.headers.get('Content-Encoding') in (None,'identity'), 'Unencoded exact wheel bytes')
                    length = response.headers.get('Content-Length')
                    check(length is None or int(length) == hi-lo+1, 'Exact declared range length')
                    while True:
                        check(time.monotonic()-start < 850, 'Finite shared recovery deadline')
                        part = response.read(65536)
                        if not part:
                            break
                        count += len(part)
                        check(count <= hi-lo+1, 'Range cannot overrun')
                        out.write(part)
                        if count % (1 << 20) == 0:
                            out.flush()
                            os.fsync(out.fileno())
                    out.flush()
                    os.fsync(out.fileno())
                check(count == hi-lo+1 and path.stat().st_size == count, 'Exact range body, no short read')
                row['complete'] = True
            except BaseException as exc:
                row['failure'] = {'type': type(exc).__name__, 'message': str(exc)}
            finally:
                row['received_bytes'] = count
                row['elapsed_seconds'] = time.monotonic()-start
                if path.exists():
                    row['retained_bytes'] = path.stat().st_size
                    row['retained_sha256'] = digest(path.read_bytes())
                write_new(ROOT / ('RANGE_'+str(i)+'_RESULT.json'), (json.dumps(row,indent=2)+'\n').encode())
            return row

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(download, interval) for interval in intervals]
            for future in as_completed(futures):
                record['range_attempts'].append(future.result())
        record['range_attempts'].sort(key=lambda v:v['index'])
        check(len(record['range_attempts']) == 4 and all(v['complete'] for v in record['range_attempts']), 'All four fixed ranges complete')
        check(len(PREFIX.read_bytes()) == PREFIX_BYTES and digest(PREFIX.read_bytes()) == PREFIX_SHA, 'Original timed-out prefix unchanged')
        with wheel.open('xb') as out:
            out.write(prefix)
            for i,lo,hi in intervals:
                part = (ROOT / ('range_'+str(i)+'.part')).read_bytes()
                row = record['range_attempts'][i]
                check(len(part) == hi-lo+1 and digest(part) == row['retained_sha256'], 'Exact ordered range assembly')
                out.write(part)
            out.flush()
            os.fsync(out.fileno())
        raw = wheel.read_bytes()
        record['downloaded_bytes'] = len(raw)
        record['downloaded_sha256'] = digest(raw)
        check(len(raw) == SIZE and digest(raw) == SHA, 'Complete official wheel SHA before extraction')
        members = []
        python_files = {}
        extract = ROOT / 'package'
        extract.mkdir()
        with zipfile.ZipFile(wheel) as z:
            infos = z.infolist()
            check(len(infos) <= 1000 and sum(i.file_size for i in infos) <= 192 << 20, 'Bounded wheel expansion')
            names = set()
            for info in infos:
                check(info.filename not in names, 'No duplicate wheel members')
                names.add(info.filename)
                p = PurePosixPath(info.filename)
                check(not p.is_absolute() and '..' not in p.parts and not stat.S_ISLNK(info.external_attr >> 16), 'Regular relative wheel member')
                if info.is_dir():
                    continue
                value = z.read(info)
                check(len(value) == info.file_size, 'Complete wheel member')
                members.append({'path': info.filename, 'bytes': len(value), 'sha256': digest(value)})
                if p.parts[0] == 'z3':
                    write_new(extract / str(p), value)
                    if len(p.parts) == 2 and p.suffix == '.py':
                        python_files[p.name] = digest(value)
        check(python_files == original, 'Private wheel has exactly the same Python bindings as the original failed installation')
        write_new(ROOT / 'WHEEL_MEMBER_MANIFEST.json', (json.dumps(members, indent=2) + '\n').encode())
        sys.path.insert(0, str(extract))
        z = importlib.import_module('z3')
        check(z.get_version_string() == '4.15.4', 'Exactly the checker-pinned solver version')
        library = Path(z.z3core._lib._name).resolve(strict=True)
        check(library == (extract / 'z3/lib/libz3.so').resolve(strict=True), 'Only the task-private wheel library loaded')
        record['solver_version'] = z.get_version_string()
        record['solver_library'] = {'path': str(library), 'bytes': library.stat().st_size, 'sha256': digest(library.read_bytes())}
        record['private_python_identity_matches_original'] = True
        record['ready'] = True
    except BaseException as exc:
        record['failure'] = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        after = {p.name: digest(p.read_bytes()) for p in OLD.glob('*.py')}
        system_after = digest(Path('/lib/x86_64-linux-gnu/libz3.so').read_bytes())
        record['shared_python_after'] = after
        record['shared_system_library_after'] = system_after
        record['shared_inputs_unchanged'] = after == original and system_after == original_system
        record['prefix_unchanged'] = PREFIX.stat().st_size == PREFIX_BYTES and digest(PREFIX.read_bytes()) == PREFIX_SHA
        record['ready'] = record['ready'] and record['shared_inputs_unchanged'] and record['prefix_unchanged']
        record['elapsed_seconds'] = time.monotonic() - start
        write_new(ROOT / 'PREPARATION_RESULT.json', (json.dumps(record, indent=2) + '\n').encode())
        print(json.dumps(record), flush=True)
    return 0 if record['ready'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
