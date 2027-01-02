# Independent review of the FP32 inference path

Reviewed identities:

- `backend.py`: `fe8013f7d6a6d70f3c087ebd869d79fbbf533dd852ce287f5d9f1183853ab696`
- `run_precision.py`: `a4f6ba7bb24143792e04f63ceefc60782d39f58862c753f5f7e209a6190e7b37`
- `PROTOCOL.md`: `b572fb547be12752171bf2957b8a4144c17db3e7f0e4cd8834c79e9a0a2d31e5`

No blocking dtype, transition-orientation, or operator inconsistency was found.
This review reads the completed preparation qualification; it does not launch
another candidate fit or generate or inspect fresh ID/OOD populations.

## Actual FP32 arithmetic

The subclass casts the stored geometry, reward table, fixed tanh constants,
input observations, hidden parameters, and initial state to float32 before
recurrent inference. Drive formation, its tanh cap, rates, tridiagonal solve,
reset/queue update, observed features, and network prediction retain float32
arrays. Constants in the replacement transition are explicit numpy.float32.

The small-argument Bernoulli series uses integer powers. A separate dtype-only
check under the installed NumPy 2.3.5 confirmed that float32 arrays raised to
the fourth/sixth power, expm1, tanh, and sum retain float32. The large-argument
branch uses float32 expm1. The implementation checks actual dtypes at the
principal boundaries, rather than casting a finished float64 prediction.

The financial reference and fixed tables are initially constructed offline by
the original float64 model and then serialized to float32. The protocol
explicitly states this. The evidence concerns float32 inference using those
tables, not solving the financial free-boundary construction in float32.

## Transition equivalence

The Thomas lower diagonal is -dt*up[:-1], and its upper diagonal is
-dt*down[1:], matching Id-dt*K for the active column generator. Forward
elimination and backward substitution preserve the source recurrence.
The reset mass uses the old queue head, the remaining queue shifts left,
and new absorbed mass enters the last queue slot. No clipping or mass
renormalization is introduced.

The tanh branch includes the same diagonal recurrent coefficient, gain bank,
threshold bank, and exponential time constants as the original model, with
their values serialized once. Its update has the same mathematical form.

## The external selected head is also included

The precision runner creates its constant design column with
dtype=features.dtype. Query and query-times-feature blocks use the matching
float32 query in the full-FP32 condition. The final operation is matrix32 @
head32, followed by an actual-dtype check. Consequently query-interaction heads
do not accidentally restore float64 through a default float64 ones column.

The separate head_float32 condition intentionally casts the serialized head
values back to float64 for accumulation on float64 features. It measures
coefficient quantization alone and is correctly distinguished from full FP32.
Error metrics are evaluated against the original float64 labels, as stated.

## Observed preparation qualification

The existing v2 QUALIFICATION.json records both model paths as float32 for
state, features, and prediction. Its maximum feature discrepancy is
1.9374e-7, probability mass drift is 5.9605e-7, and no negative mass is
recorded. Eight independent float64 dense solves of the same rounded
matrices differ from the FP32 Thomas solutions by at most 8.3873e-8.

These numbers qualify the numerical transition on the declared old
qualification episodes. They do not establish accurate predictions for
ill-conditioned large-coefficient heads, production deployment, arbitrary
sequence lengths, or the fresh populations. The all-candidate precision
evaluation is the separate experiment that addresses those questions.

The failed original diagnostic keyword collision and its source are retained
in precision_run. The v2 repair does not change a scientific equation or a
candidate. No reviewed sealed source was edited by this reviewer.
