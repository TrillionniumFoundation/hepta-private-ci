#!/usr/bin/env python3
"""Host-only actual032 adapter compilation and audited singleton OWNER insertion."""
import argparse
import ast
import hashlib
import io
import json
import os
import re
import stat
import struct
import subprocess
import sys
import time
import zipfile
from pathlib import Path, PurePosixPath

P = 'org/trillionnium/hepta/local/'
BASELINE_BYTES = 8368658
BASELINE_SHA256 = '185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378'
ANDROID_BYTES = 27768026
ANDROID_SHA256 = 'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a'
MAIN = P + 'MainActivity.class'
MAIN_SHA256 = '685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16'
CORE_SHA256 = 'a7fc478923d567f8e5eaf5c847567a5760537ac4450ba1a14853c1bc25799bb8'
PRODUCT_NAMES = [
    'HiaScalarInterpreter', 'HiaCompiledScalar', 'HiaRequestIndexPolicy',
    'HiaRuntimeTaskAdmission', 'HiaManualOwnerAdmission',
]
ADDED = {
    P + name + '.class' for name in [
        'HiaScalarInterpreter', 'HiaScalarInterpreter$Program', 'HiaScalarInterpreter$Result',
        'HiaScalarInterpreter$1',
        'HiaCompiledScalar', 'HiaRequestIndexPolicy', 'HiaRuntimeTaskAdmission',
        'HiaRuntimeTaskAdmission$Snapshot', 'HiaRuntimeTaskAdmission$Prepared',
        'HiaRuntimeTaskAdmission$1',
        'HiaManualOwnerAdmission',
    ]
}
EXPORTS = [
    '--add-exports=java.base/jdk.internal.org.objectweb.' + name + '=ALL-UNNAMED'
    for name in ['asm', 'asm.tree', 'asm.util', 'asm.tree.analysis']
]


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def regular_read(path, expected_size=None, expected_hash=None):
    """Read one existing regular file without following a final-component symlink."""
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
             'regular unlinked input required: ' + str(path))
        if expected_size is not None:
            need(before.st_size == expected_size, 'input size differs: ' + str(path))
        with os.fdopen(os.dup(fd), 'rb') as stream:
            raw = stream.read()
        after = os.fstat(fd)
        names = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        need(all(getattr(before, name) == getattr(after, name) for name in names),
             'input changed while reading: ' + str(path))
        need(len(raw) == before.st_size, 'short read: ' + str(path))
        if expected_hash is not None:
            need(digest(raw) == expected_hash, 'input hash differs: ' + str(path))
        return raw
    finally:
        os.close(fd)


def ref(path):
    raw = regular_read(path)
    return {'path': str(path), 'bytes': len(raw), 'sha256': digest(raw)}


def safe_relative(name):
    p = PurePosixPath(name)
    need(bool(name) and not p.is_absolute() and '..' not in p.parts
         and str(p) == name and '\\' not in name, 'unsafe relative path: ' + name)
    return p


def source_snapshot(root, manifest_pin):
    need(re.fullmatch('[0-9a-f]{64}', manifest_pin) is not None, 'manifest SHA256 required')
    manifest_path = root / 'SOURCE-MANIFEST.json'
    manifest_raw = regular_read(manifest_path, expected_hash=manifest_pin)
    manifest = json.loads(manifest_raw)
    need(manifest.get('schema') == 'hepta.hia.owner.host.source-manifest.v1', 'manifest schema')
    expected = {}
    for item in manifest['files']:
        name = item['path']; safe_relative(name)
        need(name != 'SOURCE-MANIFEST.json' and name not in expected, 'duplicate manifest path')
        need(type(item['bytes']) is int and item['bytes'] >= 0, 'manifest byte count')
        need(re.fullmatch('[0-9a-f]{64}', item['sha256']) is not None, 'manifest file SHA256')
        expected[name] = item
    actual = set()
    for path in root.rglob('*'):
        need(not path.is_symlink(), 'source symlink: ' + str(path))
        if path.is_file():
            name = path.relative_to(root).as_posix()
            if name != 'SOURCE-MANIFEST.json':
                actual.add(name)
        else:
            need(path.is_dir(), 'nonregular source path: ' + str(path))
    need(actual == set(expected), 'source file set differs from manifest')
    values = {'SOURCE-MANIFEST.json': manifest_raw}
    for name, item in expected.items():
        values[name] = regular_read(root / name, item['bytes'], item['sha256'])
        if name.endswith('.py'):
            ast.parse(values[name], filename=name)
    helper = values['java/' + P + 'HiaManualOwnerAdmission.java'].decode('utf-8')
    match = re.search(r'private static final String CORE = ("(?:[^"\\]|\\.)*");', helper)
    need(match is not None, 'embedded CORE missing')
    core = json.loads(match.group(1)).encode('utf-8')
    need(len(core) == 495 and digest(core) == CORE_SHA256, 'embedded original CORE differs')
    return values


