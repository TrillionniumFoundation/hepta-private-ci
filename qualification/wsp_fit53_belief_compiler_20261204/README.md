# fit53: compile a terminal-direction repair into existing Belief weights

**Checkpoint provenance correction:** this input was already edited in an earlier
continuation least-squares study. The untouched trained model is `608e4f54...`;
all reported B49 gains in this package are relative to the fixed derived
`d64fe724...` input. See [the byte-verified correction](provenance_erratum/README.md).
Frozen scientific plans and raw receipts remain unchanged.

## Observed result

The frozen derived fit53 research baseline `d64fe724...` admits a small, strictly bounded **weight-only**
repair that reproduces a previously qualified terminal-permutation program on
all 792 complete causal States of two disclosed worlds. The compiler was allowed
to change 49 existing Belief readout words. Its accepted candidate changes only
12 of those words. The 85-to-48 encoder, all three Continuation readouts, the
other 4275 network words and all non-network checkpoint values are unchanged.

The reloaded candidate was evaluated by both an exact-source native reader and
the original compiled Runtime artifact owner. Every target action matched.
The original Runtime published an immutable weight artifact, evaluated its full
policy, published its inverse and verified every original byte. It did not
activate a model or modify the input checkpoint.

| Fixed domain | States | Actions changed | STOP/Continuation changes | Certified root gross gain |
| --- | ---: | ---: | ---: | --- |
| IID world 0 | 442 | 2 | 0 | exactly 0 |
| OOD world 32 | 350 | 88 | 0 | [0.047371050094125774, 0.0473710500992648] |
| Uniform two-world cohort | 792 | 90 | 0 | [0.023685525047062884, 0.023685525049632405] |

Both worlds have zero certified-negative States and zero unresolved States in
the native full-policy comparison. These are complete-domain results for the
two disclosed schedules under the explicitly normalized stored T/C law. They
are not unseen-world, market, continuous-State or general NDU certificates.
The native research fee is zero; it is not a measured compute or deployment
price. In particular, the IID root gains exactly zero, so any strictly positive
added fee prevents a universal claim of root net noninferiority.

## Identity and actual executable parameter domain

The source is Runtime commit `1eaaf500e4cbe026ad17dbe411c2ae59ba6ed414`,
tree `8b40f74b46b2b8f57223d60f6bf1d7e63cbccc1f`.

| Object | Bytes or words | SHA256 |
| --- | ---: | --- |
| Frozen derived research checkpoint JSON | 384444 bytes | `d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c` |
| Lossless derived-baseline container | 419464 bytes | `e860929c532186787327fd4ce9a259db823d07726ff7f678e8f316f8a14fa5b5` |
| Actual `network.f64` payload | 4324 F64 words / 34592 bytes | Byte-for-byte equal to the decoded four network arrays |
| Accepted 49-word head | 392 bytes | `be6cd684ca23e16b145ac1776a1bf108780af1045f623dc42418c4ef9e4b1d70` |
| Accepted full candidate JSON | See private evidence manifest | `be7bdcc10f14e755ec68b3223bdd78fe5774c375ae2d1cc9f38f96075fc42fae` |
| Original full Runtime CI executable | 26686544 bytes | `7bf3ea2506fd580ffd8849f3dfe26ce931578a9a2bb264977584aec5ee95c238` |
| Appended-reader executable | 736784 bytes | `449a86b3614b6222f75219370a46efe484af1134a1ec22516a10ca333eb1e751` |

The descriptive metadata says `parameter_count=4332`. The extra eight physical
parameters are not part of this executable `network.f64` tensor. The original
JSON is embedded in the container and remains protected metadata. An edit of
raw/physical Reset metadata alone is not an executable transition-table edit
in the selected compiled path. This observation does not establish what every
training implementation does with those fields.

The permitted indices are 4272 through 4319 inclusive and 4323. The actual
changed indices are 4272, 4273, 4281, 4282, 4292, 4297, 4299, 4300, 4305,
4306, 4313 and 4315. The bias is unchanged. Exact represented-word displacement
is L1 = 4.0697250816335755 and L-infinity = 1.0096545247576265, below the fixed
128 and 16 budgets. This is a numerical min-L1 proposal; global norm optimality
is not inferred from HiGHS's floating-point status.

## What the actual representation contains

This latest fit53 artifact must be distinguished from the older Pen readout
fixture. It has learned Belief and Continuation outputs.

| Component | Executable meaning in this source |
| --- | --- |
| State | Complete causal tick, budget, pending request, broken flag, observation history, elapsed time and accumulated charges |
| 43 public features | Current controls and status plus the fixed future drive, duration, reliability, price and delay schedule |
| 33 mass features | The raw stored-law posterior over the full finite state distribution |
| 9 analytic bank features | Three future horizons by three thresholds; bank index 7 already contains the raw-law deadline-sign probability |
| 48 hidden features | Tanh representation computed from all 85 inputs |
| Continuation Q | Three learned affine outputs for WAIT, READ and REPAIR |
| Belief | Fourth learned affine logit, decoded by the fixed sigmoid |
| Call/Put | Opposite signed terminal scores from the same Belief; these are binary submit actions, not financial options |
| Value guard | Complete finite-DAG policy comparison under an explicit normalized stored law and a declared cohort fee |

