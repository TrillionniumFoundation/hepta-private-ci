"""Post-run exact nearest-even checks of all actually rounded parameter words."""
import hashlib
import importlib.util
import json
import resource
import signal
import struct
import sys
import time
from pathlib import Path

START, CPU = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 ** 2, 128 * 1024 ** 2))
signal.alarm(10)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / 'actual' / 'outputs'
source = (HERE / 'exact_f32_round.py').read_bytes()
assert len(source) == 4070 and hashlib.sha256(source).hexdigest() == '23de74156d2d1d4fe3f0c892b2620cdcdc1e42e78fb17870289acb457bf9d8bd'
spec = importlib.util.spec_from_file_location('exact_neighbor_checker', HERE / 'exact_f32_round.py')
checker = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(checker)
raw = (ROOT / 'RESULT.json').read_bytes()
assert len(raw) == 37494 and hashlib.sha256(raw).hexdigest() == '2db28d0aac187ac8c723d13b9e58d0fbdc4ec6cca8daace906c44aac08e9b554'
result = json.loads(raw)

def read(entry):
    raw = (ROOT / entry['file']).read_bytes()
    assert len(raw) == entry['bytes'] and hashlib.sha256(raw).hexdigest() == entry['sha256']
    return raw

old = struct.unpack('<4324Q', read(result['checkpoints']['target012_original_f64']['network_f64']))
support = tuple(range(4128, 4272)) + (4320, 4321, 4322)
assert len(support) == 147
cases, checked = {}, 0
for name, active in (
    ('target012_q147_RN32_read_f64', support),
    ('target012_network4324_RN32_read_f64', tuple(range(4324))),
):
    model = result['checkpoints'][name]
    new = struct.unpack('<4324Q', read(model['network_f64']))
    single = struct.unpack('<4324I', read(model['network_f32_projection']))
    for i in active:
        assert checker.verify_nearest_even(old[i], single[i])
        assert checker.lift_f32_word_to_f64(single[i]) == new[i]
        checked += 1
    protected = set(range(4324)) - set(active)
    assert all(old[i] == new[i] for i in protected)
    cases[name] = {'independent_integer_nearest_even_checks': len(active),
        'exact_lift_matches_actual_saved_F64_words': True,
        'protected_parameter_words_identical': len(protected),
        'changed_parameter_words': sum(x != y for x, y in zip(old, new))}
assert checked == 4471
receipt = {'schema': 'postrun-actual-storage-integer-neighbor-verification-v1',
    'performed_after_original_model_experiment': True,
    'original_result': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
    'checker': {'bytes': len(source), 'sha256': hashlib.sha256(source).hexdigest()},
    'all_4471_actual_stored_words_are_nearest_even': True,
    'cases': cases, 'new_quantizer_calls': 0, 'new_model_calls': 0,
    'candidate_values_changed': 0, 'arbitrary_runtime_fenv_equivalence_claimed': False,
    'scope': 'Exact integer adjacent-grid checks of the saved two endpoints, not a new candidate or a new Actor run.',
    'python': sys.version, 'CPU_seconds': time.process_time()-CPU,
    'wall_seconds': time.monotonic()-START}
with (HERE / 'RESULT.json').open('x') as f:
    f.write(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
print(json.dumps(receipt, sort_keys=True))
