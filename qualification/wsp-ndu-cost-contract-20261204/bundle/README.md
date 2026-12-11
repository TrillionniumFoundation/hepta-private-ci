# Native cost-only NDU and fixed-graph mathematical qualification

This bundle preserves three related, distinct scopes: a finite native Q32 cost
gate, a stronger certificate over every real initial extra cost, and a Bellman
diagnostic isolating utility clipping from the future-fee law. It contains
original requests, responses, source, build records, explicit failed attempts,
exact arithmetic checks, and negative results. It contains no new checkpoint
training, production adoption, new schedule, market execution or authenticated
external-environment claim.

## Verification

Use Python 3.12 and only the standard library. Obtain the external SHA256 of
`MANIFEST.json` from the publication record, then run:

```sh
python3 verify_bundle.py --manifest-sha256 THE_PUBLISHED_MANIFEST_SHA256
python3 verify_bundle.py --manifest-sha256 THE_PUBLISHED_MANIFEST_SHA256 --deep
```

The default command checks every manifest entry, all 10 original request and
response byte identities, the 16 ordered Rust source inputs, 20 original
continuous-cost world streams, and all four complete objective-action tables.
The optional `--deep` command also reruns the frozen Fraction native auditor,
the frozen continuous-cost certificate computation and the independent greedy
simplex-box Bellman checker. These are CPU mathematical replays of existing
native output; they never execute a model or optimizer. The source identity
names compiled inputs; it does not authenticate an arbitrary external binary.

`COMPLETE` or a portable verification `PASS` means the recorded experiment and
its evidence have been verified. It does not mean every candidate passed the
quality gate. Candidate-level rejections and certified counterexamples remain
part of the result.

## 1. Native finite cost-only gate

`native/source` contains the exact formatted V3 standalone reader and core,
including build-failure revisions. The implementation identity is
`346d8eb601404f63404999690d14344ee69c7bd7c6f3f252eb51f88e3f963512`.
The qualified standalone binary was
`047f692f42ccea74f135c6e5152c2cd4b652fac04516ca015c763a66e4c5a35d`;
its readback and build evidence are retained. This is distinct from later
full-runtime owner integration and does not transfer its qualification to
different source or binaries.

The two disclosed worlds contain 442 and 350 physical states. Closing every
legal transition from every `(state, 0)` seed gives 3,010 and 2,209 Q32 cost
contexts, including the 792 zero-cost seeds. Thus 5,219 is the complete context
count, not an additional population to add to 792. Both stored-normalized and
fixed-reference laws are evaluated separately. Original native graph and F64
fees determine the Q32 fee words; the caller does not supply an alternate graph.

The ten frozen comparisons include three identity controls. Identity retains
all values but is rejected for zero gain. Existing combined and previously
published LP/FISTA candidates have law-specific negative controls: the old
joint policy has 10/34 negative contexts under stored/reference laws; the
LP and FISTA policy each have 0/24. Existing candidate provenance must not be
counted again as a new weight-editing algorithm. Original 27-test build
qualification, ten native calls, the exact interval audit, and the initial
empty-stdin launch failure before any scientific call are retained.

Each `native/cases/*.tar.xz` contains one whole semantic case: the exact original
request, response and stderr. No binary byte splitting was used. Original
archive SHA256 `c4efe6d0c198315520c009afcc35fcdb7d8f9f38f60eec7176f55f0423f0f09f`
is retained in `native/INDEX.json`; each repackaged member is checked against
its original bytes.

## 2. Stronger all-real-initial-cost contract

For a fixed policy in the finite DAG with nonnegative future fees, its value is
a weighted sum of positive-part affine functions of the extra initial cost.
Common terminal-path knots are independent of branch probabilities. Checking
uniform interval lower bounds at all shared knots is sufficient between knots
for every fixed admissible law. This does not assume interval minima themselves
interpolate affinely.

All three identity cases pass this stronger contract. All seven changed cases
have strict negative witnesses somewhere in this larger cost domain. This
does not overturn a pass on the smaller original finite Q32 context set.
The useful structural obstruction is explicit: when the baseline immediately
submits with positive success probability but the candidate first pays a
strictly positive fee, sufficiently high initial cost saturates the candidate
at -1 while the baseline still has positive remaining upside.

This is an extension of the utility argument on frozen native state/action
tables. It does not change the state's existing `charges` feature and re-forward
the network. It is not a proof that the model lacks a cost input or that all
weight edits are impossible.

`continuous/streams` contains the **original compressed files** recovered
read-only from ROG and matched to the original result's compressed SHA256.
The 20 world-stream hashes are independently recomputed. An earlier temporary
record reconstruction was lost during the workspace reset; these original
bytes supersede the need to rely on that reconstruction. Original source,
pre-execution amendment, both seals, timing, full result and structural-witness
review remain unchanged.

## 3. Cost-objective diagnostic

The same Q32 fee law is held fixed while comparing linear utility and clipped
NDU Bellman actions. This isolates clipping from fee rounding. At root-reachable
positive-lower-support contexts, stored law has 5 IID and 0 OOD unique-action
disagreements; reference law has 6 IID and 1 OOD. These are local action
comparisons on disclosed finite worlds, not measured out-of-sample return.

All root-domain cost-alias counts are zero. One alias exists only in the larger
all-state-zero closure: reference OOD state 3 has READ versus WAIT at zero and
0.21 extra cost, but its zero-cost seed is not root reachable. Therefore this
experiment does not establish missing original charge representation. Native
public features already include charges. Positive-upper reachability is a
conservative superset; positive-lower paths are certified individually and may
require different policies.

The original four large action tables were lost when the transient environment
restarted. `objective/recovery` documents a separately sealed, zero-forward
record reconstruction using the original source and original native responses.
Every original mathematical summary and all four raw table hashes match; even
the regenerated gzip hashes match the original. The distributable files are
each one complete canonical JSON table compressed as XZ, with original raw and
gzip identities retained. The original absolute-path seal has not been edited.
The independent verifier uses sorted remaining-probability mass allocation and
iterative backward DP, distinct from the producer's simplex-vertex routine.

## Limits

All compute/edit prices here remain declared zero and uncalibrated. The two
worlds and the independent reference packet are finite, disclosed research
inputs. This bundle supports neither a general NDU optimum nor a live market
profit claim. Rust owner crash/recovery qualification, new B49 partition-repair
experiments and later checkpoint refreshes belong to their own exact source and
execution records.
