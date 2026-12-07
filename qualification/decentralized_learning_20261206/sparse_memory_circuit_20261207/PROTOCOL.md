# Sparse local memory and message circuit: frozen prospective protocol

## Question and scope

The previous fixed HCSN receiver study left 84/96 fresh quality groups above
MSE 0.05. A readout cannot recover information that never reaches it. This
experiment changes the communication representation explicitly. It does not
claim to improve the unchanged HCSN, implement a production Cell, train a
foundation model, or demonstrate spontaneous large-scale organization.

Seven source nodes observe only their own two local channels (value and
availability marker); sink 7 observes only its own query and received messages.
Two relevant streams from the original wide/late sampler are placed at a
template-specific permutation among five independent distractors. The learner
receives end-task training labels, but not the hidden source-role map, source
onsets, pulse widths, values metadata, or generator seeds as features.

The original event_message_quality/message_policy.py is copied byte-for-byte
from 2f5f76f7d1acc38b8ebd408b25da8241c8e51673, SHA256
bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e.
It supplies only the original authored task law. No fitted HCSN or teacher
parameters are reused, so this experiment incurs zero inherited BP calls.
This is a new protocol and runtime, not a rerun of the old Python environment.

## Frozen search space

Time horizon 40; sources 0..6, sink 7. Source sends its state before ingesting
the current step, preserving one-step causality. Source input and state are
signed i32 Q24, nearest ties away from zero, without saturation.

Programs: instantaneous value/marker; EMA with alpha 1/2, 7/8, 31/32;
availability-gated value memory with inactive decay alpha 1/2, 7/8, or 1.
The second gated coordinate is ever-observed. These are explicitly authored
inductive biases, not synthesized discoveries.

Policies: dense (40/source), periodic8 (5/source), first-rise1 plus periodic8
(at most 6/source), and first-rise1 plus one next-step retry plus periodic8
(at most 7/source). An edge event is detected from actual local marker history.
The receiver never receives event kinds as numerical features. Header flags
are authenticated routing metadata and used only by the transport fault model.

Choose exactly two distinct source-to-sink links from 21 unordered pairs.
For every program/policy/pair fit two query-conditional affine heads (4 input
coordinates + intercept). Train-only mean/std (floor 1e-6); mean-loss ridge
lambda in {1e-6,0.01,1}; unpenalized intercept. Standard NumPy float64 linear
algebra is used; it is not the native Cell ridge API. No BP, external model,
GPU, or parameter gradient is used.

Templates: 65201,65203,65209,65311,65317,65323. Each has 1024 training,
256 validation, and 1024 fresh episodes per original law, wide and late.
The same candidate must cover both laws; no per-law router or head selection.
Total distinct episodes: train12288, validation3072, fresh12288. All candidate
views/fault profiles reuse those episodes and are not independent samples.

Seeds are fixed in data.py. Role permutation is fixed per template and hidden
from the fitting routine. Labels and role metadata are saved separately from
receiver source input. Source files contain only source_q24 and local_query.

## Selection and prospective separation

For each candidate evaluate validation MSE on both laws under (a) normal
delivery and (b) dropping each flow's first event-marked packet. Require all
four MSEs <=0.02. Among eligible candidates choose lowest validation mean
encoded bytes, then lowest worst MSE, then lexical candidate ID. If none is
eligible, retain the minimum worst-MSE candidate and mark failure.

Also freeze one candidate per policy using the same rule. Preserve every
candidate's scores and fitted coefficients, including unsuccessful choices.
No policy/program/pair/lambda can be selected from fresh results.

Sequence: publish source+protocol; run and publish boundary qualification;
run and publish all fits+selection closure; generate fresh inputs and separately
retained labels in a dedicated prepare process; only then start fresh prediction
in a separate process with the exact fit closure hash. Predict reads no fresh
label file. Publish its prediction closure before the separate grading process
reads labels. This is file/API separation on one machine, not independent
administrators or cryptographic protection from the host.

Fresh profiles: normal, drop_first_event, delay3. The delay profile delivers
every sent packet three ticks later; packets after step39 are discarded.
Delay3 is an explicitly untrained stress test, not a selection criterion.
No candidate is revised after any fresh observation. Primary pass requires
every template/law under normal and drop_first_event MSE <=0.05.
Delay failures are published. Duplicate selected/policy candidates are executed
once per dataset/profile and mapped back to every preselected role.

## Real encoding and measured cost

Canonical packet: little-endian <4sBBHHH32s32sii, followed by a 32-byte
HMAC-SHA256. Body84 + tag32 =116 bytes, including domain scope, program/policy/
pair profile, source/destination, sequence, source step, flags and two Q24
coordinates. Fixture keys are public synthetic keys; no production security
or authorization is claimed.

Fresh prediction actually packs, authenticates, transports through the frozen
fault queue, verifies, checks scope/profile/destination/sequence, and updates
receiver state from decoded packet bytes. Compare every final receiver state
bitwise to the independently executed batched offline transport view.
Only the four received Q24 coordinates and local query enter the head.
Reject corrupt tag, wrong scope/profile/destination, duplicate sequence,
invalid shape/dtype/nonfinite source, and undeclared input fields.

Encoded bytes count every transmitted packet, including lost/late packets.
These are actual application packet bytes, not measured Ethernet/TCP/TLS
traffic. No physical network, distributed ownership, bandwidth throughput,
energy, or payment benchmark is claimed. Full packet stream SHA256 and bounded
raw canaries are retained; full deterministic inputs, all fit coefficients,
all scores and per-episode fresh predictions are retained.

Search is an offline vectorized computation over local authored data. It does
not actually authenticate every search candidate's modeled packet. Search
wall/CPU and fitted-head counts are fully recorded separately from actual
fresh codec cost; no modeled search packet is reported as physically sent.

## Mathematical checks and expected limits

For an availability-gated alpha=1 source, a pulse beginning by step36 produces
the retained Q24 value in its step(s+1) and step(s+2) event/retry packets.
With normal delivery and at most one lost packet per flow, at least one reaches
the sink by step38. With the correct learned pair, each relevant value is
therefore available before the final query. Q24 input error <=2^-25;
this observation alone does not prove fitted head or floating arithmetic error.

In the late law, periodic8 sends last at step32 while source A first observes
its independent value at step35 or36. Under a query selecting A, no legal
source program can transmit that value by the deadline under periodic8.
For uniform A in [-1.5,1.5], independent balanced query, population MSE floor
is (1/2)*Var(A)=0.375. More decoder capacity cannot remove this causal floor.

These bounded constructions test representation, learned link selection and
communication/retention tradeoffs. They do not establish broad generalization,
decentralized credit assignment, new foundation-model capability, or PoUW.

## Publication availability

If GitHub refuses writes because of its API limit, first commit the exact source
and protocol to this independent local Git repository, record its immutable
commit/tree and all SHA256 identities through the supervised process output,
and retain each phase closure in another local evidence commit before advancing.
Publish those unchanged files and complete failure identities when GitHub becomes
available. A local frozen/evaluated candidate is not reported as remotely published.
