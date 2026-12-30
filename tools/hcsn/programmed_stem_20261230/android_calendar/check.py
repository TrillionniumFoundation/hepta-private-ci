"""Local JVM checks. The Android process consumes only stdin and needs no Python."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

if __package__:
    from .export import requests, wire, verify, check, SCHEMA, unique
else:
    from export import requests, wire, verify, check, SCHEMA, unique

HERE = Path(__file__).resolve().parent
LAB = HERE.parent / 'calendar_eval' / 'LAB_INPUT.json'
SRC = HERE / 'CalendarTrial.java'
REJECT = dict(schema=SCHEMA, authority='DENY_ALL', executed=False, external_actions=0,
              status='rejected')


def compile_java(classes):
    compiler = ['javac'] if shutil.which('javac') else [
        'java', '-m', 'jdk.compiler/com.sun.tools.javac.Main']
    cmd = compiler + ['-source', '8', '-target', '8', '-encoding', 'UTF-8',
                      '-d', str(classes), str(SRC)]
    subprocess.run(cmd, cwd=classes, timeout=40, check=True)
    main = classes / 'CalendarTrial.class'
    check(list(classes.iterdir()) == [main])
    check(main.read_bytes()[:8] == b'\xca\xfe\xba\xbe\0\0\0\x34')


def check_receipt(rows, receipt):
    def bad(doc):
        try:
            verify(rows, doc)
        except ValueError:
            return
        raise AssertionError('bad receipt accepted')
    original = json.loads(receipt)
    bad(receipt.replace(b'"executed":false', b'"executed":0'))
    bad(receipt.replace(b'"executed":false', b'"executed":false,"executed":false'))
    bad(json.dumps(dict(original, owned_directory_removed=False)).encode())
    bad(json.dumps(dict(original, restored_sha256=original['restored_sha256'][::-1])).encode())
    changed = json.loads(receipt)
    changed['observations'][4]['visible_ids'] = ['A1']
    bad(json.dumps(changed).encode())
    changed = json.loads(receipt)
    changed['observations'][3]['state_sha256'] = original['observations'][0]['state_sha256']
    bad(json.dumps(changed).encode())
    return ['boolean_as_integer', 'duplicate_field', 'cleanup', 'undo_order',
            'query_selection', 'state_digest']


def run():
    rows = requests(LAB)
    packet = wire(rows)
    rejections = []

    def changed(i):
        p = bytearray(packet)
        p[i] ^= 1
        return bytes(p)

    edited = changed(60)
    cases = {
        'empty': b'', 'truncated': packet[:-1], 'trailing': packet+b'\0',
        'magic': changed(0), 'length': changed(7), 'payload': edited,
        'checksum': changed(-1), 'edited_and_rehashed': edited[:-32]+sha256(edited[8:-32]).digest(),
        'oversized_header': packet[:4]+b'\xff'*4+packet[8:],
    }
    with TemporaryDirectory(prefix='calendar-jvm-') as tmp:
        base = Path(tmp).resolve()
        classes, work = base / 'classes', base / 'work'
        classes.mkdir()
        work.mkdir()
        compile_java(classes)

        def invoke(p, *args):
            run = subprocess.run(['java', '-cp', str(classes), 'CalendarTrial', *args],
                                 input=p, cwd=work, stdout=subprocess.PIPE, timeout=15, check=True)
            check(len(run.stdout.splitlines()) == 1)
            return run.stdout

        def rejected(name, p, *args):
            result = json.loads(invoke(p, *args), object_pairs_hook=unique)
            check(json.dumps(result, sort_keys=True) == json.dumps(REJECT, sort_keys=True))
            rejections.append(name)

        receipt = invoke(packet)
        check(not any(work.iterdir()))
        verify(rows, receipt)
        check(receipt == invoke(packet))
        check(not any(work.iterdir()))
        receipt_tests = check_receipt(rows, receipt)
        for name, malformed in cases.items():
            rejected(name, malformed)
            check(not any(work.iterdir()))
        rejected('arguments', packet, 'unexpected')
        check(not any(work.iterdir()))

        # Preexisting entries belong to the caller. A failed mkdir must preserve them.
        reserved = work / 'hca-trial-v1'
        reserved.mkdir()
        sentinel = reserved / 's0.bin'
        sentinel.write_bytes(b'existing test file')
        rejected('occupied_directory', packet)
        check(list(work.iterdir()) == [reserved] and list(reserved.iterdir()) == [sentinel])
        check(sentinel.read_bytes() == b'existing test file')
        sentinel.unlink()
        reserved.rmdir()
        reserved.write_bytes(b'existing path')
        rejected('occupied_file', packet)
        check(list(work.iterdir()) == [reserved] and reserved.read_bytes() == b'existing path')
        reserved.unlink()
        check(not any(work.iterdir()))

    return dict(schema='hepta.calendar.hca1.local.v1', authority='DENY_ALL', executed=False,
                external_actions=0, runtime='local_jvm', class_major_version=52,
                source_sha256={name:sha256((HERE/name).read_bytes()).hexdigest()
                               for name in ('CalendarTrial.java', 'export.py', 'check.py')},
                packet_bytes=len(packet), identical_positive_runs=2,
                java_rejections=rejections, verifier_rejections=receipt_tests,
                verified_empty_workspace=True, receipt=json.loads(receipt))


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, indent=2))
