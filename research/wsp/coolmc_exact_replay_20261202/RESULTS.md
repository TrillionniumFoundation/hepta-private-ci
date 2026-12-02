# Exact public Weight-Space Programming replay: completed result

## Outcome and scope

The fixed public transporter network was repaired by changing twelve of its 1,606 existing F32 parameter words. The architecture, input features, action decoder, and environment law were unchanged. Under the complete bounded three-job environment, both initial reachability and fuel-reserve-until-goal probabilities rose from exactly zero to exactly one. Under the original two-job environment both properties remained exactly one. This is a specific pure-parameter repair of a public program. It is not evidence of trading profitability or of a speed or quality advantage over equally informed converged training.

The replay source is commit 8930d112cbbc2bf160e20bd97cd05b6487dfa118, source freeze b195899e7d0ce00b1de998021ce3fbeadd23fac8499bcfea96268deab9c446b5. The upstream COOL-MC tree is 4788369830edb55a2bed65ca9126dab53d3b4139. The original paper is https://arxiv.org/abs/2611.11604. The experiment replays published weights and adds one analytically specified candidate; it does not rerun the authors' LLM generation.

The full paper and public log agree that seed 2 is the model-checking repair example. The paper's separate seed 3 discussion concerns a creation self-check failure. An earlier working attribution confused those cases; that attribution was corrected in the source and protocol before execution.

## What the edit changes

For counter j, the first hidden layer contains h3=ReLU(j), h14=ReLU(j-1), and h15=ReLU(j-2). Six second-layer rows (2,6,7,8,9,17, zero-based) use h3-2h14+h15, an indicator of j=1 on nonnegative integers. Each row receives two coefficient substitutions: column 14 changes from -2 to -1; column 15 changes from 1 to 0. Their combination becomes h3-h14, the indicator of j>=1.

For j=0 or j=1 the edited terms vanish, so the original logits are retained. The remaining counter-dependent hidden rows are inactive for j>=1 on the declared feature domain. The recurrent policy therefore agrees with the old j=1 policy on the bounded domain. This is a finite F32 claim: it is not a proof for arbitrarily large counters.

The complete 6,424-byte baseline image hashes to aa17489c4daed12f92bdd54fa6fd4766c9cf1e51cdce8fb4c9c367ce19728e85. The candidate hashes to d345dbebf4686300abec78c8da25c61e9df981c1d8d930dcf67048920b111aa2. Applying the inverse patch restored all baseline bytes, not only a numerical tolerance.

## Complete results

Both decoders were evaluated independently: the upstream raw argmax with first alphabetically available fallback, and a separately labeled masked-argmax control. Their initial values happen to agree here; their definitions remain distinct.

| Snapshot | Two jobs: reach | Two jobs: reserve 4 | Three jobs: reach | Three jobs: reserve 4 |
| --- | ---: | ---: | ---: | ---: |
| Creation / step1 | 1 | 1 | 0 | 0 |
| Dataset repair / step2 | 0 | 0 | 0 | 0 |
| Published verified best | 1 | 1 | 0 | 0 |
| Twelve-word candidate | 1 | 1 | 1 | 1 |

These are exact probabilities for the pinned finite environment, not sampled episode frequencies. The independent manual transition implementation and restricted interpreter of the original PRISM program agreed on 37,264 state/action pairs in the two-job model and 72,336 in the three-job model.

The two-job graph contains 8,560 states; the three-job graph contains 16,496. Against the published best, every two-job value is unchanged. For each decoder in the three-job graph, reachability improves at 2,697 states and is unchanged at 13,799; reserve-until-goal improves at 2,025 and is unchanged at 14,471. There are zero negative state differences. Initial value one meets the probability upper bound; this does not prove a globally optimal action at every state.

Exact rational value certificates include all states and all 32 model/decoder/job-limit/reserve combinations. Non-goal deterministic cycles are assigned zero by the least-fixed-point calculation; they exist in these graphs and were not omitted. Every value then passes exact Bellman substitution. A further independently structured certificate audit and finite edit-subset ablation are separate follow-up studies, not completed results of this run.

## Native execution and costs

There were 65,984 actual single-state native forward attempts and completions, and the same number of exact dyadic evaluations. Every output word, including signed zero, agreed: zero mismatches. Maximum scaled absolute partial-sum bounds were [9,80,20] for step1, [18,53,40] for step2, [10,39,10] for best, and [10,38,10] for the candidate, all below 2^24.

Actual cached native output words agree on all 8,432 old-domain states with j=0 or j=1. All 16,000 bounded j>=1 states agree with the corresponding original j=1 projection. The union was closed under this projection before evaluation and required zero additional states.

The actual profile was Python 3.12.3, NumPy 2.1.3, Torch 2.11.0+cpu, one native thread, disabled MKLDNN, deterministic algorithms, and round-to-nearest. Before and after execution, all 135 frozen native-file pins and five additional core checks agreed, hashing 584,659,949 bytes including duplicate checks each time.

Measured science CPU time was 15.662550108 seconds; wall time was 52.41296294701169 seconds; peak RSS was 435,937,280 bytes. Timing includes third-party imports and both runtime inventories, but excludes interpreter startup and source preparation. The host was shared; there is no exclusive-host or matched-training speed comparison.

The job made zero backward calls, optimizer steps, external LLM API calls, private Hepta-world evaluations, or BabyAI final-seed evaluations. Assistant analysis and preparation costs were not metered and must not be reported as zero AI cost.

## Evidence and limits

The unique science job was authoritatively reported succeeded with exit code zero, complete durable output, confirmed terminal publication, no timeout, no cancellation, and no log truncation. Its original request, launch metadata, started record, terminal record, witness, and full output are retained privately. The original start-tool ACK response itself was lost in a controller memory reset; later readback of disk launch metadata must not be mislabeled as that original response.

The main RESULT.json is 9,731 bytes with SHA256 2204ba31d192ea68c587d4943ac938cf18628de39142aec4c4f043ac518663bc. VALUE_CERTIFICATES.json is 2,958,290 bytes with SHA256 bbca7c2f0fafddf7f895e5b4bf1927737260bfc63a9bcd4072fd2fcd3a56fc91. NATIVE_LOGITS.npz is 59,641 bytes with SHA256 573001908ede9897d20f915eef291238262eec5610ad658aa576d96efb1f9ba0.

Independent review of the mathematical solver, transitions, decoder, and dyadic argument preceded the science run. Root reviewed the final runtime-pin and native-word deltas before execution. The additional independent review of those final deltas completed after execution and is explicitly recorded as a post-execution review. No retrospective claim of a fully completed pre-execution independent review is made.

Preparation history is retained: a minimal formatter fixture initially lacked the required codex-rs working directory and failed before any model evaluation; a later source-only staging job had UNKNOWN launch outcome and was not retried. The corrected v3 source used a separate directory. The original just fmt dispatcher passed, with these research Python files outside its configured formatter ownership; this is a dispatcher pass, not a claim that Ruff formatted the files. No model evaluation preceded the v3 source freeze.

The twelve-word patch has not been proved minimal. In the three-job property, non-goal states have j<=2, so the six column-15 changes do not affect non-goal logits. This motivates a separately frozen 64-subset ablation of the six column-14 changes. No outcome from that proposed study is included here.
