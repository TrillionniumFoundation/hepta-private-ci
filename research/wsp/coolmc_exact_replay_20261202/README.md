# Exact replay of an LLM-written policy and a twelve-word continuation edit

This is a bounded reproduction of public artifacts from **Weight-Space Programming of Policies and Their Verification via Model Checking**, arXiv:2611.11604. The upstream snapshot is the complete tree 4788369830edb55a2bed65ca9126dab53d3b4139 on LAVA-LAB/COOL-MC's wsp_verified branch, retrieved on 2026-12-02 UTC. It is not a rerun of the authors' LLM generation.

The fixed cohort comprises the three published RQ3 DeepSeek seed 2 snapshots (creation, dataset repair, verified best) and one new analytically specified candidate. The public seed 2 log contains the 98.387% dataset accuracy / zero property probability / repaired probability one sequence. The full paper explicitly identifies this as seed 2. Its preceding seed 3 discussion concerns a creation self-check failure, a different case. The source log and full-paper repair attribution agree.

## Pure parameter modification

The network has 1,606 F32 parameters, with widths 10,32,32,6 and ReLU hidden activations. Feature 2 is the integer jobs_done counter. Its first-layer rows 3,14,15 compute

h3=ReLU(j), h14=ReLU(j-1), h15=ReLU(j-2).

Six second-layer rows, numbered 2,6,7,8,9,17 from zero, contain h3-2h14+h15, an indicator of j=1 on nonnegative integer inputs. The single proposed edit changes each of those rows' column 14 from -2 to -1 and column 15 from 1 to 0. It therefore substitutes h3-h14, the indicator of j>=1. No neuron, layer, input, decoder, or other weight is added. Exactly twelve existing F32 words change.

For j=0 and j=1 both altered first-layer terms vanish, so every second-layer preactivation and every output is unchanged. Remaining counter-dependent rows 0,1,4,5 have two position indicators, each at most one, minus passenger, minus j, minus one. They are inactive for j>=1. No other second-layer row depends on the counter. Thus over the declared integer feature domain the edited circuit at j>=1 matches the original circuit evaluated at j=1.

The executable claim is limited to the complete fixed PRISM domains with MAX_JOBS=2 or 3 and MAX_FUEL=10. Unbounded-real-counter algebra is not an unbounded F32 guarantee: sufficiently large integers lose adjacent-value distinctions. This experiment does not claim unlimited F32 generalization.

## Independent checks

A direct environment implementation is checked, state by state and action by action, against a restricted interpreter of the actual pinned PRISM source. The interpreter accepts only the source's Boolean/integer guards and simultaneous assignments. A disagreement aborts the study.

The PRISM pickup and drop guards use fixed constants (red and yellow locations), although the model also randomizes similarly named state fields. The latter must not be substituted for the actual guards. Feature ordering is bound to the upstream mapper and run log; action ordering is alphabetical.

Each of four fixed networks is evaluated once per union state through the original BCNetwork class body and through exact dyadic integer arithmetic. The class is extracted from its pinned AST; no LLM client, shell experiment script, or training entrypoint is imported. Its original forward operation order is retained. Every F32 output word must agree, and every scaled absolute partial-sum bound must remain below 2^24. The original class constructs an Adam object, but this study performs zero optimizer steps and no backward call.

We check both the official unavailable-action fallback and a separately labeled legal-masked-argmax control. They are different decoders and must not be conflated. Each of four networks is checked under both decoders, both job limits, and both reachability-only and fuel-reserve-until-goal properties: exactly 32 value calculations. All terminal goals are recognized before an until-condition violation, following the right operand of until.

Between drops, a deterministic policy follows a functional graph. Every stochastic drop strictly increases the task counter. This allows an exact least-fixed-point calculation: non-goal deterministic cycles have value zero; drop branches combine already later-counter values using exact rational probabilities. Every resulting state value is checked by an independent Bellman substitution. Full value certificates retain all states, including counterexamples to any all-state improvement claim.

The union of graph states is closed under the jobs_done=1 projection before model evaluation, so every recurrence comparison uses actual cached native F32 words, including signed zero. The experiment also verifies all-state output equality on counter values zero and one and bounded recurrent equality for counter values one through three. It reports all-state value differences against the original best network, including any negative states. It does not assume that initial-state improvement implies pointwise improvement.

## Budget and interpretation

The one execution uses the existing CPU audit environment with the frozen actual 135-file native inventory and five core file pins rechecked before and after science, with a 180-second H supervisor limit, 170-second cooperative science limit, one CPU, and 2 GiB memory. Caps are 20,000 states per environment, 25,000 union states and 100,000 actual neural calls. There is one analytic candidate, zero optimization, zero new LLM requests, zero private Hepta worlds, and zero BabyAI final seeds.

Process-local BLAS/OpenMP thread variables are one; the actual rounding mode must be round-to-nearest. Timing begins before NumPy/Torch imports; H timing also includes interpreter startup. No exclusive-host speed comparison is claimed.

Source and raw input identities are frozen before any model evaluation. Failure prefixes remain; no automatic resubmission or parameter search follows failure. The baseline, twelve-word patch, candidate and full inverse parameter image are retained with hashes. This verifies restoration of a research artifact, without changing a serving pointer.

A successful result would establish a specific structured pure-weight repair under a public finite environment law. It would not establish market profitability, general autonomous weight understanding, or an advantage over an equally informed converged training method. The separate six-family held-out comparison addresses the latter empirical question in its own fixed task.
