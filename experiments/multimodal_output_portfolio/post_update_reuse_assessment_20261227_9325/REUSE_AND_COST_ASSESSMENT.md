# Joint / Direct: reuse and cost assessment after the two fixed updates

Status: design recommendation only. No additional optimizer step, candidate, native session, data release or experiment has been launched for this assessment. The next actual evidence gate remains the separately frozen seven-observation G/R/T/S comparison.

## 1. What the completed runs establish

The Joint run restored the actual saved B2 shared owner, retained the original 23 blocks and kernel, and changed all 16,255 words of the 11 new blocks with one fixed block-normalized step of 1/16. It used 32 native LINEARIZE requests and 8 VJPs, two actual two-row physical graphs, 384 hard payloads, 784 original codec decodes and 70 terminal evaluations. Its full run, including qualification, retention and archive work, took 169.4182865638286 seconds. Parent user + system CPU was 92.424379 seconds; native child system CPU was 0.005492 seconds. These are measured run costs, not isolated gradient or deployment latency.

Direct restored the same starting owner and the same fixed supervision but differentiated its own static15 objective. It changed all 16,120 words in the eight active output blocks; drive, critic, old 23 blocks and kernel stayed byte-for-byte fixed under source guards. It used no native calls, two hard static tables, four extra continuous static parameter points for its two-step-size directional FD, 256 hard payloads, 520 original codec decodes, 12 terminal evaluations and eight actuator reverses. Total wall time was 107.64762800489552 seconds, and parent user + system CPU was 70.671579 seconds.

Joint hard external CE changed from 0.8021760374608686 to 0.8044550327155113. Its updated-weight best constant-static diagnostic was 0.8176315270711256. Direct fixed-static15 hard CE changed from 0.8158459994477358 to 0.8171203397496236; its updated-weight best-static diagnostic was 0.8176203161778458. Thus the two best-static diagnostics differ by about 1.12109e-5; Joint's dynamic external CE remains below both. Static maxima are descriptive diagnostics, not the training objective or a target-reading inference rule.

The two run totals include different qualification matrices. Joint's terminal-only FD and Direct's four full parameter-point graphs are different workloads. In particular, Direct's 45.72269000695087-second interval contains reverse plus four actual model FD graphs; Joint's 17.66946315998212-second interval contains its smooth forward/reverse after terminal qualification. Their ratio is not a fair gradient-speed comparison.

## 2. What can be reused without changing the mathematical problem

A new preregistered finite training phase can load the frozen base, kernel, two development inputs and fixed target/label bindings once. It can preserve the exact terminal definition, normative fee rule, context law, old-block byte guards and one-step proposal semantics. Existing target-cache helpers only authorize their declared finite closure matrix; they must not be silently extended by calling them more times. A new phase needs a separately declared cache/use matrix.

The live reverse API consumes one fresh LiveTape exactly once. Its pullback marks the tape reversed before entering the operators, so a failed partial reverse is not retried. A candidate's continuous forward tape could become the next iteration's gradient tape only while the same native session is alive and only for the exact same owner, inputs, terminal definition and fee identities. After changing parameters, all affected physical/output tapes and native factors must be rebuilt. Completed one-shot jobs closed their sessions; their saved native records are evidence, not reusable live handles.

An already qualified continuous-only graph path exists in run_vector_qualification.py: it executes the original root, common four actuator steps, visible critic/policy, static subsets and eight paid physical endpoints per observation. It clears only serialize/decode/visible_check/compose from the corresponding full enumeration work contract. It does not emit hard media. Its target-free terminal must not be reused as a semantic objective; an extracted training wrapper must bind the already qualified fixed SSE terminal and saved checkpoint instead.

The base input, initial-state and readout calculations depend on frozen old parameters and public embeddings, but Frame and output identities also bind the current actuator owner. Caching these calculations across owner changes needs an explicit reviewed identity/reattachment interface. No existing saved frame should simply be relabeled as belonging to a new owner. The smallest conservative extension regenerates the physical graph for each new parameter state.

## 3. A conditional finite-K matrix

Suppose a new protocol fixes K updates before any outcome, records every parameter prefix and continuous objective, and emits/evaluates the full hard table only at the initial and final states. There are K+1 distinct current-owner physical cohort graphs, with the endpoint graphs shared by hard and smooth evaluation. Every smooth graph has eight fresh C0 linearisations, and each of K updates has eight native VJPs. The two hard-NDU endpoint evaluations add sixteen linearisations.

Consequently the predeclared native matrix would be:

