"""New private Kaggle payload; placeholders are filled only by the packager."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time
import zipfile

EVENT = 'wsp0b80-pocket72-kaggle-private-t4-sixff-v1'
SPEC = __EMBEDDED_SPEC__
FRAMEWORK_B64 = __EMBEDDED_FRAMEWORK_B64__
FRAMEWORK_PIN = __EMBEDDED_FRAMEWORK_PIN__


def require(ok, code):
    if not ok: raise ValueError(code)


def write_once(path, raw, cap):
    require(type(raw) is bytes and len(raw) <= cap, 'BOOTSTRAP_WRITE_CAP')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(parent)
    finally: os.close(parent)


def main():
    started = time.monotonic(); cpu_started = time.process_time()
    os.umask(0o077); sys.dont_write_bytecode = True
    signal.alarm(180)
    output = Path.cwd()
    require(output == Path('/kaggle/working') and output.resolve() == output, 'KAGGLE_OUTPUT_PATH')
    names = []
    with os.scandir(output) as entries:
        for entry in entries:
            require(len(names) < 1, 'INITIAL_OUTPUT_COUNT'); names.append(entry.name)
    require(names == ['hepta-input-attestation.json'], 'EMPTY_NEW_OUTPUT_ROOT')
    require(SPEC['event'] == EVENT, 'BOOTSTRAP_EVENT')
    lock = json.dumps({'event': EVENT, 'framework_archive': FRAMEWORK_PIN,
                      'protocol': SPEC['protocol_pin'], 'one_science_child_max': 1}, sort_keys=True).encode()
    write_once(output / 'KAGGLE_EVENT_LOCK.json', lock, 65536)
    controller_entered = False
    try:
        require(len(FRAMEWORK_B64) <= 384 << 10, 'FRAMEWORK_ENCODED_CAP')
        raw = base64.b64decode(FRAMEWORK_B64, validate=True)
        require(len(raw) == FRAMEWORK_PIN['bytes'] <= 256 << 10
                and hashlib.sha256(raw).hexdigest() == FRAMEWORK_PIN['sha256'], 'FRAMEWORK_ARCHIVE_PIN')
        root = Path('/tmp') / EVENT
        require(Path('/tmp').resolve() == Path('/tmp'), 'PRIVATE_TEMP_ROOT')
        root.mkdir(mode=0o700, exist_ok=False)
        for name in ('framework', 'work', 'inputs'): (root / name).mkdir(mode=0o700)
        framework = root / 'framework'
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            rows = archive.infolist()
            require(len(rows) == len(SPEC['framework_files']) == 7
                    and {r.filename for r in rows} == set(SPEC['framework_files']), 'FRAMEWORK_COMPLETE_AXIS')
            for row in rows:
                wanted = SPEC['framework_files'][row.filename]
                require(Path(row.filename).name == row.filename and row.compress_type == zipfile.ZIP_STORED
                        and stat.S_ISREG(row.external_attr >> 16)
                        and 0 < row.file_size == wanted['bytes'] <= 65536, 'FRAMEWORK_MEMBER_FORMAT')
                body = archive.read(row)
                require(len(body) == wanted['bytes'] and hashlib.sha256(body).hexdigest() == wanted['sha256'],
                        'FRAMEWORK_MEMBER_PIN')
                write_once(framework / row.filename, body, 65536)
        sys.path.insert(0, str(framework))
        from kaggle_controller import main as run_controller
        controller_entered = True
        run_controller(SPEC, started, cpu_started)
    except BaseException as exc:
        # Diagnostic preservation, never a success conversion. A provider kill
        # may still leave no record or only a partial artifact set.
        path = output / 'KAGGLE_BOOTSTRAP_FAILURE.json'
        failure = {'schema': 'hepta-kaggle-sixff-bootstrap-failure-v1', 'event': EVENT,
            'science_qualification_passed': False, 'error_class': type(exc).__name__,
            'code': str(exc)[:512], 'controller_entered': controller_entered,
            'child_execution_when_controller_entered': 'consult retained supervision; not assumed zero',
            'parent_cpu_before_failure_receipt': time.process_time(),
            'wall_before_failure_receipt': time.monotonic() - started}
        if not path.exists(): write_once(path, json.dumps(failure, sort_keys=True).encode(), 65536)
        if not (output / 'KAGGLE_ATTEMPT.json').exists():
            write_once(output / 'KAGGLE_ATTEMPT.json', json.dumps(failure, sort_keys=True).encode(), 65536)
        print(json.dumps({'event': EVENT, 'science_qualification_passed': False,
                          'bootstrap_failure_class': type(exc).__name__}), flush=True)
    # The normal provider artifact manifest remains distinct from scientific
    # qualification; the host validates the complete resource and science chain.


if __name__ == '__main__': main()
