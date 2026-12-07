# Native sparse receive-deadline qualification

Frozen scope: six existing native CellHead models from hepta-native-circuit-5ff3,
unchanged model bytes, candidate selections, sender profiles and Q24 head arithmetic.
Base local commit a711531c6e21b4cd26a236daed011b9db1dd206f corresponds to published
native-cache follow-on d15fcc8df8e74ce363ef34378a3eef0b84d0b3c5.

## Question and planned comparisons

The original 40-tick receiver refuses every arrival after tick39. A sender observes
an event at s and emits it no earlier than s+1. With bounded latency D and L lost
consecutive event transmissions, a necessary receipt time is s+1+D+L. For s36,
D3 and the first-event loss, the required deadline is41. No update algorithm
can reconstruct an independent value absent from its received history.

The new receiver is explicitly selected and carries its actual receive deadline
in a domain-bound contract digest. The V1 accept API keeps its existing tick39
boundary. Sender ticks remain in0..39; no source clock, packet or arrival time
is rewritten. The new selection permits deadlines39..43; this study reports39,
40 and41. A later deadline is a different task contract, never an old-SLA gain.

Frozen sparse-selected and dense-selected candidate heads are used for each of
the existing six templates66231,66239,66247,66311,66319,66323. There is no fitting,
head edit, selection or teacher call in this follow-on. Compare delays0 and3,
with/without losing the first event packet, at each deadline39/40/41. All sent
bytes remain charged, including lost and late messages.

## Fresh-data and measurement protocol

Use the original sampler source bytes and the original role permutations, with
new seeds5,000,000+suffix for wide and5,100,000+suffix for late. Each template
and law has256 episodes:3072 unique fresh episodes total. Source scopes use the
new fixed native-deadline-b611 namespace, independent of future signal values.
Freeze this protocol, implementation and all six model hashes before generation.
The target runtime is the existing Mac native Rust toolchain and Python/NumPy;
record actual versions and any difference from prior experiments.

Run each model/source in a separate actual native process. Pass only frozen model
and source paths/pins. The native parser has no labels or hidden role map field.
A separate private path contains labels; a macOS file-read denial and explicit
probe check the barrier before prediction. These local isolation checks do not
prove secrecy against a malicious host.

Seal prediction bytes before opening the private labels for grading. Independently
recompute every receiver coordinate, packet count and integer head result in
Python from source bytes, without labels. Compare all such results exactly.
Then grade all rows, including missing-source rows, with MSE threshold0.05.
Report missing-source counts and conservative two-source abstention coverage
separately, never removing failures from the ordinary MSE denominator.
The marker-based availability flag has no general multi-event freshness claim.

Retain source/model/binary/command SHA256, full logs and failed attempts.
No automatic retries. Measure non-overlapping process wall/CPU/RSS; do not add
nested decoder timings. This is a correctness/contract experiment, not a speed
comparison with BP, a physical-network benchmark or a foundation model claim.

## Open after this qualification

Original deadline39 information loss, general multi-event streams, arbitrary
delay/loss/Byzantine hosts, learned composition across tasks, real users/teachers,
distributed deployment and independent useful-work settlement remain unclosed.
