"""One isolated resource-audited replay of two already frozen solvers."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import resource
import shutil
import subprocess
import sys
import time

source = Path('/workspace/scratch/764c601b28c4/analysis/ndu-retention-edit')
root = Path('/tmp/hepta-ndu-paired-replay-20261204-v1')
assert not root.exists()
root.mkdir(mode=0o700)
(root / 'gradient').mkdir()
paths = ['PLAN.json', 'compile_repair.py', 'gradient/PLAN.json',
         'gradient/run_control.py', 'gradient/gradient_train.py']
sha = lambda data: hashlib.sha256(data).hexdigest()
pins = {p: sha((source / p).read_bytes()) for p in paths}
for p in paths:
    shutil.copyfile(source / p, root / p)
primary = json.loads((root / 'PLAN.json').read_bytes())
gradient = json.loads((root / 'gradient/PLAN.json').read_bytes())
assert pins['PLAN.json'] == gradient['primary_plan_sha256']
assert pins['compile_repair.py'] == primary['script_sha256']
assert pins['gradient/gradient_train.py'] == gradient['algorithm_source_sha256']
original_outputs = {p: sha((source / p).read_bytes()) for p in [
    'output/RESULT.json', 'output/CANDIDATE_APPROVED.json',
    'output/CONSTRAINTS.json.gz', 'gradient/output/result.json',
    'gradient/output/CANDIDATE.json']}
env = os.environ.copy()
thread_keys = ['OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
               'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS']
env.update({name: '1' for name in thread_keys})
core = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {core})
plan = {
    'schema': 'hepta.ndu-two-fixed-solvers-paired-replay.v1',
    'frozen_before_child_launch_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'copied_source_sha256': pins, 'original_output_sha256': original_outputs,
    'runner_sha256': sha(Path(__file__).read_bytes()),
    'constraint_sha256': gradient['constraints_sha256'],
    'cpu_affinity': [core], 'thread_environment': {k: env[k] for k in thread_keys},
    'per_child_cpu_soft_seconds': 12, 'per_child_cpu_hard_seconds': 13,
    'per_child_wall_timeout_seconds': 45, 'native_calls': 0,
    'order': ['lp', 'gradient'], 'runs_per_solver': 1,
    'hyperparameters_unchanged': True,
    'claim': 'one finite feasibility task; different objectives; not generic BP or end-to-end training speed',
}
(root / 'PAIRED_PLAN.json').write_text(json.dumps(plan, indent=2, sort_keys=True) + '\n')
print(json.dumps({'plan': str(root / 'PAIRED_PLAN.json'), 'plan_sha256': sha((root / 'PAIRED_PLAN.json').read_bytes())}), flush=True)
bootstrap = r'''
import sys,os,json,time,platform,hashlib,runpy
from pathlib import Path
start=time.perf_counter();cpu=time.process_time()
script=Path(sys.argv[1]);argv=json.loads(sys.argv[2]);metadata=Path(sys.argv[3])
import numpy,scipy
from threadpoolctl import threadpool_info
before=threadpool_info()
assert len(os.sched_getaffinity(0))==1
assert all(p.get('num_threads')==1 for p in before)
record={'python':sys.version,'numpy':numpy.__version__,'scipy':scipy.__version__,
 'platform':platform.platform(),'cpu_affinity':sorted(os.sched_getaffinity(0)),
 'thread_environment':{k:os.environ[k] for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS']},
 'threadpools_before':before,'script_sha256':hashlib.sha256(script.read_bytes()).hexdigest(),
 'argv':[str(script)]+argv}
metadata.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
sys.argv=[str(script)]+argv
try:
 runpy.run_path(str(script),run_name='__main__')
finally:
 record.update(threadpools_after=threadpool_info(),bootstrap_wall_seconds=time.perf_counter()-start,bootstrap_cpu_seconds=time.process_time()-cpu)
 metadata.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
'''
(root / 'child_bootstrap.py').write_text(bootstrap)
receipts = []
total_cpu = 0.0
for name, script, argv in [
    ('lp', root / 'compile_repair.py', [str(root), pins['PLAN.json']]),
    ('gradient', root / 'gradient/run_control.py', [pins['gradient/PLAN.json']]),
]:
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
    cmd = [sys.executable, str(root / 'child_bootstrap.py'), str(script),
           json.dumps(argv), str(root / (name + '.runtime.json'))]
    with (root / (name + '.stdout.log')).open('w') as out, (root / (name + '.stderr.log')).open('w') as err:
        process = subprocess.run(cmd, cwd=root, env=env, stdout=out, stderr=err,
                                 preexec_fn=limits, timeout=45)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    total_cpu += cpu
    receipt = {'solver': name, 'returncode': process.returncode,
               'outer_wall_seconds': time.perf_counter() - started,
               'outer_child_cpu_seconds': cpu, 'command': cmd}
    receipts.append(receipt)
    (root / 'RUN_RECEIPTS.json').write_text(json.dumps(receipts, indent=2) + '\n')
    print(json.dumps(receipt), flush=True)
    assert process.returncode == 0
    assert total_cpu < 29
    if name == 'lp':
        assert sha((root / 'output/CONSTRAINTS.json.gz').read_bytes()) == gradient['constraints_sha256']
assert all(sha((source / p).read_bytes()) == h for p, h in original_outputs.items())
assert all(sha((source / p).read_bytes()) == h for p, h in pins.items())
assert all(sha(Path(pin['path']).read_bytes()) == pin['sha256'] for pin in primary['inputs'].values())
comparisons = {p: {'original_sha256': original_outputs[p],
                  'replay_sha256': sha((root / p).read_bytes()),
                  'equal': original_outputs[p] == sha((root / p).read_bytes())}
               for p in ['output/CANDIDATE_APPROVED.json', 'output/CONSTRAINTS.json.gz',
                         'gradient/output/CANDIDATE.json']}
lp = json.loads((root / 'output/RESULT.json').read_bytes())
gr = json.loads((root / 'gradient/output/result.json').read_bytes())
result = {'schema': 'hepta.ndu-two-fixed-solvers-paired-replay-result.v1',
          'plan_sha256': sha((root / 'PAIRED_PLAN.json').read_bytes()),
          'outer_measurements': receipts, 'total_child_cpu_seconds': total_cpu,
          'artifact_comparisons': comparisons, 'original_inputs_and_outputs_unchanged': True,
          'lp_solver_seconds': lp['solver_seconds'], 'lp_script_wall_seconds': lp['wall_seconds'],
          'gradient_training_seconds': gr['training_seconds'],
          'gradient_run_function_seconds': gr['total_seconds'],
          'gradient_iterations': gr['iterations'],
          'same_exact_constraints': comparisons['output/CONSTRAINTS.json.gz']['equal'],
          'lp_final_margin_pass': lp['candidate_accepted'],
          'gradient_final_margin_pass': gr['final_delta_constraints_pass'],
          'native_calls': 0, 'objectives_equal': False,
          'preprocessing_imports_candidate_serialization_included_in_outer_wall': True,
          'original_model_training_feature_capture_and_native_validation_in_outer_wall': False,
          'claim': 'single observed paired replay of fixed finite feasibility solvers only'}
(root / 'PAIRED_RESULT.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True), flush=True)
