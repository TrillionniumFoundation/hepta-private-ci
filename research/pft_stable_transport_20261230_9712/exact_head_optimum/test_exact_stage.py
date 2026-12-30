"""Operator-only controls using dummy entries, never scientific inputs."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def main():
    stage = Path(__file__).with_name('run_exact_stage.py')
    controls = []
    started = time.perf_counter()
    work = Path(tempfile.mkdtemp(prefix='exact-head-operator-controls-'))
    cases = ['success', 'deleted_entry', 'wrong_output', 'equals_output',
             'abbreviated_output', 'relative_output']
    for name in cases:
        source, out = work/name/'source', work/name/'out'
        source.mkdir(parents=True)
        entry = source/'run_exact_head_bound.py'
        entry.write_text('from pathlib import Path\nPath(__file__).unlink()\n'
                         if name == 'deleted_entry' else 'print("dummy entry")\n')
        argv = []
        for flag in ['input', 'input-manifest', 'protocol', 'source-manifest']:
            argv.extend(['--'+flag, str(work/flag)])
        argv += ['--protocol-sha256', 'a'*64, '--source-manifest-sha256', 'b'*64,
                 '--out', str(out)]
        if name == 'wrong_output':
            argv[-1] = str(work/'wrong')
        elif name == 'equals_output':
            argv.append('--out='+str(work/'wrong'))
        elif name == 'abbreviated_output':
            argv[-2] = '--ou'
        elif name == 'relative_output':
            argv[-1] = 'relative'
        request = {'source_root': str(source),
                   'entry_sha256': hashlib.sha256(entry.read_bytes()).hexdigest(),
                   'argv': argv, 'out_dir': str(out)}
        result = subprocess.run([sys.executable, '-I', '-B', str(stage)],
                                input=json.dumps(request), text=True, capture_output=True,
                                timeout=10, check=False)
        record = {'case': name, 'operator_exit': result.returncode}
        if name not in {'success', 'deleted_entry'}:
            passed = result.returncode != 0 and not out.exists()
            record['rejected_before_execution'] = passed
        else:
            receipt = json.loads((out/'STAGE_RECEIPT.json').read_text())
            child = json.loads((out/'CHILD_RESOURCE.json').read_text())
            limits = (child['as_limit'] == [536870912]*2
                      and child['file_size_limit'] == [4194304]*2
                      and child['limits_before_scientific_imports'] is True)
            if name == 'success':
                passed = result.returncode == 0 and receipt['successful'] and limits
            else:
                passed = (result.returncode == 1 and not receipt['successful'] and limits
                          and receipt['entry_sha256_after'] is None
                          and 'FileNotFoundError' in receipt['entry_identity_error'])
            record.update(resource_limits_passed=limits,
                          receipt_sha256=hashlib.sha256((out/'STAGE_RECEIPT.json').read_bytes()).hexdigest())
        record['passed'] = passed
        controls.append(record)
    value = {'schema': 'hepta.exact_head.operator_controls.v1',
             'operator_sha256': hashlib.sha256(stage.read_bytes()).hexdigest(),
             'test_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             'cases': controls, 'passed': sum(r['passed'] for r in controls), 'total': len(controls),
             'wall_seconds': time.perf_counter()-started, 'raw_control_directory': str(work),
             'dummy_entry_only': True, 'real_inputs_read': 0, 'solver_runs': 0, 'model_forwards': 0,
             'timeout_behavior': '240-second setting source-reviewed; no deliberate long wait performed.'}
    with Path(sys.argv[1]).open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
    print(json.dumps(value))
    return 0 if value['passed'] == value['total'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
