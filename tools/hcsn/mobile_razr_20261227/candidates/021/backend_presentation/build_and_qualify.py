#!/usr/bin/env python3
"""Create one presentation-only overlay over the immutable installed-020 JAR."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import traceback
import zipfile

R = pathlib.Path('/home/qq/hepta-razr-final-e20-20261229')
D = pathlib.Path(__file__).resolve().parent
PARENT = R / 'combined020-r1/build-r1/combined-app.jar'
PARENT_SHA = 'e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731'
MAIN = 'org/trillionnium/hepta/local/MainActivity.class'
MAIN_SHA = '262a860a27c63bbf3d7f5e9ad0ab035aa05615968c2865bb29d4d3da1f97cfc6'
HELPER = 'org/trillionnium/hepta/local/HcsnBackendPresentation.class'
INPUTS = R / 'npu020-business-candidate-r1/build-r4/RESULT.json'
INPUTS_SHA = 'bd9fe44f53e35ac49bf34fd62ea5aa312b9a47433025822ee0e80c76dad7fcc5'
CONFIG_DIR = R / 'controller568766020-r1/controller/source/sessions/npu-notes020-a1'
GPU_CONFIG = CONFIG_DIR / 'entry-1798689958919180333-tap/before-tap-runtime-config.json'
NPU_CONFIG = CONFIG_DIR / 'entry-1798689966625832499-capture/after-capture-runtime-config.json'
GPU_SHA = '57e92118b1b55d8d35067a71588ed207d855edabff7003fb16f5ba79aa9ad7ea'
NPU_SHA = '6ad6b35e32a88a9b7f3d5916e24a5df0738edc19b22b2eb0130c6738d0ccf91c'
EXPORTS = ['--add-exports', 'java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED',
           '--add-exports', 'java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ref(path):
    data = path.read_bytes()
    return dict(path=str(path), bytes=len(data), sha256=sha(data))


def put(path, value):
    with path.open('x') as out:
        json.dump(value, out, ensure_ascii=False, indent=2, sort_keys=True)
        out.write('\n')
    return ref(path)


def run(output, name, argv):
    put(output / (name + '.ARGV.json'), argv)
    with (output / (name + '.stdout')).open('xb') as stdout, (output / (name + '.stderr')).open('xb') as stderr:
        completed = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, check=False)
    record = dict(argv=argv, returncode=completed.returncode, stdout=ref(output / (name + '.stdout')),
                  stderr=ref(output / (name + '.stderr')))
    assert completed.returncode == 0, (name, record)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = pathlib.Path(args.out)
    assert out.parent == D and out.name.startswith('build-r'), 'isolated create-only build output required'
    out.mkdir(exist_ok=False)
    result = dict(schema='hepta021.backend-presentation-candidate.v1', passed=False,
                  phone_operations=0, native_operations=0, signed=False, installed=False)
    try:
        assert sha(PARENT.read_bytes()) == PARENT_SHA
        assert sha(INPUTS.read_bytes()) == INPUTS_SHA
        inputs = json.loads(INPUTS.read_bytes())['shared_inputs']
        for item in inputs:
            assert ref(pathlib.Path(item['path'])) == item
        java = R / 'app-candidate013/toolchain/jdk/bin/java'
        javac = java.with_name('javac')
        android = R / 'app-candidate013/deps/compiler/android.jar'
        aosp = R / 'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar'
        dependencies = [pathlib.Path(x['path']) for x in inputs
                        if '/deps/compiler/' in x['path'] and pathlib.Path(x['path']) != android]
        assert all(p.parent == android.parent and p.name != 'json-20240303.jar' for p in dependencies)
        classes, tools, tests = (out / n for n in ('classes', 'tool-classes', 'test-classes'))
        for path in (classes, tools, tests):
            path.mkdir()
        helper_source = D / 'source/src/org/trillionnium/hepta/local/HcsnBackendPresentation.java'
        cp = ':'.join(map(str, [android, PARENT] + dependencies))
        result['compile'] = run(out, 'helper-javac', [str(javac), '--release', '8', '-cp', cp,
                              '-d', str(classes), str(helper_source)])
        tool_sources = [D / 'tools' / x for x in ('VerifyNpuBusinessBytecode.java',
                        'PatchHcsnBackendPresentation.java', 'BackendPresentationBytecodeRegression.java')]
        assert sha(tool_sources[0].read_bytes()) == '50985fe1e9e1d44d6024b6350bd9796b4cf283cf040dd19244b96d1d3350f048'
        result['tools_compile'] = run(out, 'tools-javac', [str(javac)] + EXPORTS + ['-d', str(tools)] + list(map(str, tool_sources)))
        with zipfile.ZipFile(PARENT) as archive:
            original = archive.read(MAIN)
            assert sha(original) == MAIN_SHA and HELPER not in archive.namelist()
        original_path = out / 'MainActivity.original.class'
        original_path.write_bytes(original)
        changed_path = classes / MAIN
        assert changed_path.parent.is_dir()
        result['transform'] = run(out, 'transform', [str(java)] + EXPORTS + ['-Xverify:all', '-cp', str(tools),
                                  'PatchHcsnBackendPresentation', str(original_path), MAIN_SHA, str(changed_path)])
        overlay = {MAIN: changed_path.read_bytes(), HELPER: (classes / HELPER).read_bytes()}
        assert {p.relative_to(classes).as_posix() for p in classes.rglob('*.class')} == set(overlay)
        jar = out / 'compiled-app.jar'
        with zipfile.ZipFile(PARENT) as parent, zipfile.ZipFile(jar, 'x') as child:
            for entry in parent.infolist():
                child.writestr(entry, overlay.get(entry.filename, parent.read(entry.filename)))
            entry = zipfile.ZipInfo(HELPER, (2026, 12, 30, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            child.writestr(entry, overlay[HELPER])
        with zipfile.ZipFile(PARENT) as parent, zipfile.ZipFile(jar) as child:
            assert len(set(child.namelist())) == len(child.namelist())
            assert set(child.namelist()) == set(parent.namelist()) | {HELPER}
            differences = [name for name in parent.namelist() if parent.read(name) != child.read(name)]
            assert differences == [MAIN], differences
        result['bytecode_test'] = run(out, 'bytecode-test', [str(java)] + EXPORTS + ['-Xverify:all', '-cp', str(tools),
                                      'BackendPresentationBytecodeRegression', str(original_path), str(changed_path), str(classes / HELPER)])
        test_source = D / 'tests/org/trillionnium/hepta/local/BackendPresentationRegression.java'
        testcp = ':'.join(map(str, [android, jar] + dependencies))
        result['test_compile'] = run(out, 'tests-javac', [str(javac), '--release', '8', '-cp', testcp,
                                   '-d', str(tests), str(test_source)])
        assert sha(GPU_CONFIG.read_bytes()) == GPU_SHA and sha(NPU_CONFIG.read_bytes()) == NPU_SHA
        runtime = ':'.join(map(str, [tests, aosp, jar] + dependencies + [android]))
        result['runtime_test'] = run(out, 'actual-config-runtime-test', [str(java), '-Xverify:all', '-cp', runtime,
                                      'org.trillionnium.hepta.local.BackendPresentationRegression', str(jar), str(GPU_CONFIG), str(NPU_CONFIG)])
        overlay_path = out / 'class-overlay.zip'
        with zipfile.ZipFile(overlay_path, 'x', compression=zipfile.ZIP_DEFLATED) as z:
            for name, data in sorted(overlay.items()):
                z.writestr(name, data)
        result.update(passed=True, parent_jar=ref(PARENT), compiled_jar=ref(jar), class_overlay=ref(overlay_path),
                      all_other_jar_entries_identical=True, shared_inputs=inputs,
                      actual_gpu_config=ref(GPU_CONFIG), actual_npu_config=ref(NPU_CONFIG),
                      source_files=[ref(p) for p in [helper_source] + tool_sources + [test_source, pathlib.Path(__file__)]],
                      class_delta=[dict(path=name, before_sha256=MAIN_SHA if name == MAIN else None,
                                        after_sha256=sha(data), bytes=len(data)) for name, data in sorted(overlay.items())])
    except Exception as exc:
        result['error'] = type(exc).__name__ + ': ' + str(exc)
        result['traceback'] = traceback.format_exc()
    put(out / 'RESULT.json', result)
    print(json.dumps(dict(passed=result['passed'], result=ref(out / 'RESULT.json')), ensure_ascii=False))
    if not result['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