The State audit reconstructed all 792 feature banks word-for-word from the
source-bound States and checkpoint. F64 input vectors are all distinct. The
hidden F64 vectors form 788 groups, including four duplicate pairs. None of
those pairs has contradictory certified terminal direction or disjoint
possible-optimal-action sets. A single F32 rounding of inputs or hidden vectors
produces 772 groups, again without a contradictory pair in this finite set.
This is not qualification of a full F32 forward pass, and absence of a collision
does not establish global information sufficiency or affine separability.

The encoder uses raw stored-law masses while the new guard evaluates separately
row-normalized T/C probabilities. Thus the finite audit does not establish that
raw encoded mass is a sufficient statistic for every normalized-law State.
The accepted bounded affine candidate provides a constructive action witness
for this one fixed finite target set.

## Action compilation and the real numerical failure

Let h be the native retained 48-vector with a final constant coordinate, and w
the existing 49-word Belief head. Native arithmetic computes z by separate F64
products and left-to-right additions, then

    B = 1 / (1 + exp(-clamp(z, -700, 700)))
    PUT = 1 - 2*B; CALL = 2*B - 1.

The legal first-index argmax visits STOP, WAIT, READ, REPAIR, PUT and CALL and
updates only on strict greater-than. For each State, m is the largest legal
unchanged score among the first four actions, and k its first maximizing index.
The target is either k or one of the two terminal actions.

In ideal real arithmetic, m below 1 yields the early-winner interval bounded by
plus/minus log((1+m)/(1-m)). That expression was not treated as a floating-point
decoder proof. Native sigmoid saturation and rounding differ near its limits.
A source-bound Rust 1.95 probe on the same Linux/glibc 2.43 platform located the
actual adjacent F64 transition words for the 317 distinct m values. It checked
the adjacent predicates and clamp endpoints without loading a model. This is
a proposal-construction aid; it is not a proof of library exp monotonicity on
every possible F64 argument.

The original primary fixed final logit margin delta = 2^-20, L-infinity <= 16,
L1 <= 128, and minimized L1 displacement. The inequality translation is
h*delta_w <= upper-h*w0 and -h*delta_w <= h*w0-lower. Hidden coefficients and
translated bounds are tied to exact represented F64 words, with conservative
directional rounding. The actual domain has no early m=0 tie rows and no m>=1
conflict. No posterior-value regression or new-world selection occurs.

The first single solve reported an optimum in 150 iterations and 0.060973 s.
After serializing the proposed F64 head, exact rational checks rejected seven
final-margin constraints. Their largest violation was 3.93118931898e-16. Its
minimum real-linear distance from an observed native action transition word
was still approximately 9.53674316013e-7, but the frozen acceptance rule was
not relaxed. That primary remains a failure and its exact proposal is retained.
It was not sent through native quality evaluation to obtain a different verdict.

A separate prospective numerical-safety successor reserved **2*delta inside the
solver**, while retaining **the original delta at final acceptance**. It kept
the same targets, original initialization, editable words, norms and one-solve
rule. Its single solve also used 150 iterations, taking 0.074984 s. All exact
final-margin and budget checks then passed after F64 serialization. This is
an explicit numerical compiler correction, not a hidden retry, target change,
lowered acceptance threshold or proof that the original failed candidate passed.

The two frozen plan hashes and both source/input seals are included. Neither
experiment took gradients. Both learn from a fixed set of known action targets;
they are not described as learning-free. The native LP candidate is distinct
from the structural baseline, which changes zero network words and performs an
analytic terminal-word permutation during inference.

## Native validation and controls

The full Runtime CI binary was extracted from original artifact 15590177561 of
run 46842182226 and checked against its manifest. The full-network owner identity
is `f0703582ca7c2b690c810ad25174cb1ab7631a3fb0a09f8864cb0955114a534f`.
It authenticates the lossless source overlay, candidate network and non-network
fields, computes the exact F64 radius, derives the actual patch and performs
the native full-policy comparison.

For detailed observation, a small reader was compiled using the exact native
core, serde_json float-roundtrip/raw-value features and Rust 1.95. Its only
policy-module change is an appended reader calling the existing internal State
enumerator, selector, branch-law and full-policy comparator. It accepts full
checkpoints and public schedules, not external hidden vectors, State graphs,
scores, target actions or certificates. The append-only patch and build hashes
are included. Its native baseline score words, complete State keys, legal masks,
endpoint enclosures and every branch/fee word were compared against the retained
structural qualification before accepting target-action equality.

