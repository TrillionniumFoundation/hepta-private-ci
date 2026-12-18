"""Read-back checks only: never draw or replace a challenge."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

if not __debug__:
    raise RuntimeError('result verification must not run under Python -O')
base = Path(__file__).resolve().parent
read = lambda p: json.loads(p.read_bytes())
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
manifest = read(base/'SOURCE_MANIFEST.json')
for name, expected in manifest['files'].items():
    assert digest(base/name) == expected
spec = importlib.util.spec_from_file_location('frozen_witness',base/'witness.py')
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
result_dir = base/'results'
before = {p.name:digest(p) for p in result_dir.iterdir() if p.is_file()}
r = read(result_dir/'results.json')
trusted,claim = read(result_dir/'trusted_state.json'),read(result_dir/'honest_claim.json')
sealed,meta = w.prepare(trusted,claim)
assert meta == read(result_dir/'commitment_before_sampling.json') == r['prepared']
v = read(result_dir/'challenges.json')
assert v['commitment_sha256'] == meta['commitment_sha256']
assert w.check_sealed(sealed,meta['commitment_sha256'],v['vectors']) == r['honest']
try:
    w.check_sealed(sealed+b' ',meta['commitment_sha256'],v['vectors'])
    raise AssertionError('changed sealed bytes accepted')
except ValueError as error:
    assert str(error) == 'sealed commitment changed'
commands = [[sys.executable,'-O',str(base/'witness.py'),'--help'],
    [sys.executable,str(base/'witness.py'),'--fast',str(base.parent/'r17_fast'),
     '--norms',str(base.parent/'r17_norm_bridge/results/results.json'),'--output',str(result_dir)]]
expectations = ['must not run under Python -O','create-only output directory']
checks = []
for command,expected in zip(commands,expectations):
    completed = subprocess.run(command,capture_output=True,text=True,check=False)
    assert completed.returncode != 0 and expected in completed.stderr
    checks.append(dict(argv=command,exit_code=completed.returncode,expected_error=expected))
assert before == {p.name:digest(p) for p in result_dir.iterdir() if p.is_file()}
out = dict(passed=True,source_sha256=digest(base/'witness.py'),verifier_sha256=digest(Path(__file__)),
           results_unchanged=True,results_hashes=before,retained_challenge_replay_only=True,
           fresh_random_vectors_drawn=0,sealed_byte_mutation_refused=True,boundary_checks=checks)
with (base/'VERIFICATION.json').open('x') as stream:
    json.dump(out,stream,sort_keys=True,indent=2); stream.write('\n')
print(json.dumps(dict(passed=True,fresh_random_vectors_drawn=0,results_unchanged=True)))
