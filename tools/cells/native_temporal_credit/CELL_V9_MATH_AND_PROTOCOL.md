# Cell v9: independent mathematical specification and checks

Date: 2026-12-27. This directory was authored from the mathematical and wire
specifications without reading the native HIA generator. Its Python programs
are independent test/reference code, not a production numerical provider.
Native execution must be verified separately by the integration owner.

## 1. Minimal model and scope

Let `b=(b0,b1)` be two learned parameters and `B=diag(b)`. The vector input is
`u=(u0,u1)`. Thus the notation `B u` and the derivative `diag(u)` are consistent.

\[
x_t=A x_{t-1}+\operatorname{diag}(u_t)b,\quad
A=\begin{pmatrix}1/2&1/8\\-1/8&1/2\end{pmatrix},\quad
y_t=(1,-1)x_t.
\]

The two off-diagonal coefficients make this more than two independent scalar
updates. Every call holds `b` fixed. Its exact real sensitivity is

\[
E_t=\frac{\partial x_t}{\partial b}
    =A E_{t-1}+\operatorname{diag}(u_t),\quad
h_t=(1,-1)E_t.
\]

For fixed externally supplied targets `d_t`, the batch objective and gradient
are

\[
F(b)=\frac1{2n}\sum_t(y_t-d_t)^2,\qquad
\nabla F(b)=\frac1n\sum_t(y_t-d_t)h_t^\mathsf T.
\]

One update occurs after all rows. Changing `b` inside the call would invalidate
this exact batch-gradient interpretation. The rounded integer program is
piecewise constant as a function of real parameters: its eligibility values
approximate the derivative of the **real relaxation**, not a derivative of
the rounding operation.

This is a controlled native numerical-path experiment. It does not establish
language understanding, a foundation model, complete HCSN dynamics or RSI.
There is no autonomous first-passage/spiking mechanism in this linear cell.

## 2. Wire protocol and operation order

All words are signed little-endian i64. `S=65536`, representing Q16 values.
The exact input length is `8*(6+4*n)` bytes, maximum 4144 bytes.

Header: `[version=1,n,mode,eta,b0,b1]`; then `n` rows of
`[u0,u1,target,reset]`.

- `1 <= n <= 128`; `0 <= mode <= 4`; `0 <= eta <= S/4`.
- `b0,b1,u0,u1` are in `[-S,S]`; `target` is in `[-8*S,8*S]`.
- `reset` is exactly zero or one.
- A malformed header, row, byte length or output length other than 112 must
  trap before modifying any output byte.

Define `tz(a/d)` as signed division toward zero, with positive denominator.
Define `qmul(a,b)=tz(a*b/S)`. Every product in each state/trace dot product is
truncated separately before addition. This is not a fused dot product and is
not arithmetic right shift for negative values.

At each row:

1. If `reset=1`, clear state and sensitivity.
2. Compute both new state entries from the same old state.
3. Compute all new sensitivity entries from the same old sensitivity.
4. Use the updated state and sensitivity to compute prediction error and
   gradient contribution.
5. Accumulate loss and gradient; keep the input parameters unchanged.

After all rows, take the toward-zero arithmetic mean. In modes 1 and 2,
`g_j=tz(sum(qmul(error,h_j))/n)`. In mode 4, first compute those two means,
then replace each with `tz((g0+g1)/2)`. Mode 3 uses `tz(sum(error)/n)` for both
parameters and skips traces; mode 0 sets both gradients to zero and skips
traces. Loss is `tz(sum(tz(qmul(error,error)/2))/n)` in every mode.

The update is `newb_j=clamp(b_j-qmul(eta,g_j),-S,S)`.

Exactly 112 output bytes contain 14 words:

`[x0,x1,E00,E01,E10,E11,g0,g1,lossmean,b0,b1,newb0,newb1,n]`.

| Mode | Forward matrix | Sensitivity matrix | Applied update |
|---|---|---|---|
| 0 frozen | Full A | Skipped, zero | None |
| 1 vector | Full A | Full A | Two independent gradient components |
| 2 diagonal trace | Full A | diag(A) | Approximate two-component credit |
| 3 raw error broadcast | Full A | Skipped, zero | Same raw residual mean |
| 4 common direction | Full A | Full A | Projection of batch gradient onto the common direction |

