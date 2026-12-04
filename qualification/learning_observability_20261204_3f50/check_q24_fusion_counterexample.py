"""Check that preserving each Cell truncation is necessary during fusion."""

import hashlib
import importlib.util
import json
from pathlib import Path


root = Path(__file__).resolve().parent
reference = root.parent / 'hia_cell_q24_bridge_20261204_3f50/q24_split_reference.py'
assert hashlib.sha256(reference.read_bytes()).hexdigest() == 'de712cbfcd534f2959528568a9e7e18f0f4e4df25b94e3964b8aa0c0434d4fbf'
spec = importlib.util.spec_from_file_location('retained_q24_reference', reference)
q24 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q24)

feature = 1
first_weight = q24.Q // 2
second_weight = 2 * q24.Q
intermediate = q24.affine_reference([feature], [first_weight], 0)
staged = q24.affine_reference([intermediate], [second_weight], 0)
combined_weight = q24.trunc_div(first_weight * second_weight, q24.Q)
fused = q24.affine_reference([feature], [combined_weight], 0)
assert all(abs(value) <= q24.LIMIT for value in (feature, first_weight, second_weight, combined_weight, intermediate, staged, fused))
assert (intermediate, staged, fused) == (0, 0, 1)
result = {
    'schema': 'q24-two-cell-fusion-counterexample-v1',
    'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'retained_reference_sha256': hashlib.sha256(reference.read_bytes()).hexdigest(),
    'feature_q24': feature, 'first_weight_q24': first_weight,
    'second_weight_q24': second_weight, 'combined_weight_q24': combined_weight,
    'original_intermediate_q24': intermediate, 'original_composition_q24': staged,
    'naive_fused_q24': fused, 'all_operands_and_outputs_within_original_range': True,
    'conclusion': 'A fused kernel may preserve both original truncations; algebraically merging weights alone does not preserve Cell outputs.',
    'native_hia_or_rust_execution': False, 'performance_measurement': False,
}
with (root / 'FUSION_COUNTEREXAMPLE.json').open('x', encoding='utf-8') as output:
    output.write(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
