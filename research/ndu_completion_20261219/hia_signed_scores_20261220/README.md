# Signed continuation values at the HIA boundary

Date: 2026-12-20, America/New_York. Source baseline: `c11481263abbf48c01b4b5ae5c928df5b2810f0b`.

This adapter lets the existing HIA selector consume **signed finite binary32
continuation values**. Net NDU values can be negative after charging computation
or latency. The preceding joint-digits integration admits nonnegative actor
probabilities only. Its policy-probability ordering cannot serve as a general
signed continuation-value interface.

The new adapter preserves the numeric order of supplied F32 values exactly,
checks the scalar ABI before entry, and reuses the retained native HIA image.
It does not modify the frozen joint-digits experiment, model, kernel source, or
original evidence.

## Executed result

The seven checks in `test_signed_scores.py` passed on Linux x86_64. They made
**8,921 actual calls** to the retained HIA `choose` export, with **zero
differences** from an independent reference using direct floating-point
comparison of the original scores. Every native call has one preserved input,
reference, and observed-result record in `results/native_cases.jsonl.gz`.

The cases cover negative values, positive values, both signed zeros, smallest
subnormal values, the subnormal/normal transition, maximum finite magnitudes,
adjacent F32 values, ties, every active mask for one to four actions, padding,
zero/exact/maximum-u32 budgets and costs, and 8,192 seeded random cases. Invalid
input checks reject NaNs, infinities, inexact F64-to-F32 conversion, overflow,
underflow to a different value, malformed shapes, invalid masks, noninteger
costs, booleans, and u32 wraparound before a native call. The tests also check
that actor-probability argmax and continuation-Q argmax are distinct policies.

`results/report.json` binds the source, native image and original JSONL bytes by
SHA-256, records environment and counts, and reports all errors/failures. The
compressed case file is a lossless archive of those original JSONL bytes.

```bash
python3 research/ndu_completion_20261219/hia_signed_scores_20261220/test_signed_scores.py \
  --output-dir /tmp/hepta-ndu-signed-scores-fresh
```

The destination must not already exist. The verification needs only Python's
standard library and the existing Linux x86_64 image. No training, network,
cloud allocation or package installation is performed.

## Callable contract

```python
from signed_scores import NativeF32Selector

selector = NativeF32Selector()
action = selector.choose(
    scores=[-0.5, -0.125, -0.25],
    costs=[0, 4, 8],
    budget=8,
    allowed=0b111,
)
assert action == 1
```

Inputs contain one to four values and one cost for each. Values must already
be exactly representable as finite binary32. F32 tensors' Python scalar
`item()` / `tolist()` values satisfy that condition. A caller using F64 must
make its rounding decision explicitly before calling the adapter; `0.1` as an
ordinary Python double is rejected rather than silently changing a near tie.
All supplied scores are checked, including scores of disabled actions.

Budgets and costs are Python integers in `[0, 2**32 - 1]`, without FFI
truncation. The allowed mask may use only the bits corresponding to provided
actions. Padding to four slots is zero-filled and disabled. A cost means an
already-known fee or a conservative reservation whose validity is established
by the caller. The selector returns the feasible maximum, chooses the lowest
index on a numeric tie, and returns `None` when no action is feasible. `None`
does not authorize STOP or output publication. STOP, if available, is an
ordinary action with an independently established value and cost.

## Why the transformation is exact

Let `b(x)` be the unsigned 32-bit IEEE binary32 representation of a finite
value. First identify `-0` and `+0` by replacing either with the positive-zero
bits. Define

\[
R(x)=
\begin{cases}
\operatorname{NOT}_{32} b(x),&x<0,\\
b(x)\mathbin{\operatorname{XOR}}2^{31},&x\geq0.
\end{cases}
\]

**Order preservation.** For every pair of admitted values `x,y`,
`x < y` if and only if `R(x) < R(y)`, and `x == y` if and only if
`R(x) == R(y)` after the signed-zero identification.

Proof: for nonnegative finite binary32 values, exponent and significand bits
increase in numeric order, including the subnormal/normal boundary. Flipping
their zero sign bit adds the same `2**31` to each representation. For negative
finite values, representation order is reversed relative to numeric order;
bitwise complement reverses it back. Every transformed negative value lies
below `2**31`, and every transformed nonnegative value is at least `2**31`.
Canonicalizing the two zeros gives one numeric equality class. These three
cases exhaust the admitted domain. NaN and infinities are excluded before the
transformation. No quantization or real arithmetic is involved in ranking.

**Packing and selection.** For action `i`, send

\[
p_i=(R(Q_i)\ll32)\;\operatorname{OR}\;c_i.
\]

The retained `source.hia` extracts `c_i` from the low 32 bits for the budget
comparison, discards those bits before score comparison, then uses the low
word `4-i` as its tie priority. A legal candidate therefore has comparison
word `(R(Q_i) << 32) | (4-i)`. An illegal candidate has comparison word zero.
Every admitted finite value has a strictly positive rank, so an illegal
candidate cannot beat a legal candidate, including a negative-valued one.
Different ranks differ by at least `2**32`, larger than any priority
difference. Equal ranks choose the smallest index. With no legal candidate,
the existing native sentinel is `4`, which the adapter maps to `None` after
checking feasibility.

It follows that the native result exactly realizes

\[
\arg\max_{i:\;\mathrm{allowed}_i=1,\;c_i\leq B}Q_i
\]

for the supplied F32 values, with the declared tie rule. The rank transform
does not modify values for subtraction, expectation or utility aggregation;
only action ordering uses ranks.

## Relation to control accuracy

Suppose the supplied critic values satisfy
`max_i |Q_hat_i - Q_star_i| <= epsilon` on the same feasible action set. The
selected action has one-step optimal-Q loss at most `2*epsilon`: insert
`Q_hat` on both sides of the maximizing inequality and use the two error
bounds. This adapter adds zero ranking error for admitted F32 values. If an
external F64-to-F32 conversion contributes a maximum error `delta`, the same
argument uses `2*(epsilon + delta)`. This is a conditional bound; the adapter
does not estimate either error or establish that the critic approximates an
optimal continuation value.

The new interface permits signed net utility, risk-adjusted continuation
value, or a genuine Bellman critic to drive the existing finite-action HIA
selector. The caller remains responsible for generating those values from
the current joint content state, applying an admissible information set,
updating budget and time, executing the selected action, and charging actual
cost. Selecting from four supplied values is one control step; it does not
solve a continuous portfolio optimization problem or establish global model
optimality.

## Native boundary and provenance

The retained image is
`../hia_portfolio_kernel_20261220/originals/native_image.elf.bin`, 13,712 bytes,
SHA-256 `31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206`.
Its HIA source and original build/functional evidence remain in that sibling
directory. This work loads and executes that existing image; it does not
claim a newly compiled artifact or a complete compiler proof. The admission,
float-bit conversion, packaging and FFI remain Python. The action comparison
and budget/mask filtering execute in the retained HIA native function.

These results close the signed-score representation gap and verify its
native boundary on the stated target. They do not measure throughput or
generation quality, retrain a critic, deploy an Agentd path, or add HIA tensor,
autograd or accelerator support.
