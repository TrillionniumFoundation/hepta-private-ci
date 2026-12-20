# Exact F32 realization: retained pre-query failure

## Result and evidence

The single normal GitHub Actions run 50559105032, job 156005322888, did not reach the exact-bias query. Its scientific process exited 1 at runner line 812, `fresh baseline strict-law and content exact`. The stored verification and receipt are incomplete and noncommitted. The accepted checkpoint remains `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`; there is no new candidate checkpoint, decision, retained-development tree, or infeasibility result.

The normal artifact 17341594019 was obtained only via the GitHub artifact connector and its returned file reference. The exact ZIP is 7,258,602 bytes, SHA256 `98943b9df93ac175a3919cbfdd1974b3443020467649f4b88ac31178b9796404`, now Git blob `4ec3fbe16132c0e22f627c83d4ba02715c13ff59`. All 48 ZIP members passed CRC and safe-namespace checks. They expand to 12,030,800 bytes: 35 scientific prefix files totaling 11,783,245 bytes, plus 13 carrier files. The scientific manifest correctly describes 34 originals plus itself, and explicitly does not claim the expected 87-file success shape.

The independent reader performed 2,141 saved-data checks. It verified the scientific manifest, receipt prefix ledger, collector ledger, exact frozen source and INPUT, the incumbent checkpoint/layout, the old failed59 archive and consumed member pins, all 1,216 old/new payload segments, and the stored differences. It did not import any submitted source or model, recompute a codec score, call exp/log, invoke an inverse, generate a candidate, or dispatch a workflow.

Primary originals: verification `84879c297129596b37b80ea810a8a57996bf1bd3`; process receipt `0a864f3f6127b9499252a13f4789a180a25a3470`; scientific manifest `56a099bcd940a974a17de23c2459430a34866a59`; collector `b2bf60d341a495fdf776321e9a63aac618b2e8f8`; exact normal job log `d38b291416ac9e8d75c7f797ac9763a2b45cfc72`. The complete data report is `27fea450596ece8cc681688df8bb14b16d7f2550` and reader is `e4e24b7a906547b6903c2ada7ecc03f74812828c`. Per-member computed Git identities in the transport report are not assertions that each binary member was individually published; the complete ZIP is published.

## What actually ran

The fresh baseline made 8 initial-state, 72 policy, 64 advance, and 608 head entries and returns. It saved all eight baseline trees and bundles, strict interval input/report, and uniform-content report before the equality guard failed. Inverse entries and returns are both zero; BP/autograd, initializer, encoder, and policy-search counts are zero. This is neither a failed search over the 64 pairs nor proof that the residual is unrealizable.

The normal job log records exit code 1 for both the scientific-service step and collector. The collector nevertheless saved a complete, verified failure prefix and always-upload preserved it. Its final workflow environment records `SCIENCE_OUTCOME=failure` and `COLLECT_OUTCOME=failure`. An Actions step's continue-on-error conclusion must not be substituted for either shell exit status or scientific completion. My early shorthand that the shell step succeeded is withdrawn here.

## Exact retained differences

The same complete incumbent checkpoint and layout were read in both runs. The same five inference/helper/interval module originals and the same frozen bank identity were admitted. Old and new train-bank receipts are exactly equal, including eight train packets, no model-facing eval packets, and 925,649 derived input bytes.

All 72 saved public-state vectors differ; 26 saved policy probability vectors differ; exactly 3 integer-count vectors differ. There are 44 changed canonical leaf counts and 3 changed Q32 rewards. The early guard failed all three comparisons: strict interval report, content report, and interval-input bytes. This is not a harmless report-metadata mismatch.

All 608 head output hashes and pre-innovation head argument vectors differ. Text, image, and video each retain all 152 payload byte strings and saved quality values unchanged. Audio differs at 72 of 152 payloads, including their saved quality and feedback. Across 2,432,000 PCM words, only 91 words differ, each by absolute value 1; the fixed 44-byte WAV headers match. This observation does not identify the precise numeric backend responsible.

The three integer-count changes occur at two contexts:

| Context / node index | Old counts | New counts | Observed probability ordering |
|---|---|---|---|
| P08_25 / 0 (root) | [3,2,3,2,6] | [3,2,2,3,6] | Old audio/video probabilities tie; new video exceeds audio. |
| P12_05 / 7 | [3,2,2,3,6] | [3,2,3,2,6] | Old video exceeds audio; new audio/video tie. |
| P12_05 / 8 | [3,2,2,3,6] | [3,2,3,2,6] | Same ordering change as node 7. |

