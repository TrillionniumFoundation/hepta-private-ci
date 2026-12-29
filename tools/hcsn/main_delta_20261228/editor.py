"""Run pinned unmodified editor tests and the two original callers offline, in isolation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from inventory import HEAD, check, identity, read

# Qualification bytes, not workspace Git state, bind what may be copied and run.
PINS = {
    'PRESERVED': '640c3d04fb8a78fdac9f8178d4d7093e0d3030a816bbc0e3141f968daf1d3fa9',
    'SUPERVISED': 'e93050dc6418e7e8cc8c420a2e91f7bf41eea65bd33d5c3636d171e87939f908',
    'TEMPORAL': 'f709bc455e681d39330281a8314edb5c05f714ec9618ab763ed9b18598b2f4de',
}
EDIT = 'sequential_preserved_edit_20261227'
CALLEES = {'SUPERVISED': ('supervised_target_edit_20261227', 12),
           'TEMPORAL': ('temporal_target_edit_20261227', 30)}
INIT = 'import sys, os; sys.path.insert(0, os.getcwd())\n'
RUN = """
import io, json, platform, unittest, test_preserved, numpy, scipy, mpmath
sink = io.StringIO()
suite = unittest.defaultTestLoader.loadTestsFromModule(test_preserved)
result = unittest.TextTestRunner(stream=sink, verbosity=2).run(suite)
print(json.dumps(dict(
    passed=result.wasSuccessful(), tests=result.testsRun, errors=len(result.errors),
    failures=len(result.failures), skipped=len(result.skipped),
    log=sink.getvalue().split('\\n\\n', 1)[0].splitlines(),
    observations=test_preserved.OBSERVATIONS, mpmath=mpmath.__version__,
    environment=dict(python=platform.python_version(), numpy=numpy.__version__,
                     scipy=scipy.__version__)), allow_nan=False))
"""


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'),
                             allow_nan=False).encode('utf8')).hexdigest()


def isolated(directory, program):
    return json.loads(subprocess.check_output(
        [sys.executable, '-B', '-I', '-c', INIT + program], cwd=directory, timeout=180,
        env={v + '_NUM_THREADS': '1' for v in ('OPENBLAS', 'OMP', 'MKL')}))


def rerun(tree, scratch):
    sources, copied, baseline = {}, {}, {}
    for key, expected in PINS.items():
        report = tree/'research/hcsn_rollover_review_20261228'/(key + '_EDITOR_QUALIFICATION_ADMISSION_V2.json')
        check(identity(report)['sha256'] == expected, key + ' reference mismatch')
        baseline[key] = saved = read(report)
        check(saved['passed'] is True and saved['scope']['real_dataset_examples'] == 0, key)
        for filename, h in saved['source_hashes'].items():
            rel = Path('tools/hcsn')/filename
            check(not rel.is_absolute() and '..' not in rel.parts, filename)
            check(h == sources.setdefault(str(rel), h), 'inconsistent source across suites')
    check(len(sources) == 14, 'source count')
    for path, h in sorted(sources.items()):
        dest = scratch/path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((tree/path).read_bytes())
        copied[path] = identity(dest)
        check(copied[path]['sha256'] == h, path)
    folder = scratch/'tools/hcsn'
    unit = isolated(folder/EDIT, RUN)
    upstream = baseline['PRESERVED']
    check((unit['passed'], unit['tests'], unit['failures'], unit['errors'], unit['skipped'])
          == (True, 14, 0, 0, 0), 'unittest')
    check(unit['log'] == upstream['test_log'].split('\n\n', 1)[0].splitlines()
          and len(unit['log']) == len(set(unit['log'])) == 14
          and all(x.endswith(' ... ok') for x in unit['log']), 'test names or outcomes changed')
    unit['observations_match'] = digest(unit['observations']) == digest(upstream['observations'])
    unit['environment_match'] = unit['environment'] == upstream['environment']
    callers = {}
    for key, (dirname, count) in CALLEES.items():
        got = isolated(folder/dirname, 'import json, qualify\nprint(json.dumps(qualify.qualify(), allow_nan=False))')
        source = baseline[key]
        check(got['passed'] is True and got['source_hashes'] == source['source_hashes']
              and got['checks'] == source['checks'] and len(got['checks']) == count
              and all(v is True for v in got['checks'].values()), key + ' checks')
        def core(obj):
            return {k: v for k, v in obj.items() if k not in ('elapsed_seconds', 'recorded_at_utc')}
        callers[key] = dict(checks=got['checks'], work=got['work'], passed=got['passed'],
                            replay_sha256=digest(core(got)), reference_sha256=digest(core(source)),
                            same_except_time=digest(core(got)) == digest(core(source)))
    check(all(identity(scratch/k) == v for k, v in copied.items()), 'source mutation')
    return dict(schema='hcsn.offline_editor_replay.v1', head=HEAD, source_identity=copied,
                reference_sha256=PINS, historical_receipt_base=upstream['base_commit'],
                preserved=unit, callers=callers, no_real_dataset=True, production_receipt=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('tree', type=Path, help='frozen source tree plus upstream qualification files')
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as work:
        row = rerun(args.tree, Path(work))
    print(json.dumps(row, indent=2, sort_keys=True, allow_nan=False))
    check(row['preserved']['observations_match'] and row['preserved']['environment_match']
          and all(v['same_except_time'] for v in row['callers'].values()), 'exact reproduction failed')