Mode 4 is the stronger broadcast control. Mode 3 is a negative control, not
the sole basis for a claim about vector credit.

## 3. Reset and parameter lifetime

An exogenous fixed reset `x <- 0` is independent of parameters. Its correct
sensitivity reset is consequently `E <- 0`. The row reset does not erase
accumulated batch gradients/loss, the observation count, or learned weights.

Every native call starts with zero state and sensitivity. The caller commits
the returned weights only after it accepts the whole result, and feeds those
weights into the next call. The experiment treats that as the update boundary.
This protocol does not itself prove persistent transaction or crash-recovery
semantics; those belong to the enclosing runtime.

Clearing only `E` while preserving a parameter-dependent `x` is a deliberate
gradient truncation and must not be described as the exact derivative above.
Conversely, keeping old `E` after setting `x=0` is incorrect for this reset.
For a future reset map `x^+=r(x^-,b)`, the sensitivity rule is
`E^+=D_x r E^- + D_b r`. A factory reset of learned weights is a separate
operation; episode reset must never silently perform it.

## 4. Stability and signed-i64 range

The induced infinity norm of A is `rho=5/8<1`. Under the full legal input
range, zero starts and the stated resets imply

\[
\|x_t\|_\infty\le\frac{1}{1-5/8}=8/3,\qquad
\max_{ij}|E_{ij,t}|\le8/3.
\]

The same magnitude bounds hold for the discrete recurrence because toward-zero
rounding does not increase the absolute value of an individual product. In
mode 2 the corresponding trace bound is 2. Hence

\[
|y_t|\le16/3,\quad |e_t|\le40/3,\quad |h_{j,t}|\le16/3.
\]

The largest possible raw product is bounded by
`(40/3)^2*S^2 < 2^40`; raw gradient products are below `2^39`. The maximum
128-row sums of Q16 gradient or loss values are each below `2^30`. Parameter
update products are below `2^37`. These bounds fit signed i64 with a wide margin.
They require header validation before loop setup and validation of each row
before that row's arithmetic. The HIA implementation may compute a valid
prefix before rejecting a later invalid row. All output stores are deferred
until the entire call has passed. This is an output-atomicity guarantee, not
a promise that a rejected request consumes no computation. The independent
Python oracle validates all rows eagerly; that scheduling difference does not
affect accepted outputs or the unchanged-output rejection requirement.

The temporal system is contractive for fixed b. This says nothing by itself
about semantic capability or whether an arbitrary proposed update is useful.

## 5. Quantization bounds

Write `q=1/S`. Compare a legal integer call to the exact Fraction recurrence
with the same initial parameters, inputs, targets and reset points.

Each state row has at most three rounded products. Each full sensitivity
entry has at most two. Geometric accumulation gives

\[
\|\widehat x_t-x_t\|_\infty\le8q,\qquad
\max_{ij}|\widehat E_{ij,t}-E_{ij,t}|\le16q/3.
\]

Thus `|delta y|<=16q` and `|delta h_j|<=32q/3`. These bounds also cover the
smaller diagonal-trace rounding error when compared to its own real surrogate.

For mode 1, including product rounding and final mean rounding, each gradient
component differs from its exact-real counterpart by at most

\[
\epsilon_g=
\frac{2066}{9}q+\frac{512}{3}q^2.
\]

Mode 4 adds at most `q` for its extra common-direction average. Mode 3 has
gradient error at most `17q`; mode 0 has no gradient error.

The reported mean-loss discrepancy is at most

\[
\epsilon_L=\frac{646}{3}q+128q^2.
\]

This includes two levels of loss quantization. The nested positive operation
`tz(qmul(error,error)/2)` is exactly a single floor of squared error divided
by `2*S`, so its real-value rounding error is below q, not an unbounded
cumulative bias. Final averaging adds at most another q.

Box projection is non-expansive, so each updated parameter differs from the
corresponding exact-real update by at most `eta*epsilon_g+q`. These are uniform
worst-case bounds over the whole wire range. They are intentionally more
conservative than errors in the frozen task set.

`proof_checks.py` checks state, sensitivity, gradient, mean loss and update
against exact Fraction values for every mode, both on the training batch and
on a 128-row boundary-input case. It also verifies the full real gradient by
exact central differences of the quadratic objective. This checks the real
gradient formula separately from integer operational equivalence.

