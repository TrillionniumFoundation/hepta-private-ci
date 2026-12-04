# A precise weight-editing limit: endpoint, first-hit and ever-hit channels

**The current fit53 output decoder cannot represent general upper/lower
ever-hit probabilities, regardless of how its existing weights are edited.**
The reason is a fixed output identity, not optimizer failure: it produces one
scalar p, with terminal scores `1-2p` and `2p-1`. If interpreted as two hit-event
probabilities, they are constrained to sum to one. With Reset, an upper and a
lower boundary can both be hit during one episode, and neither can be hit.

This is **not a diagnosis that the current endpoint decoder is wrong**. The
actual trained checkpoint explicitly predicts `sign(X_deadline6)>0`; those two
labels are complementary. Replacing that target by a first-passage target
would change the task. This experiment identifies where future weight-space
programming must ask for a typed state/output extension instead of searching
the existing parameter space.

## Fixed inputs and exact scope

The original trained checkpoint is `608e4f54…cb937`, the frozen synthetic
reference packet is `776d8403…cb6b7`, and the only schedules are the already
exposed old `IID/0` and `OOD/0` pair. No new schedule, TRAIN64 representation,
fresh64 response, policy forward, fitting step or parameter edit was used.
The 31 active plus two refractory states form a finite CTMC, not a continuum
diffusion or an authenticated market model. A hit is an active-to-refractory
jump, distinct from crossing coordinate zero or issuing sensor REPAIR.

Each stored nonnegative off-diagonal F64 word is interpreted exactly as a
dyadic rational; the diagonal is replaced by the negative exact exit-rate sum.
The certified probabilities concern this declared row-conservative generator.
Original literal F64 matrices are preserved in `output/GENERATOR_WORDS.json`.
Their tiny nonzero exact row sums are explicitly measured, not treated as zero.

## Results at the fixed deadline

The table rounds displays only. `output/RESULT.json` retains full outward
rational endpoints. Time in the old IID case totals 2.0; OOD totals 6.25.

| Generator / old schedule | P(neither hit) | P(both hit) | P(upper ever) | P(lower ever) | Smallest possible maximum error of any complementary pair |
|---|---:|---:|---:|---:|---:|
| Learned / IID | 0.4907027204 | 0.0100263897 | 0.3026497748 | 0.2166738946 | **0.2403381653** |
| Reference / IID | 0.4895375590 | 0.0062256685 | 0.3047440025 | 0.2119441070 | **0.2416559452** |
| Learned / OOD | 0.0974568012 | 0.2370310864 | 0.6466323139 | 0.4929419712 | **0.0697871426** |
| Reference / OOD | 0.0969117752 | 0.1996203342 | 0.6385558890 | 0.4641526699 | **0.0513542795** |

For the four joint cells `(neither, upper-only, lower-only, both)`, exact event
algebra gives

    P(upper ever) + P(lower ever) - 1 = P(both) - P(neither).

The exact minimax error over all pairs `(p,1-p)` is half the absolute value of
that difference. All four fixed-deadline differences exclude zero by wide
margins. IID has too much no-hit mass for a complementary pair; OOD has more
both-hit than no-hit mass. The direction reverses across the two schedules.
This is an output-family impossibility result for these particular new event
targets, not merely a failure of one existing checkpoint prediction.

Both-hit and no-hit being possible alone would **not** prove impossibility at
every fixed input: they could have equal probabilities. The actual interval
test resolves that distinction here. For the whole horizon family the limit
T→0 already rules out complementary unconditioned ever-hit probabilities.

### First passage and endpoint are different again

On learned IID, first-hit probabilities are upper 0.2957938767 and lower
0.2135034029, with no hit 0.4907027204; endpoint-positive probability is
0.5702092836. On learned OOD the corresponding first-hit values are
0.5466588321 and 0.3558843667, with no hit 0.0974568012; endpoint-positive is
0.5118427625. Neither first-hit nor ever-hit probability can be relabeled as
the endpoint posterior.

