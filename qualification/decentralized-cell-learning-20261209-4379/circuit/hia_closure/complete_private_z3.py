"""Complete one pinned missing wheel range into a new task-private directory."""
import hashlib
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

ROOT = Path('/home/qian/hepta-circuit-stability-4379076-20261210/z3-private')
OLD = Path('/home/qian/hepta-circuit-stability-0910-20261209-v1')
SHARED = Path('/home/qian/hepta-hia-release-321daf28-6d5c/venv/lib/python3.12/site-packages/z3')
URL = 'https://files.pythonhosted.org/packages/21/c9/bb51a96af0091324c81b803f16c49f719f9f6ea0b0bb52200f5c97ec4892/z3_solver-4.15.4.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl'
WHEEL_SHA = '7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e'
PARTS = [
    ('z3-private-001/z3_solver.whl', 3145728, 'cd46e6cac0e299b561fa1cf7115d34c8bcfc264c8570300816d05be02ce835ad'),
    ('z3-private-002/range_0.part', 6029312, '4621394e9a7766232a03a93245d1a36b9df8ec8aab6c8c811095dc03d40380d6'),
    ('z3-private-002/range_1.part', 6530656, '46239b8fe6cd7720a6051442364caf6673deca9e277a8a6da524a7027f6698d0'),
    ('z3-private-002/range_2.part', 6530656, 'f1b0ab6a239458e798de0558c38fcfa299f480afe7504f20a5d5a6b3e2fa2527'),
    ('z3-private-002/range_3.part', 6530656, 'b7d0178f5ed4e77a60beabeef952624d837d703a66c4bb31942a108e6c3ebab2'),
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    started = time.monotonic()
    require(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'Linux x86-64 required')
    require(len(sys.argv) == 2 and sha(Path(__file__).read_bytes()) == sys.argv[1], 'Frozen source mismatch')
    ROOT.mkdir(parents=True, exist_ok=False)
    before = {p.name: sha(p.read_bytes()) for p in SHARED.glob('*.py')}
    system_before = sha(Path('/lib/x86_64-linux-gnu/libz3.so').read_bytes())
    record = dict(schema='hia-private-z3-recovery-4379076-v1', source_sha256=sys.argv[1], ready=False,
                  model_calls=0, native_calls=0, solver_queries=0, global_changes=0,
                  historical_failed_jobs=['1a25ad4f8da-e37d-22f3c', '1a25ae538a5-e37d-2306f'])
    try:
        parts = []
        for name, size, digest in PARTS:
            raw = (OLD / name).read_bytes()
            require(len(raw) == size and sha(raw) == digest, 'Historical part identity mismatch: ' + name)
            parts.append(raw)
        lo, hi, size = 9175040, 9676383, 29268352
        request = urllib.request.Request(URL, headers={'Range': f'bytes={lo}-{hi}', 'Accept-Encoding': 'identity'})
        received = 0
        with urllib.request.urlopen(request, timeout=25) as response, (ROOT / 'missing_range.part').open('xb') as out:
            require(response.status == 206 and response.geturl() == URL, 'Exact range response required')
            require(response.headers.get('Content-Range') == f'bytes {lo}-{hi}/{size}', 'Range identity mismatch')
            require(response.headers.get('Content-Encoding') in (None, 'identity'), 'Encoded range forbidden')
            require(int(response.headers['Content-Length']) == hi-lo+1, 'Range size mismatch')
            while received < hi-lo+1:
                require(time.monotonic()-started < 180, 'Recovery wall budget exhausted')
                raw = response.read(min(65536, hi-lo+1-received))
                require(bool(raw), 'Short range body')
                out.write(raw)
                received += len(raw)
            require(response.read(1) == b'', 'Range overrun')
            out.flush()
            os.fsync(out.fileno())
        gap = (ROOT / 'missing_range.part').read_bytes()
        require(len(gap) == 501344, 'Missing extent incorrect')
        wheel = parts[0]+parts[1]+gap+b''.join(parts[2:])
        require(len(wheel) == size and sha(wheel) == WHEEL_SHA, 'Full official wheel mismatch')
        write_new(ROOT / 'z3_solver.whl', wheel)
        package = ROOT / 'package'
        members = []
        names = set()
        with zipfile.ZipFile(ROOT / 'z3_solver.whl') as archive:
            infos = archive.infolist()
            require(len(infos) <= 1000 and sum(x.file_size for x in infos) <= 192 << 20, 'Wheel expansion bound')
            for info in infos:
                require(info.filename not in names, 'Duplicate member')
                names.add(info.filename)
                path = PurePosixPath(info.filename)
                require(not path.is_absolute() and '..' not in path.parts and not stat.S_ISLNK(info.external_attr >> 16), 'Unsafe member')
                if info.is_dir():
                    continue
                raw = archive.read(info)
                require(len(raw) == info.file_size, 'Truncated member')
                members.append(dict(path=info.filename, bytes=len(raw), sha256=sha(raw)))
                if path.parts[0] == 'z3':
                    write_new(package / str(path), raw)
        private = {p.name: sha(p.read_bytes()) for p in (package / 'z3').glob('*.py')}
        require(private == before, 'Private Python bindings differ from pinned original')
        sys.path.insert(0, str(package))
        z3 = importlib.import_module('z3')
        require(z3.get_version_string() == '4.15.4', 'Wrong pinned solver version')
        library = Path(z3.z3core._lib._name).resolve(strict=True)
        require(library == (package/'z3/lib/libz3.so').resolve(strict=True), 'Wrong loaded library')
        write_new(ROOT/'WHEEL_MEMBER_MANIFEST.json', (json.dumps(members, indent=2)+'\n').encode())
        record.update(ready=True, new_download_bytes=received, new_download_sha256=sha(gap),
                      wheel_bytes=len(wheel), wheel_sha256=sha(wheel), private_package=str(package),
                      solver_version=z3.get_version_string(), library_sha256=sha(library.read_bytes()))
    except BaseException as exc:
        record['failure'] = dict(type=type(exc).__name__, message=str(exc))
    finally:
        after = {p.name: sha(p.read_bytes()) for p in SHARED.glob('*.py')}
        old_unchanged = all((OLD/n).stat().st_size == size and sha((OLD/n).read_bytes()) == digest for n,size,digest in PARTS)
        record['shared_inputs_unchanged'] = before == after and system_before == sha(Path('/lib/x86_64-linux-gnu/libz3.so').read_bytes())
        record['historical_parts_unchanged'] = old_unchanged
        record['ready'] = record['ready'] and record['shared_inputs_unchanged'] and old_unchanged
        record['wall_seconds'] = time.monotonic()-started
        write_new(ROOT/'PREPARATION_RESULT.json', (json.dumps(record, indent=2)+'\n').encode())
        print(json.dumps(record), flush=True)
    return 0 if record['ready'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