- LINEARIZE = 8(K+1) + 16 = 8K + 24.
- VJP = 8K.
- One-session wire request/response pairs = 16K + 26, including HELLO and QUIT.
- Full hard payloads remain 384, from the two fixed endpoint tables.
- Smooth terminal evaluations = 18(K+1), before any separately registered terminal qualification.
- Original codec decodes = 8 public-input decodes + 768 hard endpoint decodes, plus the actually chosen target-artifact access path. A decoded prior-target export does not imply a new private-source decode.
- The K-1 intermediate physical graphs still pay all actual root/actuator/critic/kernel/physics work, all live reverse work and all evidence retention. Only their unexecuted hard codecs are absent.

For K=1, the native counts reduce to the completed Joint matrix, 32 LINEARIZE and 8 VJP. For K=2 they would be 40 and 16, with 58 wire pairs. These are count formulas, not a launched protocol, runtime prediction, convergence bound or recommendation to use a particular K.

The pinned NativeClient has MAX_CONTEXTS=1024, MAX_COMMANDS=4096, per-command IO 5 seconds, cumulative IO 60 seconds, native CPU soft/hard 20/25 seconds and native address-space cap 128 MiB. These gates remain mandatory. The context and command arithmetic alone would not authorize a long run: memory, wall time, cumulative IO, actual CPU and evidence storage may be tighter. Changing or splitting sessions needs an explicit protocol and provenance record.

If intermediate hard tables are omitted, no claim of intermediate hard monotonicity, best-step selection or semantic improvement is available. Keeping a negative final result is mandatory. A hard-output step chosen after examining intermediate target scores would be a different adaptive experiment.

## 4. Why extra training is not the current priority

The completed finite-table comparison does not establish a dynamic advantage. The parent audit additionally found that, in the fixed updated Joint table, paid continuations were dominated by routed Stop after the original fees. That diagnosis concerns the current saved outputs and prices. Optimizing the same routing probabilities cannot remove such a table-level bound; stronger generated continuations or a different genuinely measured cost/action contract would change the problem and require a new frozen comparison.

A prospective comparison of the already frozen Joint and Direct candidates therefore provides more relevant evidence now than unplanned extra steps. Future work may target generation expressivity, hard text changes, a legitimate static bypass, or measured inference-cost reduction. The existing all-frozen-foundation experiments cannot establish foundation-encoder training, population generalization, convergence to a global portfolio optimum or a runtime advantage from HIA.

Training-side cache amortization is not permission to reduce the inference tariff. The current fees are explicit normative prices, not hardware-time calibration. Faster loading, less evidence duplication or fewer offline diagnostics do not make an already specified online action free.

## 5. Execution resources and preserved evidence

This agent's actual vector, SSE-v3, Joint and Direct durable runs used HeptaRuntime's ROG host and the already pinned Python/NumPy/native dependencies. No Colab or Kaggle job was attempted by this agent in this turn, and no cloud availability or performance comparison was established. The earlier temporary local L1 artifacts lost in the executor rebuild must not be described as preserved raw evidence. The completed SSE-v3 and subsequent actual runs are durably retained on ROG and have published small review packages.

Joint original RESULT SHA256:
2d8049a057567fae41aa18214989318e8bdcc8833c7ad020108a4d9c307b541b
Joint original STATUS SHA256:
3c98647bf9b043eb88edfa1460fae7b7caa2a0fd10bf5b290f7bd3457a5209b2
Joint independent RESULT SHA256:
e6367b163d9a0c0fb2b6ca6cf1470775af299f73bedc62f2c687d193e585b08b
Joint full original archive: 287466778 bytes,
694eef8f238212e8aebf9f01ffce19d0bcf838c51f36e9a6d1d83db3691cf75a

Direct original RESULT SHA256:
483ff79d9ae7aa25a97a75ced23817acd4822db50248e657998dd3033ac43f4e
Direct original STATUS SHA256:
e912e1f6b76a94300b9a0cb43ca152cbf8b3cb4ac93250ac598dca34c245c1ec
Direct independent RESULT SHA256:
8e463379ccf3bccee4dacd454debb2c758c7ef71a940083175b049969febfdf1
Direct full original archive: 197206803 bytes,
2134a4aa4ad26fbdd5e9190495127b04a4e94be462615922f78ce9874a9327b4

The full archives stay at the original ROG job roots. Their published small packages and independent whole-archive readers do not mean the hundreds-of-megabytes raw archives were committed to Git.

Sources for the conditional matrix: frozen Joint run_supervised_once.py, mm4_live_reverse.py (forward consumes admitted actual physical tapes; one pullback per LiveTape), the independently qualified run_vector_qualification.py continuous-only evaluate path, and pinned native_c0_client.py SHA256 1190eef338fe41929130711a5b1f99ce44930c4f865f40f8678dbce5b476f18c.
