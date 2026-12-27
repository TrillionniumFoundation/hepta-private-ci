"""Independently qualify the exact Rust modulus table by exhaustive trial division."""
import argparse
from hashlib import sha256
import json
from math import isqrt, prod
from pathlib import Path
import re
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
source = args.source.read_bytes()
table = source.decode().split('= [', 1)[1].split('];', 1)[0]
values = [int(value) for value in re.findall(r'\d+', table)]
start = time.perf_counter()
assert len(values) == 345 and len(set(values)) == 345
assert all(2**30 < value < 2**31 for value in values)
for value in values:
    assert all(value % divisor for divisor in range(2, isqrt(value) + 1))
product = prod(values)
assert product > 2**10325
result = {
    'schema': 'hepta.pft.independent-prime-table-review.v1',
    'source_sha256': sha256(source).hexdigest(),
    'count': len(values),
    'all_distinct': True,
    'all_in_required_range': True,
    'trial_division_verified': True,
    'actual_product_bits': product.bit_length(),
    'conservative_product_bits': 30 * len(values),
    'maximum_error_bound_bits': 10325,
    'seconds': time.perf_counter() - start,
}
args.output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
