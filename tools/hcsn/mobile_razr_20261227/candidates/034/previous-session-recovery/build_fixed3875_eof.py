#!/usr/bin/env python3
"""HOST-only bounded EOF correction build; never calls Android or ADB."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import traceback

ROOT = Path('/home/qq/hepta-razr-7981e29f-recovery-r1/r3/helper-r2')
ORIGINAL = Path('/home/qq/hepta-razr-d1b5e200-r8-dormant3875-r3/build-r1/RESULT.json')
ORIGINAL_SHA = '3ea8a23223c6b6b1c1f67d02cb3bd01cc672f39d8f9448ecfa62874cd02ff714'
DIAGNOSTIC = ROOT.parent.parent / 'dump-diagnostic-r1/actual-r1/DIAGNOSTIC.json'
DIAGNOSTIC_SHA = 'f25a58f57257ce784c8f16c4e2a6ec8b939cf9d4cdc879db43ea4f089f02ae9c'
RAW_SHA = '96d96a0a455fb8196c32fd88384a5221a383132344124a84879d343c9bd99259'


def need(ok, why):
    if not ok:
        raise RuntimeError('DORMANT_EOF_BUILD_' + why)


def ref(path):
    path = Path(path)
    a = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(a.st_mode)
         and a.st_nlink == 1 and a.st_size <= 64 * 1024 * 1024, 'REGULAR_INPUT')
    data = path.read_bytes()
    z = path.lstat()
    need((a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) ==
         (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns), 'UNCHANGED_INPUT')
    return {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def put(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    need(Path(__file__).resolve() == ROOT / 'build_fixed3875_eof.py', 'FIXED_HOST_SOURCE')
    out = ROOT / 'build'
    out.mkdir(mode=0o700)
    result = {'schema': 'hepta.calculator032.dormant3875.eof-host-build.v1', 'passed': False,
              'phone_calls': 0, 'android_execution': False, 'commands': []}
    try:
        need(ref(ORIGINAL)['sha256'] == ORIGINAL_SHA, 'ORIGINAL_BUILD_PIN')
        original = json.loads(ORIGINAL.read_bytes())
        result['original_build'] = ref(ORIGINAL)
        result['tools'] = original['tools']
        for item in original['sources'] + list(original['tools'].values()):
            need(ref(item['path']) == item, 'FROZEN_ORIGINAL_INPUT')
        need(ref(DIAGNOSTIC)['sha256'] == DIAGNOSTIC_SHA, 'ACTUAL_DIAGNOSTIC_PIN')
        diag = json.loads(DIAGNOSTIC.read_bytes())
        need(diag['passed'] is True and diag['full_bytes_captured'] is True
             and diag['binder_descriptor'] == 'android.app.IActivityManager'
             and diag['identity'] == diag['identity_after']
             and diag['identity']['uid'] == 0 and diag['remove_calls'] == diag['claims'] == 0,
             'ACTUAL_READONLY_RAW_RECEIPT')
        raw = base64.b64decode(diag['recents_base64'], validate=True)
        need(len(raw) == 14225 and hashlib.sha256(raw).hexdigest() == RAW_SHA
             and not raw.endswith(b'\n'), 'ACTUAL_BINDER_EOF_FIXTURE')
        put(ROOT / 'actual-binder-recents.txt', raw)
        result['actual_diagnostic'] = ref(DIAGNOSTIC)
        result['fixture'] = ref(ROOT / 'actual-binder-recents.txt')
        sources = [ROOT / name for name in ('FixedRecent3875.java', 'FixedRecent3875Contract.java',
                                           'FixedRecent3875BinderEofTest.java', 'build_fixed3875_eof.py')]
        result['sources'] = [ref(path) for path in sources]
        prior = {Path(x['path']).name: Path(x['path']).read_text() for x in original['sources']
                 if x['path'].endswith('.java')}
        old = ' static final String DEX=DIR+"/probe.dex",CLAIM=DIR+"/REMOVE-ATTEMPT.json";'
        new = ' static final String DEX="/data/local/tmp/hepta-calculator032-dormant3875-7981e29f-r3/probe.dex",CLAIM=DIR+"/REMOVE-ATTEMPT.json";'
        need(prior['FixedRecent3875.java'].count(old) == 1
             and sources[0].read_text() == prior['FixedRecent3875.java'].replace(old, new),
             'ONLY_NEW_DEX_ORIGINAL_CLAIM_AND_READER_UNCHANGED')
        old = '  need(raw!=null&&raw.startsWith("ACTIVITY MANAGER RECENT TASKS (dumpsys activity recents)\\n")\n   &&raw.endsWith("\\n")&&raw.indexOf(\'\\r\')<0&&raw.getBytes(StandardCharsets.UTF_8).length<=262144,"COMPLETE_RECENTS");'
        current = sources[1].read_text()
        original_contract = prior['FixedRecent3875Contract.java']
        before, after = original_contract.split(old)
        need(current.startswith(before) and current.endswith(after)
             and current.count('COMPLETE_RECENTS') == 1, 'ONLY_COMPLETE_RECENTS_PREDICATE_CHANGED')
        result['change_scope'] = 'Binder EOF accepts a complete visible-task closing description and physical display field. All original identities, reader, bounds, once claim and mutation remain unchanged.'
        tools = {name: item['path'] for name, item in original['tools'].items()}
        classes, tests, dex = (out / name for name in ('classes', 'test-classes', 'dex'))
        for path in (classes, tests, dex):
            path.mkdir(mode=0o700)
        def run(label, argv):
            command = [str(x) for x in argv]
            done = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=60)
            put(out / (label + '.stdout'), done.stdout)
            put(out / (label + '.stderr'), done.stderr)
            result['commands'].append({'label': label, 'argv': command, 'exit_code': done.returncode,
                                       'stdout': ref(out / (label + '.stdout')), 'stderr': ref(out / (label + '.stderr'))})
            need(done.returncode == 0, 'COMMAND_' + label)
        run('javac', [tools['javac'], '--release', '8', '-encoding', 'UTF-8', '-Xlint:all', '-Werror',
                      '-classpath', tools['android'], '-d', classes, *sources[:2]])
        run('compile-regression', [tools['javac'], '--release', '8', '-encoding', 'UTF-8', '-Xlint:all', '-Werror',
                                  '-classpath', classes, '-d', tests, sources[2]])
        run('actual-binder-eof-regression', [tools['java'], '-cp', str(classes) + ':' + str(tests),
              'org.trillionnium.hepta.tools.FixedRecent3875BinderEofTest', ROOT / 'actual-binder-recents.txt'])
        test = json.loads((out / 'actual-binder-eof-regression.stdout').read_bytes())
        need(test['passed'] is True and test['positive'] == 2 and test['expected_refusals'] == 2
             and test['phone_calls'] == test['binder_calls'] == 0, 'ACTUAL_REGRESSION')
        result['host_tests'] = test
        closure = sorted(classes.rglob('*.class'))
        need(len(closure) == len(original['class_files']), 'UNCHANGED_CLASS_CLOSURE')
        run('d8', [tools['java'], '-Xmx256m', '-cp', tools['d8'], 'com.android.tools.r8.D8', '--release',
                   '--min-api', '29', '--lib', tools['android'], '--output', dex, *closure])
        data = (dex / 'classes.dex').read_bytes()
        need([x.name for x in dex.iterdir()] == ['classes.dex'] and data[:4] == b'dex\n'
             and len(data) < 131072, 'SINGLE_BOUNDED_DEX')
        put(out / 'probe.dex', data)
        result['artifact'] = ref(out / 'probe.dex')
        result['class_files'] = [ref(path) for path in closure]
        for item in result['sources'] + list(result['tools'].values()) + [result['actual_diagnostic'], result['fixture']]:
            need(ref(item['path']) == item, 'INPUT_UNCHANGED')
        result['passed'] = True
    except BaseException as error:
        result.update(error=type(error).__name__ + ': ' + str(error), traceback=traceback.format_exc())
    finally:
        put(out / 'RESULT.json', (json.dumps(result, sort_keys=True, indent=2) + '\n').encode())
        print(json.dumps({'passed': result['passed'], 'phone_calls': 0, 'result': ref(out / 'RESULT.json'),
                          'artifact': result.get('artifact'), 'error': result.get('error')}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
