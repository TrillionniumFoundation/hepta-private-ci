"""AST/literal-only review; does not import or execute any candidate."""
import ast
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path('/workspace/scratch/282018167c22/omni_nf4_compatibility_independent_static_review_20261221')
SRC = Path('/workspace/scratch/282018167c22/hepta-private-ci/research/ndu_completion_20261219/omni_nf4_compatibility_20261221')
EXPECTED = {
 'probe.py': '90f532154cf4de784b090b282f5c1eb44939ce321c703cef90031e403b98fc19',
 'colab_nf4_compat.py': '3a17fd3f62dfb0da1d9442b0d6d0e88e5687ded6e5c43f62f25d5aa990dc0686',
 'WHEELS.json': '770c2e05b7d8b2872752e3c9383a24411fc1af0026962ac09d04c2a27d66d73b',
 'PROTOCOL_ZH.md': '5921bdd1c3a76429b1076209b9a9b0c08eaa59d9961e05ff8f8ee281af57c6b0'
}
def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
def write_json(path, obj):
    with path.open('x', encoding='utf-8') as f:
        json.dump(obj,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')
before = {n:(SRC/n).read_bytes() for n in EXPECTED}
assert all(identity(before[n])['sha256']==h for n,h in EXPECTED.items())
trees = {n:ast.parse(b.decode(),filename=n) for n,b in before.items() if n.endswith('.py')}
parent = trees['colab_nf4_compat.py']
assign = {t.id:node.value for node in parent.body if isinstance(node,ast.Assign)
          for t in node.targets if isinstance(t,ast.Name)}
child = ast.literal_eval(assign['CHILD'])
assert child.encode()==before['probe.py']
wheel_call = assign['WHEELS']
assert isinstance(wheel_call,ast.Call) and len(wheel_call.args)==1
assert isinstance(wheel_call.func,ast.Attribute) and wheel_call.func.attr=='loads'
assert isinstance(wheel_call.func.value,ast.Name) and wheel_call.func.value.id=='json'
embedded_wheels = json.loads(ast.literal_eval(wheel_call.args[0]))
wheels = json.loads(before['WHEELS.json'])
assert embedded_wheels == wheels and len(wheels)==5
assert {w['name']:w['version'] for w in wheels} == {
 'transformers':'4.51.3','bitsandbytes':'0.51.0','accelerate':'1.6.0',
 'huggingface-hub':'0.30.2','tokenizers':'0.21.4'
}
snap = ROOT/'candidate_v2'
snap.mkdir()
for name, raw in before.items():
    with (snap/name).open('xb') as f:
        f.write(raw)
after = {n:(SRC/n).read_bytes() for n in EXPECTED}
assert before==after
assert all((snap/n).read_bytes()==raw for n,raw in before.items())
audit = dict(
 schema='hepta.omni.nf4-compatibility.independent-static-review.v1',
 completed_utc=datetime.now(timezone.utc).isoformat(),
 static_checks_passed=True,
 conclusion='No remaining definite error found in the reviewed revised source; runtime compatibility is not established.',
 source_before={n:identity(b) for n,b in before.items()},
 source_after={n:identity(b) for n,b in after.items()},
 ast_files=sorted(trees), embedded_child_exact_bytes=True,
 embedded_wheels_exact_object=True, wheel_count=5,
 wheel_total_declared_bytes=sum(w['size'] for w in wheels),
 root_source_modified=False, candidate_imported=False,
 package_installed=False, probe_run=False, cuda_run=False,
 model_or_checkpoint_loaded=False,
 original_findings=[
  dict(id='shape-broadcast',original='Shape fields were only reported and allclose can broadcast.',
       revision='Dense/reference and NF4/dequantized/reference shapes checked before differences.',closed_in_static_source=True),
  dict(id='failure-collection',original='Failed installation could leave requested probe artifacts absent.',
       revision='Finally creates explicit not_started/missing_after_attempt placeholders and hashes available logs.',closed_in_static_source=True),
  dict(id='nf4-device-dtype',original='NF4 dtype and device were not enforced before comparison.',
       revision='F16 output and cuda:0 output, packed weight and dequantized weight required.',closed_in_static_source=True)
 ],
 scope=[
  'Two complete Python sources, fixed wheel list, protocol; v1 defects and snapshots retained.',
  'Static control-flow review and stdlib AST/literal/hash checks only.',
  'No import or execution of candidate, dependencies, model, native kernel, sampler or training.',
  'Direct subprocess.run waits are distinct from provider terminal and resource release.',
  'Only the five replacement packages are pinned; base dependency metadata is observation, not a full environment lock.',
  'Failure artifact retention still depends on filesystem availability and reaching finally; no hard-kill or disk-failure completeness claim.'
 ])
write_json(ROOT/'AUDIT.json',audit)
print(json.dumps(dict(static_checks_passed=True,source_count=len(before),ast_files=len(trees),
                     child_exact=True,wheels_exact=True,source_unchanged=True)))