def zip_contents(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        need(len(names) == len(set(names)), 'duplicate JAR entries')
        for name in names:
            safe_relative(name[:-1] if name.endswith('/') else name)
        return {info.filename: archive.read(info) for info in infos}


def write_new(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-jar', type=Path, required=True)
    parser.add_argument('--android-jar', type=Path, required=True)
    parser.add_argument('--java', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    out = args.out
    report = {
        'schema': 'hepta.hia.owner.actual032.host-build.v1',
        'execution_id': out.name,
        'started_unix_ns': time.time_ns(),
        'source_manifest_sha256': args.manifest_sha256,
        'passed': False,
        'actual032_adapter_compiled': False,
        'actual_main_activity_patched': False,
        'android_execution': False,
        'apk_built': False, 'signed': False, 'installed': False, 'phone_calls': 0,
        'foundation_model_completed': False,
        'requests_available': 1, 'fixed_hia_argument': '0',
        'commands': [],
    }
    created = False
    try:
        need(out.is_absolute() and out == out.resolve(strict=False), 'output must be an absolute canonical path')
        need(not out.exists() and not out.is_symlink(), 'output must be a new isolated directory')
        need(out != source and source not in out.parents and out not in source.parents,
             'output and source directories must be disjoint')
        need(args.java.is_absolute() and os.access(args.java, os.X_OK), 'absolute executable Java required')
        java = args.java.resolve(strict=True)
        report['java_executable'] = ref(java)
        before_source = source_snapshot(source, args.manifest_sha256)
        baseline_raw = regular_read(args.baseline_jar, BASELINE_BYTES, BASELINE_SHA256)
        android_raw = regular_read(args.android_jar, ANDROID_BYTES, ANDROID_SHA256)
        baseline = zip_contents(baseline_raw)
        need(MAIN in baseline and digest(baseline[MAIN]) == MAIN_SHA256, 'actual032 MainActivity identity')
        need(not (ADDED & set(baseline)), 'baseline already contains a new HIA class')
        report['baseline_input'] = {
            'path': str(args.baseline_jar), 'bytes': len(baseline_raw), 'sha256': digest(baseline_raw)}
        report['android_input'] = {
            'path': str(args.android_jar), 'bytes': len(android_raw), 'sha256': digest(android_raw)}
        report['original_main_sha256'] = MAIN_SHA256
        out.mkdir(parents=False, exist_ok=False)
        created = True
        (out / 'commands').mkdir()
        inputs = out / 'inputs'
        inputs.mkdir()
        baseline_copy, android_copy = inputs / 'actual032.jar', inputs / 'android.jar'
        write_new(baseline_copy, baseline_raw)
        write_new(android_copy, android_raw)
        for name, raw in before_source.items():
            write_new(out / 'source-snapshot' / name, raw)
        pinned_source = out / 'source-snapshot'
        product, host, empty = out / 'product-classes', out / 'host-classes', out / 'empty-sourcepath'
        for path in (product, host, empty):
            path.mkdir()

        def run(label, argv):
            number = len(report['commands'])
            prefix = out / 'commands' / ('%02d-%s' % (number, label))
            command = {'label': label, 'argv': [str(arg) for arg in argv],
                       'cwd': str(out), 'timeout_seconds': 180, 'timed_out': False,
                       'started_unix_ns': time.time_ns()}
            env = dict(os.environ)
            # User-defined JVM injection or annotation processors cannot alter the pinned build.
            for key in ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS', 'CLASSPATH'):
                env.pop(key, None)
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            try:
                completed = subprocess.run(command['argv'], cwd=out, env=env,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                           timeout=180, check=False)
                stdout, stderr = completed.stdout, completed.stderr
                command['exit_code'] = completed.returncode
            except subprocess.TimeoutExpired as failure:
                stdout, stderr = failure.stdout or b'', failure.stderr or b''
                command['exit_code'] = None
                command['timed_out'] = True
            command['ended_unix_ns'] = time.time_ns()
            write_new(prefix.with_suffix('.stdout'), stdout)
            write_new(prefix.with_suffix('.stderr'), stderr)
            command['stdout'] = ref(prefix.with_suffix('.stdout'))
            command['stderr'] = ref(prefix.with_suffix('.stderr'))
            write_new(prefix.with_suffix('.json'),
                      (json.dumps(command, indent=2, sort_keys=True) + '\n').encode())
            report['commands'].append(command)
            need(command['exit_code'] == 0 and not command['timed_out'], 'host command failed: ' + label)

        run('java-version', [java, '-version'])
        product_sources = [pinned_source / 'java' / P / (name + '.java') for name in PRODUCT_NAMES]
        run('compile-actual032-adapter', [
            java, '-m', 'jdk.compiler/com.sun.tools.javac.Main',
            '--release', '8', '-encoding', 'UTF-8', '-Xlint:all', '-Werror',
            '-proc:none', '-implicit:none', '-sourcepath', empty,
            '-classpath', str(baseline_copy) + os.pathsep + str(android_copy),
            '-d', product, *product_sources,
        ])
        compiled = {path.relative_to(product).as_posix(): regular_read(path)
                    for path in product.rglob('*.class')}
        need(set(compiled) == ADDED, 'compiled product class closure differs')
        for name, raw in compiled.items():
            need(raw[:4] == b'\xca\xfe\xba\xbe' and struct.unpack('>H', raw[6:8])[0] == 52,
                 'product target is not Java 8: ' + name)
        report['actual032_adapter_compiled'] = True

        run('compile-host-tools', [
            java, *EXPORTS, '-m', 'jdk.compiler/com.sun.tools.javac.Main',
            *EXPORTS, '-encoding', 'UTF-8', '-Xlint:all', '-Werror',
            '-proc:none', '-implicit:none', '-sourcepath', empty,
            '-d', host, pinned_source / 'tools/ApplyHiaManualOwner.java',
            pinned_source / 'tools/VerifyHiaClassFlow.java',
        ])
        before_main = out / 'MainActivity.before.class'
        after_main = out / 'MainActivity.after.class'
        write_new(before_main, baseline[MAIN])
        run('insert-singleton-hia', [
            java, *EXPORTS, '-Xverify:all', '-cp', host, 'ApplyHiaManualOwner',
            before_main, after_main, baseline_copy, android_copy, product,
        ])
        audit_path = out / 'INDEPENDENT-METHOD-AUDIT.json'
        run('audit-original-method-preservation', [
            sys.executable, '-B', pinned_source / 'tools/audit_hia_owner_class.py',
            before_main, after_main, audit_path,
        ])
        audit = json.loads(regular_read(audit_path))
        need(audit.get('passed') is True, 'independent audit not passed')
        report['independent_method_audit'] = audit
        report['independent_method_audit_file'] = ref(audit_path)

        candidate_contents = dict(baseline)
        candidate_contents[MAIN] = regular_read(after_main)
        candidate_contents.update(compiled)
        candidate = out / 'hepta-032-hia-singleton-r5-candidate.jar'
        with zipfile.ZipFile(candidate, mode='x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name in sorted(candidate_contents):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, candidate_contents[name])
        reread = zip_contents(regular_read(candidate))
        need(set(reread) == set(baseline) | ADDED, 'candidate JAR entry set changed')
        need([name for name in baseline if baseline[name] != reread[name]] == [MAIN],
             'an original JAR entry besides MainActivity changed')
        need(all(reread[name] == raw for name, raw in compiled.items()), 'added class bytes changed')
        for path in [after_main] + [product / name for name in sorted(ADDED)]:
            run('dataflow-' + path.stem.replace('$', '_'), [
                java, *EXPORTS, '-Xverify:all', '-cp', host, 'VerifyHiaClassFlow',
                path, candidate, android_copy,
            ])
        need(source_snapshot(source, args.manifest_sha256) == before_source,
             'source files changed during execution')
        need(source_snapshot(pinned_source, args.manifest_sha256) == before_source,
             'source snapshot changed during execution')
        regular_read(args.baseline_jar, BASELINE_BYTES, BASELINE_SHA256)
        regular_read(args.android_jar, ANDROID_BYTES, ANDROID_SHA256)
        regular_read(baseline_copy, BASELINE_BYTES, BASELINE_SHA256)
        regular_read(android_copy, ANDROID_BYTES, ANDROID_SHA256)
        need(ref(java) == report['java_executable'], 'Java executable changed')
        report.update({
            'passed': True, 'actual_main_activity_patched': True,
            'candidate_jar': ref(candidate), 'patched_main': ref(after_main),
            'added_classes': len(ADDED), 'unchanged_original_jar_entries': len(baseline) - 1,
            'original_automatic_start_preserved': True,
            'singleton_owner_budget_selection_unchanged': True,
        })
    except Exception as failure:
        report['error'] = type(failure).__name__ + ': ' + str(failure)
    finally:
        report['ended_unix_ns'] = time.time_ns()
        raw = (json.dumps(report, indent=2, sort_keys=True) + '\n').encode()
        if created:
            write_new(out / 'RESULT.json', raw)
        sys.stdout.write(raw.decode())
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