## 6. Frozen 24-task protocol

There are exactly 12 training and 12 heldout trajectories, eight steps each.
The first row of each trajectory has `reset=1`, allowing a full 96-row batch
in one native call. Inputs are in `{0,-1/2,+1/2}`. The teacher parameters are
`(3/8,-1/4)`. Targets are generated once from exact Fraction dynamics and then
quantized once toward zero. They are fixed supervised data, not model outputs
computed by a host during native learning.

Training trajectories, with `p=+1/2` repeated, `m=-1/2` repeated, `z=0`,
`a=(+1/2,-1/2)` repeated, and `p_k` a +1/2 impulse at zero-based step k:

`(p,z),(m,z),(z,p),(z,m),(p,p),(p,m),(a,z),(z,a),(a,p),(p,a),(p_0,p_3),(-p_3,p_0)`.

Heldout inputs are frozen, explicitly stored trit sequences generated from
the twelve listed fixture seeds. None is a duplicate of a training input
sequence. They share the same teacher and horizon, so this is sequence
generalization within a known linear family, not architecture transfer or
long-horizon generalization.

All modes start at `(0,0)`, use `eta=1/4`, and receive exactly 64 whole-batch
update opportunities in the same order. Heldout data are evaluated before and
after training using mode 0, without a committed update. There are 6144
training rows and 192 heldout evaluation rows per arm, plus one identical
post-freeze training-loss diagnostic call. No hyperparameter, fixture or
stopping time is selected from heldout performance.

### Real quadratic guarantees

Exact rational computation yields the training Hessian approximately

\[
H=\begin{pmatrix}
0.46775138773416813&-0.002250532652149436\\
-0.002250532652149436&0.23399538728162858
\end{pmatrix}.
\]

Rational Gershgorin comparisons verify `mu>23/100` and `L<12/25`. The exact
real loss is strictly convex. With eta 1/4, projected real gradient descent
contracts parameter error by at most `377/400` per update; after 64 updates
the factor is at most 0.022595. Q16 iterates follow this recurrence up to the
bounded per-update error above, rather than inheriting exact monotone descent.

Mode 4 preserves `b0=b1` from the equal start. Its best possible real training
loss on the frozen quantized targets is approximately 0.03065753014, strictly
greater than 0.03. The unconstrained optimum is approximately
`(0.3749965361,-0.2499967663)` and has a much smaller residual from target
quantization. This is a deliberately constructed separation of two-dimensional
credit from a single common update direction. It is not a universal ranking
of all scalar modulation or all learning algorithms.

### Cost and reporting qualifications

The arms have matched data rows, calls, initial weights and update opportunities.
Modes 0 and 3 omit trace work and therefore do not have equal instruction,
elapsed-time or energy cost. Report those costs separately; do not label this
as equal physical compute. For a strict instruction-budget comparison, a
separate padded runner could compute and discard trace work for those arms,
but that is not this finalized wire protocol.

Q16 `lossmean=0` is a resolution result. It does not establish an exact fit.
The independent report retains exact-real reference losses at the returned
weights, and the tests require that a zero reported loss may coexist with
positive exact-real loss.

The diagonal-trace control converges faster than full vector on this fixture
at the frozen 64-step budget. Preserve this result. The test establishes that
full matrix credit is implemented and approximates the true real gradient;
it does not establish that it always optimizes faster than a biased surrogate.

## 7. Reproduction and integration

From this directory:

```sh
python cell_v9_oracle.py fixtures --output cell_v9_frozen_tasks.json
python cell_v9_oracle.py experiment --fixtures cell_v9_frozen_tasks.json --output cell_v9_oracle_experiment.json
python proof_checks.py --fixtures cell_v9_frozen_tasks.json --output cell_v9_fraction_checks.json
python -m unittest -v test_cell_v9_oracle
```

For a native input blob, produce independently expected bytes with:

```sh
python cell_v9_oracle.py expected --input input.bin --output expected.bin
```

The integration owner should compare all 14 native output words, exercise late
invalid-row and malformed-length rejection with an unchanged output sentinel,
and verify that the production path never calls this Python oracle. A successful
Python-only experiment must not be described as native execution evidence.
