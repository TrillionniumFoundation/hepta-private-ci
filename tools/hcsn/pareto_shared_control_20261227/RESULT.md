# Both channels decreased, with small margin progress and many rejected candidates

The one prespecified execution passed **24/24 procedural, numerical and
accounting checks**. It used the frozen feasible target and original initial
parameters, made eight accepted updates, and did not change either target or
algorithm setting after observing the result. The five prespecified source files
and all 22 inherited/new source and evidence identities still match the record.

Evidence: [QUALIFICATION.json](results/prespecified/QUALIFICATION.json),
[TRAJECTORIES.npz](results/prespecified/TRAJECTORIES.npz),
[PROTOCOL.json](PROTOCOL.json) and [THEORY.md](THEORY.md).

## Actual channel changes

| SSE summed over 64 times | Before | After | Relative change |
| --- | ---: | ---: | ---: |
| Margin | 3.894749886307322 | 3.892693339965375 | -0.0528030% |
| Risk | 0.04042437282291203 | 0.03574614479991677 | -11.5728% |
| Total | 3.935174259130234 | 3.9284394847652915 | -0.1711430% |

Each accepted update separately passed both actual Armijo tests and both
resolvable-decrease tests. This closes the narrow implementation question of
whether these two recorded errors can be protected by an actual common-descent
gate in this task. It does not establish strong fitting performance: margin
progress is small and the remaining aggregate error is large.

The fixed retained raw actions and independently replayed 16-step zero-input
trajectory both had exactly zero recorded drift. Each linearized trajectory
remained separated from the upper clipping point; the smallest reported distance
was approximately `1.3718307747`. The proof's smooth-branch premise was therefore
not tested at a clipping equality in this trial.

## Mixing weights and actual line searches

The coefficient `a` weights the margin gradient in
`gstar=a*g_margin+(1-a)*g_Risk`. It is computed from the current gradients, not
chosen as a manually tuned loss weight. Both gradients share only the common
numerical scaling described in the frozen protocol; there is no per-channel
normalization or direction clipping.

| Update | Coefficient a | Accepted alpha | Candidate evaluations | Margin SSE after | Risk SSE after |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0.0625 | 5 | 3.893560335224743 | 0.03774239615037848 |
| 2 | 0.0006866332432675501 | 0.0078125 | 8 | 3.893437383187130 | 0.03744201334441211 |
| 3 | 0.0008369445138140607 | 0.0078125 | 8 | 3.893313931000300 | 0.03714680967824079 |
| 4 | 0.0009762273907994195 | 0.0078125 | 8 | 3.893190105002953 | 0.03685672614634217 |
| 5 | 0.0011051614229639745 | 0.0078125 | 8 | 3.893066024483173 | 0.03657169521874741 |
| 6 | 0.0012243992499974706 | 0.0078125 | 8 | 3.892941801495740 | 0.03629164231935834 |
| 7 | 0.0013345643144202265 | 0.0078125 | 8 | 3.892817540810338 | 0.03601648713979095 |
| 8 | 0.0014362494680417212 | 0.0078125 | 8 | 3.892693339965375 | 0.03574614479991677 |

There were **61 main-training candidate replays, of which 53 were rejected**.
All their losses and individual gate decisions are retained. The local common
descent inequality did not make unit steps acceptable: the first accepted step
was `1/16` and the subsequent seven were `1/128`.

## Negative controls

The pure algebra pair `(1,0),(-1,0)` gave exactly `a=1/2` and a zero combination.
This illustrates first-order Pareto stationarity in the reduced coordinates,
without any global optimality claim.

The intentionally reversed observation derivative was created inside a fresh
forward factory Trace, with actual outputs unchanged. After the correct
derivative function was restored, the proposed wrong direction faced 17 actual
candidate replays. All were rejected and the original parameters were returned.
At alpha one, actual losses were approximately `(7.7447052161,0.1061133050)`;
even at `1/65536` they were `(3.8947536220,0.0404250501)`, both above the original
losses. The negative control's work is included in the complete ledger but not
in the main fitting ledger.

## Recorded work and limits on comparison

| Work | Main fitting | Complete trial with both controls and retention |
| --- | ---: | ---: |
| Sequence passes | 70 | 90 |
| Completed implicit steps | 4,480 | 5,664 |
| Successful-step root function evaluations | 51,972 | 65,706 |
| Local forward Jacobians | 512 | 576 |
| Tangent column steps | 3,072 | 3,456 |
| Retained-nullspace SVDs | 8 | 9 |
| Two-gradient combinations | 8 | 10 |
| Least-squares solves | 0 | 0 |
| Cell pullback/VJP calls | 0 | 0 |

The independent complete count is 83,274 phase-channel calls, four setup cost
inversions and 48 cost-excess evaluations. All 5,664 steps completed, so there
is no unknown failed-step root contribution in this execution. Target generation
and physical-witness replay were not repeated; the exact numeric targets were
loaded from their separately preserved parent record.

For context, the earlier same-target eight-update aggregate Gauss-Newton run
used 1,088 main implicit steps and reached total SSE `0.2930593545`, while
worsening Risk to `0.0713423069`. This trial used more actual step/root work,
improved Risk, and retained a much larger margin/total error. The two methods
change both direction construction and acceptance criteria, so this is not an
isolation of the gate's causal contribution or a controlled runtime benchmark.
It supports neither a speed nor overall fitting advantage for this baseline.

The useful result is specific: the recorded finite task admits a sequence of
actual, jointly decreasing updates under the stated rule. The method remains
known, derivative-based MGDA in a retained parameter subspace. Nothing here
establishes a global Pareto/NDU optimum, strong generalization, real-task quality,
spiking fidelity, multimodal performance or elimination of general deep-network
credit assignment.

## Frozen evidence identities

- `QUALIFICATION.json`: `11cdeb918205d5c6e36c4e8a55cf95d4b739cd897080b8d205ece39a92004bb0`
- `TRAJECTORIES.npz`: `1c37c36788be087a606f371c79060a44cfde386e2a4138a10e5a1e642f566f2f`

This note was written after the single execution. It does not replace or alter
the prespecified source identities in the original result record.