The policy's exact rational Hamilton allocation uses index order at an equal remainder. Thus these saved ordering changes are consistent with the observed audio/video allocation swap; this is a statement about saved words, not a replay of the actor or an attribution to a particular instruction set.

Direct exact rational subtraction of the two saved CE intervals gives new-baseline minus old-baseline CE approximately -6.381735050395166e-8. Including the two Q32 reward errors gives [-6.405018114760553e-8, -6.358451986029779e-8], still strictly negative. No exponential or logarithm was reevaluated. This environmental baseline change cannot be treated as the proposed shared residual's gain or loss: the residual was not queried or applied.

## Earliest observed divergence and runtime limits

Every root h0 differs. Between 11 and 16 of its 16 F32 words differ per context; the largest root difference is exactly 5/268435456 (about 1.862645149230957e-8). The unchanged legacy-model source produces h0 by four `TF.linear(embedding[m], adapter_w[m], adapter_b[m])` calls, four tanh calls and masks, followed by concatenation. The bank loader constructs the embedding from fixed saved F32 words and supplies the same all-present mask. Hence the earliest retained divergence is within this initial-state path, before feedback, actor allocation, any proposed bias edit, or a new encoder forward. No pre-tanh intermediate was saved, so these bytes cannot separate affine-reduction differences from tanh differences.

Both old and new runners set parameters `requires_grad_(False)`, one Torch intra-op thread, one inter-op thread, and deterministic algorithms. Both report Torch 2.14.1+cpu and Python 3.12.3. Their Python binaries/builds differ: old reports Dec 15 2026 / GCC 13.3.0 and an 8,014,048-byte resolved executable SHA665275d9...; new reports Sep 26 2024 / GCC 13.2.0 and a 17,744-byte resolved executable SHA2ce74da5.... These differences do not by themselves prove the cause of the numeric divergence.

The old 501-byte actual runtime record does not contain CPU model, Torch build/MKL configuration, loaded library identities, matmul precision, MKLDNN precision, or effective backend-mode values. It records only that the source did not change numeric backend modes. Its external 2,971-byte runtime lock is pinned as SHA d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623, but its body is not present in the consumed failed59 archive or this audit. Those missing fields stay unknown.

The new actual record reports Intel Xeon Platinum 8573C, Torch CPU capability AVX512, MKL 2024.2, MKL-DNN 3.12.0, OpenMP, and a fixed downloaded Torch wheel SHA5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f. It still does not record effective matmul/MKLDNN FP32 mode values. Same package version and deterministic execution do not establish cross-environment bit identity.

Before importing the scientific model, the new process observed real cgroup values memory.max=1,073,741,824 bytes, memory.swap.max=0, cpu.max=100000 100000, affinity [0], and nice15. Failure was not this admission check. Process receipt CPU/wall are 11.733782522 / 12.869456572 seconds and process peak RSS is 439,488,512 bytes. The later systemd unit reports CPU12.416611 seconds and MemoryPeak3,407,872 bytes; these are separate recorded observations and are not reconciled into a false aggregate peak. The guard prevents new acceptance under the differing functional realization.

## Minimal further diagnostic proposal, not executed

If ROOT elects a new diagnostic, keep checkpoint, bank, source, masks, train contexts and all backend settings unchanged. First collect the old pinned runtime-lock body and actual CPU/library/precision records using the normal supported path. A separately reviewed finite probe could record only the eight initial states: the four 4-element adapter preactivations and tanh/mask outputs per context, full input/weight words, loaded module identities, effective numeric modes and environment. That is 32 original affine calls and 32 original tanh calls, no decoder heads, no policy, no feedback, no targets, no CE, no search and no parameter update. Both profiles would need explicit independent resource/run contracts; a new environment alone cannot recreate absent old intermediates.

Matching preactivations with differing tanh outputs would localize the observed split after the affine stage; differing preactivations would localize it no later than affine reduction. Either outcome is diagnostic only. No mode sweep, rounding tolerance, alternate seed, weaker baseline equality, relaxed floor, or automatic re-run is authorized by this report. Current accepted weights and the analytic shared-z result remain separate from an unperformed F32 realization.

## Reader/transport corrections

The first local log copy accidentally appended one LF. Its blob fe9204be8d80152c3c5032870c0124e0daed7da7 is retained only as a superseded copy, not a native log. The original connector string was subsequently created directly and fully read back as d38b291416ac9e8d75c7f797ac9763a2b45cfc72; the local native copy was corrected. The ZIP and every scientific member were unaffected. A one-shot attempt to capture the ZIP's base64 exceeded the executor's returned-text boundary before any Git creation; 28 bounded, three-byte-aligned reads then assembled the exact base64 and normal create_blob returned the locally computed Git SHA. No scientific task was retried.
