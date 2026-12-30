"""One complete synthetic-width construction and pure argument/failure gates."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
import run_joint_stage as operator
import run_joint_scale as runner


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(destination):
    root = Path(__file__).resolve().parent
    work = Path(destination).resolve()
    if work.exists():
        raise ValueError('preserve previous qualification')
    work.mkdir(parents=True)
    data = {'h1': np.eye(768, dtype=np.float64)[:42].reshape(6, 7, 768),
        'base_ln_weight': np.ones(768), 'base_ln_bias': np.zeros(768),
        'base_w1': .01*np.eye(768), 'base_b1': np.zeros(768),
        'a1': np.zeros((2, 768)), 'b1': np.zeros((4, 2)),
        'base_w3': np.zeros(768), 'base_b3': np.zeros(1),
        'a3': np.zeros((1, 768)), 'b3': np.ones((1, 1)),
        'target_slots': np.arange(6, dtype=np.int64)}
    data['base_w3'][4:6] = [.5, -.25]
    data['head'] = data['base_w3'].copy()
    inp, im, protocol, sm = [work/n for n in ['SYNTHETIC_INPUT.npz', 'SYNTHETIC_INPUT_MANIFEST.json',
                                             'SYNTHETIC_PROTOCOL.json', 'SOURCE_MANIFEST.json']]
    np.savez_compressed(inp, **data)
    arrays = {k: {'shape': list(a.shape), 'dtype': str(a.dtype),
                  'sha256': hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()} for k, a in data.items()}
    im.write_text(json.dumps({'arrays': arrays}, indent=2)+'\n')
    p = json.loads((root/'JOINT_SCALE_PROTOCOL.json').read_text())
    p.update(input_sha256=sha(inp), input_manifest_sha256=sha(im), study='SYNTHETIC fixture only; not actual Laya inputs')
    protocol.write_text(json.dumps(p, indent=2)+'\n')
    files = [{'path': a.relative_to(root).as_posix(), 'bytes': a.stat().st_size, 'sha256': sha(a)}
             for a in sorted(root.rglob('*.py')) if '__pycache__' not in a.parts]
    sm.write_text(json.dumps({'schema': 'hepta.synthetic.source_snapshot.v1', 'files': files}, indent=2)+'\n')
    out = work/'construct'
    values = {'--stage': 'construct', '--inputs': str(inp), '--input-manifest': str(im),
              '--protocol': str(protocol), '--source-manifest': str(sm), '--source-root': str(root),
              '--out': str(out), '--protocol-sha256': sha(protocol), '--source-manifest-sha256': sha(sm)}
    argv = [part for pair in values.items() for part in pair]
    payload = {'stage': 'construct', 'source_root': str(root), 'entry_sha256': sha(root/'run_joint_scale.py'),
               'argv': argv, 'out_dir': str(out)}
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    proc = subprocess.run([sys.executable, str(root/'run_joint_stage.py')], input=json.dumps(payload),
                          text=True, capture_output=True, timeout=140, env=env)
    (work/'operator.stdout').write_text(proc.stdout); (work/'operator.stderr').write_text(proc.stderr)
    checks = [{'id': 'bounded_fixture_operator_exit_zero', 'passed': proc.returncode == 0}]
    rp = out/'JOINT_SCALE_CONSTRUCTION_RESULTS.json'
    fit = json.loads(rp.read_text()) if rp.exists() else {}
    checks.append({'id': 'full_fixture_construction_structural_gates', 'passed': fit.get('all_construction_structural_gates_passed') is True})
    rec = fit.get('record', {})
    cp = out/'JOINT_SCALE_CANDIDATE.private.npz'
    if cp.exists():
        with np.load(cp, allow_pickle=False) as z:
            candidate = {k: z[k].copy() for k in z.files}
        old = data['base_w3'].astype(np.float32)
        changed_head = np.any(candidate.get('base_w3_f32', old).view(np.uint32) != old.view(np.uint32))
    else:
        candidate, changed_head = {}, False
    checks.append({'id': 'stored_head_actually_changed', 'passed': bool(changed_head)})
    fields = rec.get('storage_binding', {}).get('fields', {})
    checks.append({'id': 'all_ten_stored_fields_checked', 'passed': len(fields) == 10 and all(x['exact_expected_bytes'] for x in fields.values())})
    checks.append({'id': 'original_sources_unchanged', 'passed': all(sha(root/a['path']) == a['sha256'] for a in files)})
    for label, bad in [('wrong_out', argv.copy()), ('equals_flag', argv.copy()),
                       ('abbreviated_flag', argv.copy()), ('relative_input', argv.copy())]:
        if label == 'wrong_out': bad[bad.index('--out')+1] = str(work/'uncollected')
        elif label == 'equals_flag': bad[0:2] = ['--stage=construct']
        elif label == 'abbreviated_flag': bad[bad.index('--source-root')] = '--source-r'
        else: bad[bad.index('--inputs')+1] = 'relative.npz'
        rejected = False
        try:
            operator.validate_arguments('construct', bad, root, out)
        except ValueError:
            rejected = True
        checks.append({'id': 'reject_'+label, 'passed': rejected})
    failures = []
    clean = runner.preserve_nonfinite_diagnostics({'norm': float('inf'), 'nested': [float('nan'), 1.]}, failures)
    checks.append({'id': 'nonfinite_diagnostics_preserve_failure_paths', 'passed': clean == {'norm': None, 'nested': [None, 1.]} and len(failures) == 2})
    result = {'schema': 'hepta.joint_scale.runner_qualification.v1', 'checks': checks,
              'passed': sum(x['passed'] for x in checks), 'total': len(checks),
              'all_passed': all(x['passed'] for x in checks), 'actual_model_inputs_read': 0,
              'pretrained_model_forwards': 0, 'synthetic_candidates_constructed': 1,
              'source_manifest_sha256': sha(sm), 'fixture_result_sha256': sha(rp) if rp.exists() else None,
              'operator_returncode': proc.returncode}
    (work/'RUNNER_QUALIFICATION.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ['passed', 'total', 'all_passed', 'operator_returncode']}))
    return 0 if result['all_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
