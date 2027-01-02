# Binary64 output retention guard

`safe_binary_blend.py` selects the farthest feasible stored probability toward a proposal. It preserves at least the exact rational factor `1999/2000` of both the parent's positive scalar and its actual binary64 complement. Selection uses exact integer/rational comparisons and at most 62 bisections; it reads no model or label.

```python
from safe_binary_blend import safe_binary_blend, ratio_audit

parent = 0.4
proposal = 0.8
selected = safe_binary_blend(parent, proposal)
details = ratio_audit(parent, proposal)
assert details['probability_plus'] == selected
```

Inputs must be finite interior Python `float` values. Convert a NumPy scalar explicitly if required. Endpoints, signed zero, NaN, infinities, booleans and implicit conversions are rejected. The mathematical rounding argument assumes standard IEEE binary64 round-to-nearest throughout the call.

For the original common-clipped mathematical `log`/`log1p` loss, the pointwise regression is strictly below `1/1999`. This includes the complement-rounding term, and implies the same bound for any empirical mean of the largest k losses, even when old and new tails contain different samples. Actual NumPy/libm and reduction errors are separate; the frozen task evaluator still determines empirical acceptance. A retention guarantee does not guarantee a positive target-task gain.

The selector uses only the Python standard library. The independent deterministic controls additionally use NumPy and 400-digit Decimal intervals:

```sh
python verify_safe_binary_blend.py freeze --protocol /absolute/new_protocol.json
python verify_safe_binary_blend.py run --protocol /absolute/new_protocol.json --output /absolute/new_result_directory
```

These commands create fresh output paths and refuse overwrite. The recorded original control used 16 fixed input pairs and 174 assertions, with zero model calls, random draws or task labels. Three real complement-rounding counterexamples are preserved in its results. The full proof, finite-grid maximality and scope are in `SAFE_BINARY_BLEND_THEORY_ZH.md`.

This module is an output guard over a two-cell proposal, not a new 25-F32 weight artifact. The original single-model `NoUpdate`, existing gate source and both cell artifacts remain unchanged.