| Fixed variant | Native rows read | Target mismatches | Changes from baseline | Observed native value outcome |
| --- | ---: | ---: | ---: | --- |
| Accepted weight candidate | 792 | 0 | 90 | Full cohort and all-State gross guard accepted |
| No-op derived-baseline head | 792 | 90 | 0 | All-State gross equality, exact zero root gain, no strict gain |
| Negated candidate head | 792 | 566 | 476 | Certified negative policy value; IID root delta approximately -0.73021547 |

The negated reader evaluated both complete worlds separately. The original
owner's cohort guard refused the negated control after the first world, which
contains 442 States. Its receipt explicitly says that the full requested cohort
was not evaluated; these are not combined into an owner-level 792-State pass.
The no-op owner request was explicitly refused because a patch must contain a
changed parameter word. Its separate native reader still verified zero policy
change on all 792 States.

Both nonempty owner requests produced immutable candidate and inverse artifacts.
The runner compared the candidate payload against all 4324 desired F64 words,
compared each inverse artifact against the entire original 419464-byte source,
and confirmed the source remained unchanged. The candidate passed quality;
the negated candidate failed quality; both restored. The owned isolated Runtime
exited normally on EOF with code zero. This verifies those observed artifact
operations, not process-crash compensation, descendant quiescence, trading
rollback or live serving-pointer activation.

The 49 recorded checks passed. ROG job `1a240961466-e37d-8fc3` reached succeeded,
exit zero and complete durable output. Original result SHA256 is
`5eb5bb9340176c2859228a3d86a0d402e5fea8f12edc7b58d5492a7eee9d715d`.
The 20 original evidence files were retrieved without rerunning a model and
checked against their byte manifests. Their transport tar.xz SHA256 is
`df57c2f00b2c6cac11d286c80242380b2ab1d922f5874106710a298c162cbde0`.
Private checkpoints, complete State records and raw weight proposals stay in
the private evidence bundle; this review package contains code, aggregate
findings, plans and exact identities.

## Measured cost and comparison limits

| Measured component | Wall seconds |
| --- | ---: |
| Input construction and binding checks | 0.055106 |
| Rust threshold compile plus probe total | 0.319920 |
| Failed primary construction, solve and exact check | 0.430804 |
| Safety successor construction, solve and exact check | 0.555562 |
| Reader cold build | 16.540749 |
| Original CI download, checking and extraction | 13.182174 |
| Complete native qualification including controls and owner operations | 0.750651 |
| Candidate reader, including complete native DP | 0.053861 |
| No-op reader | 0.059099 |
| Negated reader | 0.048953 |
| Candidate owner roundtrip, client elapsed | 0.100782 |
| Negated owner roundtrip, client elapsed | 0.105493 |

The last five rows are contained within the complete native qualification and
must not be added again. These are separate recorded stages, not a single
end-to-end stopwatch. Existing feature/audit construction, the original full
Runtime CI build, research/code-review time and artifact transfer overhead are
not represented by the LP solve time. There was no GPU or encoder training in
this experiment. Colab/Kaggle training slots were not consumed for these small
CPU operations.

This experiment compares the frozen derived research checkpoint, its previously
qualified structural repair, a true parameter edit, no-op and a fixed harmful
control. It does not yet supply an information-matched gradient-training
baseline on these same 792 constraints. Pen or public frozen-readout CE results
cannot fill that gap. A separately frozen projected-gradient comparison must
start from the frozen derived input head, use the same targets/domain/budgets and preserve
the exact final checks; it cannot use the LP candidate as a warm start.

## Why end-to-end optimization remains unfinished

Terminal direction is now correct on this finite target domain, and one can
compile that correction into existing parameters. Continuation is a distinct
remaining limitation. The independent outward Bellman analysis puts the OOD
optimal root value in [0.4768805930939515, 0.4768805931033382], achieved by WAIT
followed by optimal future choices. The repaired policy instead selects CALL
at the root, worth approximately 0.02368552505. Simply changing the root action
without fixing the future policy is not proved to attain the oracle value.

The structural target still has 164 certifiably suboptimal IID States and 99
OOD States in the independent complete-domain analysis. No early action was
changed. Therefore the accepted weight candidate is not a full Q repair or a
global NDU optimizer.

Prior work is explicitly retained: branch
`research/wsp-analytic-terminal-native-20261202-46f2`, commit
`bdad064c4f62612b9f275abb814378842d0cccbd`, had already tested raw-law analytic
terminal selection with Q147 candidates. Its inner candidate matched 17 prefix
targets and reached both root oracles but degraded 3 and 8 other complete States;
the outer candidate degraded 9 and 9. Both native guards rejected and restored.
Those are real prior negative results, not experiments newly performed here.
They use a different raw-law/structural program and cannot be imported as the
new normalized-law qualification. Any future Q compiler must cover the complete
target domain and distinguish root improvement from all-State noninferiority.

The selected native profile is an endpoint/current-at-due task, not a general
First-Passage or NDU model. Utility/scalarization profiles, external-law
authentication, calibrated operational costs, unseen-world behavior and live
integration remain separate requirements. This package closes a concrete
finite-domain weight-edit and native reversible-artifact gap while retaining
those boundaries.
