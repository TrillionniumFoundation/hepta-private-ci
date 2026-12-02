# Exact original4324 single-row norm envelope

## Scope

This source-only calculation reads the already identified original checkpoint and
its complete4324-word overlay. It performs zero hidden/readout evaluations, zero
world or value-graph calculations, zero solver calls and zero candidate writes.
It chooses neither row nor beta. A parameter-space envelope is not a model
quality certificate, an NDU price, or a coordinate-invariant trust region.

The old norm bound ||old Q147||²/4 is retained only as a historical control.
It arose from an earlier fixed-Q-head subspace and is not a user-imposed limit
on all4324 parameters.

## Exact stored-word calculation

All input coefficients are admitted as finite binary64 words within the
original native parameter cap. The JSON-derived4324 payload must equal the
original overlay payload byte for byte. Every coefficient is then converted
to its exact dyadic Fraction.

Let a_j,b_j be the old85-vector and hidden bias, v,c the old48-vector Belief
readout and its bias. The fixed replacement is a'_j=2e83, b'_j=-1,
v'=2e_j,c'=+0. Q weights are unchanged. Its beta-zero squared distance is

D_j² = ||2e83-a_j||² + (-1-b_j)² + ||2e_j-v||² + c²
     = C_j + 9 + 2b_j - 4a_j83 - 4v_j,

where C_j=||a_j||²+b_j²+||v||²+c². The code evaluates both expressions
independently using exact rational arithmetic and requires equality for all48
rows. The factor9 is5 from the body replacement and4 from the Belief replacement.

Norm treats +0 and -0 as equal real values. Changed-word counts separately
compare the little-endian binary64 encodings. The serialized beta-zero Q bias
is RN(old_bias + +0); its numeric difference is exactly0, though -0 can become+0.
Actual support is86 body,49 Belief, at most3 Q biases, thus at most138 words.

## Entire beta box

For beta in [-1/8,1/8], let b_i be an old Q bias and
b'_i=RN64(b_i+beta). Under nearest-even with gradual subnormals,

|b'_i-(b_i+beta)| <= u(|b_i|+1/8) + 2^-1075 = r_i,
u=2^-53.

The2^-1075 absolute term covers subnormal nearest rounding; the stated
relative bound is conservative for normal results. Native parameter admission
is explicitly checked over the entire box by |b_i|+d_i<=10^6, where
d_i=1/8+r_i. Hence there is no finite-overflow loophole in this bound and

|b'_i-b_i|<=d_i,
||candidate-original||² <= D_j² + sum_i d_i².

Let R² be the maximum of this upper bound over all48 rows. It depends only on
the old stored parameters and the predeclared coefficient family. It does not
depend on a state, posterior, model outcome, selected row or selected beta.

The owner radius is the smallest finite nonnegative binary64 R_up satisfying
R_up²>=R² in exact rational arithmetic. Ordered positive float bit patterns
permit a finite binary search. The result is accepted only after independently
checking the exact square and proving the preceding float has insufficient
square. The same procedure encloses the relative body, Belief and Q layer
norm bounds. No ordinary sqrt rounding assumption is used.

## Relative layer budgets

The body delta for each row is evaluated exactly and divided by the complete
old body squared Frobenius norm. Belief delta is divided by the old49-word
Belief norm squared. Q bias displacement bound is divided by the old147-word
Q norm squared. Nonzero denominators are required. Taking the maximum over
all48 rows before any neural execution defines a fixed envelope containing
every member of the predeclared family. It is stronger than merely quoting
a generic triangle inequality, without excluding a row based on an outcome.

These envelopes coexist with the scientific support limit, actual legal-Q
score displacement cap and complete original-program value gates. A large
cross-layer norm is reported, not reinterpreted as either benefit or failure.

## Operational validity

Sources, protocol and the resolved Python executable/version are bound by an
exclusive source seal. Binary64 geometry and nearest-even mode are checked
before the signed-zero count; interpreter bytes and rounding mode are checked
again at the end. The design
protocol is deliberately non-executable until replaced by the explicitly
frozen source-only audit protocol. Input descriptors and visible identity are
checked around reads. Full checkpoint, overlay and all source bytes are
checked again before completion. Outputs are exclusive0600 files under a new
0700 directory. Partial failures retain phase, counters and actual elapsed
cost without candidate or model side effects.

The resource cap is30 CPU seconds,90 wall seconds,512MiB memory and1MiB output.
CPU/wall counters include all stdlib imports after import time, input admission,
exact arithmetic and intermediate artifact writes; the outer process receipt
accounts for interpreter startup and final publication. No new private world,
fresh512 or final1024 input is used.