Making both refractory states absorbing computes the first hit. Removing
forbidden event edges while retaining the original diagonal computes no-hit
survival. Persistent two-bit flags compute the joint ever-hit law through
subsequent recovery and reinjection. All these constructions were evaluated
on both generators, both schedules and all seven prefixes: 28 fixed cases.

For a first-hit-winner probability **conditioned on some hit**, a complementary
scalar is appropriate when the conditioning event has positive probability.
Unconditioned first-hit forecasting must additionally retain no-hit mass.
See the explicit cross-reference wording clarification in [ERRATA.md](ERRATA.md);
the sealed original theorem was not rewritten.

## What a native weight-programming subsystem should infer

An agent should first bind the target event type. Existing weights can improve
a predictor within its declared output family, but cannot break a decoder
identity imposed by source code. A proposed ever-hit application needs two
persistent hit flags in the Markov state or a proved sufficient substitute.
With latent hits, this generally means a belief over physical-state × flags,
not two observable Boolean inputs pasted onto the existing feature vector.
Four joint-cell outputs preserve joint consistency; two independent marginals
alone do not recover the joint law or guarantee a sufficient future filter.

This structural test can prevent futile optimization for an unrepresentable
target. It does not establish that expanding this model improves endpoint
accuracy, NDU, cash utility, generalization or live trading outcomes. No
production admission or Runtime owner change is proposed in this archive.

## Two arithmetic implementations

| Qualification | Actual result | Mechanism |
|---|---|---|
| Primary | 146 / 146 PASS; 14.3028 s wall, 14.2777 s CPU | 512-bit outward integer uniformization; full 132-state flags, edge-killed laws, first-hit absorbing and endpoint operators |
| Independent readback | 350 / 350 PASS; 8.4050 s wall, 8.3224 s CPU | 120-digit FLOOR/CEILING Decimal; removes hit states to form 31/32-state survival subgenerators; reconstructs joint cells independently |

The independent checker imports no producer or original generator source.
It independently bit-decodes F64 words, reconstructs reference generator bytes
from the frozen physical parameters, verifies the learned generator against
the actual checkpoint, and requires every independently computed interval to
be contained in the primary exact interval. This is a second implementation,
not a second model evaluation. The primary additionally cross-checks SciPy
exponentials; its tolerance is only diagnostic and supplies no strict proof.

The widest primary vector-component interval is below `2.775e-29`.
The exact literal-to-conservative schedule-semigroup perturbation bound is at
most `2.279e-16`, separately from the floating-point exponential implementation.
The largest SciPy diagnostic distance outside the much narrower exact band is
`1.621e-14`. No F64 exponential or full-policy machine-error certificate is
claimed by those comparisons.

Sources and inputs were frozen before each execution. The primary PLAN SHA is
`2a41e755f3df29b137e8268061b026701d0954154ac1f211d45e30e6475eb6df`;
RESULT SHA is `8983f0ef14bdc485169a584b2536b568a23f8785ed09a21e2e42d3946651d81f`.
The independent RESULT SHA is
`53de3574715b3431eb0d692371418ff81a968ee9871b7f9a1b425cfee84e3a96`.
Both actual executions exited zero with no stderr. There were no discarded
scientific runs; the only post-result correction is the wording note above.

## Reproduction and source identity

`PLAN.json` and `independent/PLAN.json` retain their original absolute input
paths and byte hashes. The publication's `INPUT_MAP.json` maps those files to
archived copies, so an independent environment can relocate inputs without
pretending the original plan bytes changed. `verify_bundle.py` is read-only and
checks every published byte and this mapping without executing the scientific
entry points. The original `run.py` scripts are exclusive-output supervisors:
they must not be rerun in the archived completed directories.

The native and Python decoder source excerpts are complete pinned source files
under `inputs/`. The generator constructor is also archived unchanged. The
original trained/reference input JSONs are included for complete readback;
they are recovered synthetic benchmark assets, not pocket4 trading data.
All quality, rollback, law and resource limitations remain as stated above.
