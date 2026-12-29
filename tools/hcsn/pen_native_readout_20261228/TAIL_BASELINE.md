# Fixed Pen tail baseline

`tail_baseline.calibrate(logits)` is an offline score comparison for the
ten-column Pen readout. It reads one nonempty matrix with rows in sample
order and columns in the caller's class order. It returns a fresh float64
matrix of the same shape. Pass finite, unmasked NumPy floating-point inputs
of up to eight bytes per element, including native float32 scores. Integer
arrays of up to eight bytes per element must be within ±2^53. Use real
logits in their intended scale. Encoded integers such as fixed-point codes
require separate decoding.

The caller binds the input source and any prior scale. For the comparison
using 65/64, promote the original float32 logits to float64 before multiplying
by 65/64. The function has no built-in temperature. Apply it once, since
repeated calls change the result. The output can be scored separately with
the existing `native_step.residual` on an approved labeled panel.

For each row let b be its third largest value, counting repeated entries.
For each score x return x − min(1, max(0, b − x)). This keeps all entries at
or above b intact, including any ties. No other entry can rise. The entire
set of maximizers and any first-index tie choice are preserved. The cap is
one score unit before rounding. A sufficiently large finite score may round
back to itself. The implementation uses ordinary NumPy float64 operations.

The rule uses neither sample labels nor Cell outputs. It does not train,
load or store a model, select actions, override abstention or authorize
deployment. Top-class preservation does not imply lower log loss. A true
class in the adjusted tail can lose probability. Check each required group
separately with an independently approved evaluation protocol.

Use Python 3.11 or later and NumPy. From this directory run

```sh
python3 -BO -m unittest -v test_tail_baseline
```

From the repository root run

```sh
python3 -BO -m unittest -v tools.hcsn.pen_native_readout_20261228.test_tail_baseline
```

The tests construct all arrays locally and need no fixtures or services.
