# State-dependent HCSN routing: retained finite host evidence

The registered experiment passed at source commit
5e67e062ef86a4387b2fbe22c2fa763a354f8c0c. The original protocol is
d31fff39593b0bd3826d87ab7e14a6a7217d0f23 and its samples and thresholds were not
changed. There was one complete scientific run.

## Observed checks

| Check | Actual completed count |
| --- | ---: |
| Cube vertices | 256 |
| Cube edges | 1024 |
| Admission and refusal probes | 8 |
| Low-temperature ideal-expansion pairs | 9 |
| Hard-top1 ideal-jump pairs | 9 |
| Host evaluations attempted / returned | 515 / 515 |
| Local integer evaluations covered by returned outputs | 2060 |
| Independent oracle groups attempted / completed | 524 / 524 |
| Probability evaluations covered by completed oracle groups | 2078 |
| Native FFI calls | 0 |

The four Cells use the actual HCSN preparation and Q24 local coefficients. The
softmax router and the local integer map evaluations run on the host in this
experiment. The physical allowance is 5/(4Q), including probability, mixer and
local rounding. The common ideal-map gain bound is 27/32. A bias edit of 1/1024
is admitted; its same-transition double endpoint is refused and the first
pending endpoint is retained.

The low-temperature examples have ideal output/input ratios greater than one.
This disproves contraction in the declared norm for those examples, not dynamic
convergence in every possible norm. Hard-top1 examples retain the exact
nonvanishing db/Q jump while the input separation decreases. These observations
use the unrounded ideal local map; they are not artifacts of Q24 rounding.

## Costs and caches

Every successful output used the degree-8 positive Taylor interval. This does
not mean the Taylor calculation ran 2060 times: its cache had 8 misses and
2053 hits. The alternating oracle had 15 misses and 2063 hits. Before/after
statistics and the distinction between output-selected orders and actual
recomputations are retained. The original finite-order exhaustion probe accounts
for one Taylor lookup that does not publish a probability.

The complete child process took 826261167 ns of wall time. Its measured child
CPU usage was approximately 0.477706 user seconds and 0.275115 system seconds.
These are the actual cached finite-validation costs. They are not a training
benchmark, an uncached estimate, or a native/distributed speedup.

## Evidence and limitations

STATE_ROUTER_EVIDENCE.zip retains every actual evaluation request and return,
independent intervals, vertex/edge checks, edit outcomes, counterexamples,
complete source packages, source tests, all durable process commands and logs,
and the exact archive verifier/assembly script. The verifier binds 2060 local
integer outputs to their recorded states, coefficients and probabilities,
recomputes the recorded interval-image arithmetic, checks all edge/counterexample
bindings, and derives cache call/miss counts from actual recorded inputs.
It does not rerun exponentials, the qualifier, or native functions.

The original first core-source attempt failed to import because a generated
half_up line was malformed. Its exact source and SyntaxError output remain in
the archive. The repaired core passed 11 tests, and the independent oracle and
journal checks passed 5. A subsequent review correction separates attempted
groups from completed-output counts; uncompleted internal counts are explicitly
unknown on failure. The prior 2c82005 source package is retained and was never
used for a full scientific run.

RECEIPT.json provides exact rational bounds, process costs, source identity,
journal digest and archive digest. MANIFEST.json identifies every archive member.
Finite checks validate this implementation; the separate analytic proof supports
the global bound. Production functional-version ownership, actual H/D/P timing,
HIA softmax, learned feature guarantees, semantic utility, online birth,
distributed coverage and useful-work reward adoption remain separate work.
The old 15360-call scale evidence was not rerun or relabeled.
