#!/usr/bin/env python3
"""Verify this two-class UI overlay in a later actual combined JAR."""
import argparse
import json
import pathlib
import traceback
import zipfile
import build_and_qualify as build


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--jar', required=True)
    parser.add_argument('--jar-sha256', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    jar, out = pathlib.Path(args.jar), pathlib.Path(args.out)
    assert out.parent == build.D and out.name.startswith('qualification-')
    out.mkdir(exist_ok=False)
    result = dict(schema='hepta021.backend-presentation-final-jar.v1', passed=False,
                  phone_operations=0, native_operations=0)
    try:
        assert build.sha(jar.read_bytes()) == args.jar_sha256
        record_path = build.D / 'build-r1/RESULT.json'
        assert build.sha(record_path.read_bytes()) == 'ff26a382c9f12e40d523ca79fb15ca67935ffa26fac4a537b959227a8dcf867e'
        record = json.loads(record_path.read_bytes())
        assert record['passed'] is True
        for value in record['source_files'] + record['shared_inputs']:
            assert build.ref(pathlib.Path(value['path'])) == value
        assert build.ref(build.PARENT) == record['parent_jar']
        classes, tools, tests = (out / n for n in ('actual-classes', 'tool-classes', 'test-classes'))
        for directory in (classes, tools, tests):
            directory.mkdir()
        with zipfile.ZipFile(jar) as archive:
            for value in record['class_delta']:
                body = archive.read(value['path'])
                assert len(body) == value['bytes'] and build.sha(body) == value['after_sha256']
                path = classes / value['path']
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(body)
        original = out / 'MainActivity.original.class'
        with zipfile.ZipFile(build.PARENT) as parent:
            original.write_bytes(parent.read(build.MAIN))
        java = build.R / 'app-candidate013/toolchain/jdk/bin/java'
        javac = java.with_name('javac')
        android = build.R / 'app-candidate013/deps/compiler/android.jar'
        aosp = build.R / 'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar'
        dependencies = [pathlib.Path(v['path']) for v in record['shared_inputs']
                        if '/deps/compiler/' in v['path'] and pathlib.Path(v['path']) != android]
        tool_sources = [build.D / 'tools' / n for n in ('VerifyNpuBusinessBytecode.java',
                        'PatchHcsnBackendPresentation.java', 'BackendPresentationBytecodeRegression.java')]
        result['tools_compile'] = build.run(out, 'tools-javac', [str(javac)] + build.EXPORTS + ['-d', str(tools)] + list(map(str, tool_sources)))
        result['bytecode_test'] = build.run(out, 'bytecode-test', [str(java)] + build.EXPORTS + ['-Xverify:all', '-cp', str(tools),
                        'BackendPresentationBytecodeRegression', str(original), str(classes / build.MAIN), str(classes / build.HELPER)])
        cp = ':'.join(map(str, [android, jar] + dependencies))
        result['test_compile'] = build.run(out, 'test-javac', [str(javac), '--release', '8', '-cp', cp, '-d', str(tests),
                        str(build.D / 'tests/org/trillionnium/hepta/local/BackendPresentationRegression.java')])
        assert build.sha(build.GPU_CONFIG.read_bytes()) == build.GPU_SHA
        assert build.sha(build.NPU_CONFIG.read_bytes()) == build.NPU_SHA
        runtime = ':'.join(map(str, [tests, aosp, jar] + dependencies + [android]))
        result['runtime_test'] = build.run(out, 'runtime-test', [str(java), '-Xverify:all', '-cp', runtime,
                        'org.trillionnium.hepta.local.BackendPresentationRegression', str(jar), str(build.GPU_CONFIG), str(build.NPU_CONFIG)])
        result['bytecode_checks'] = json.loads((out / 'bytecode-test.stdout').read_bytes())
        result['runtime_checks'] = json.loads((out / 'runtime-test.stdout').read_bytes())
        result.update(passed=True, actual_final_jar=build.ref(jar), frozen_component_build=build.ref(record_path),
                      actual_delta_bytes_verified=record['class_delta'])
    except Exception as exc:
        result['error'] = type(exc).__name__ + ': ' + str(exc)
        result['traceback'] = traceback.format_exc()
    build.put(out / 'RESULT.json', result)
    print(json.dumps(dict(passed=result['passed'], result=build.ref(out / 'RESULT.json'))))
    if not result['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
