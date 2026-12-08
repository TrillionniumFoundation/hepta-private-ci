# Targeted prior-work audit: raw modalities, hidden editing, and scale

Audit date: 2026-12-08 (client date). This is an addendum to `MULTIMODAL_PRIOR_AUDIT.md`; the earlier WikiText report is unchanged.

## 1. What the additional evidence changes

The repository already contains **real image–caption training from raw inputs, independent-corpus audio adaptation at a hidden site, raw-video frontend training, and recorded early billion-parameter training steps**. These are substantive prior achievements. It would be incorrect to describe all prior multimodal work as interfaces or synthetic fixtures, or to describe all prior direct construction as final-head-only. The previously audited WikiText writer is a separate whole-network construction result; the AudioMNIST editor audited here changes a hidden receiver while freezing its head. [I, A, V, B]

The strongest completed records in this targeted set do **not** establish a general quality/time advantage over BP or Transformers:

| Coherent research line | What actually ran | Most useful recorded result | Remaining qualification |
| --- | --- | --- | --- |
| Raw image–caption correspondence | Learned image patches, word embeddings and two shared temporal blocks; RSICD training, external UCM scoring | HCSN UCM concordance 0.60456; shuffled 0.49816 | HCSN–smooth and HCSN–attention confidence intervals cross zero; no all-seed external quality/time attainment |
| FSDD → AudioMNIST hidden editing | 144 receiver weights edited with frozen first layer and frozen trained readout; full-site BP and rank-3 LoRA controls | At 3 s CPU, direct passes the transfer/retention rule in all three parents and exceeds rank-3 LoRA by 2.0139 pp | BP also passes at 3 s and has higher mean target accuracy; no measured quality-matched speed advantage |
| Billion-parameter CREMA-D execution | Recorded eight CPU BP updates of a 1,016,475,200-parameter literal model | Gradient tensors exist for all parameters, finite global gradients, all 117 sampled tensor probes changed on step 1 | Only initialization and step-4 development metrics are published in the inspected recovery directory; no completed cold quality comparison there |
| Raw/pretrained AV frontend qualification | A 110,041-parameter raw-video CNN; separately frozen pretrained audio/video providers plus learned relation heads | Pretrained audio 95.83%; joint AVT 81.71% vs AT 80.09% on historical actors | Video 54.17%, joint improvement CI crosses zero; raw-video CNN also failed; no isolated analytic-core contribution |
| Causal AV I/O integration | Durable READ/RESET state machine and frozen audio/video neural replay | Checked crash/retry semantics, exact addressed content retrieval, historical neural replay | This round performs no new encoder training or raw-media→encoder→core→content inference |

These are five coherent lines, including related follow-ups within each line. This is a **targeted semantic audit**, not a claim that every historical branch has been semantically reviewed. HIA branches are excluded. Sources were selected using `remote-branches.tsv`, then read at fixed commits. The companion manifest pins 51 textual files (285,873 bytes) across eight commits by Git blob SHA-1, SHA-256 and byte count. This audit checks those identities and report arithmetic; it does not rerun the old training or independently recount their binary logits. [M]

## 2. Raw image–caption training and external UCM

Fixed branch head: `93196613f9b1893288b8460688d146596c17ddd3`, `research/hcsn-raw-encoder-confirmation-8559`; study directory `qualification/hcsn_cross_corpus_8559/`. [I]

### 2.1 Actual data and model

After the registered deduplication and caption checks, the stored dataset manifest has **6,308 RSICD train, 742 source development, 964 source test and 2,099 UCM external photographs**. Inputs are 32×32 RGB and original human captions. The word vocabulary is learned only from source training, with maximum size 2,048 and maximum caption length 24. Images are screened using exact RGB and dihedral perceptual hashes at Hamming distance ≤4. This is a near-duplicate control, not proof of geographic independence. Eight normalized external primary captions also occur in source training; the report discloses this rather than treating every caption string as unseen. [I: DATA.json, PROTOCOL.md]

`network.py:8–35` implements a learned 3→64 patch convolution and learned word embedding. It forms four image positions and four pooled text positions, processes both modalities through two shared blocks, and produces separate normalized 32-dimensional readouts. `fit.py` trains **all model parameters** with AdamW, learning rate .001, weight decay .01, batch size 32, gradient clipping at 1, symmetric group-aware contrastive loss, and 512 updates. It uses seeds 371/719/1123 and source-development checkpoints at 32/128/512. This is actual raw-pixel/text joint training, not a frozen external feature extractor or only a final-head solve. [I: network.py, fit.py]

The literal physical mixer uses four groups, four live atoms and one refractory component, a frozen financial transition/price table, repeated transport, and reset reinjection. Its price observations are equity and monetary loss. This is a small finite population law, not an exact infinite-dimensional solution of the general coupled moving-boundary problem. The architecture also passes the full residual hidden stream between blocks:

```python
y, previous, _ = mix(norm(h), previous, law)
h = h + y
h = h + ff(mid_norm(h))
```

The previous boundary is an **additional** wire. The full `h` is another route. Consequently, this successful raw-encoder execution is not evidence for a network whose sole interlayer message is a default boundary. The literal/smooth models have 201,800 parameters; SDPA has 198,720, so literal versus smooth is parameter matched, whereas literal versus attention is only approximately matched in total count. [I: network.py:28–32, population_mixer.py:27–64, SEAL.json]

### 2.2 Completed results and advance gates

The primary score is bidirectional image-weighted pairwise concordance, with ties worth half and same-caption false negatives removed. It is **not** retrieval top-1 accuracy or general semantic accuracy. [I: PROTOCOL.md]

| Method | Source RSICD concordance | External UCM concordance | UCM hard lexical-neighbor concordance |
| --- | ---: | ---: | ---: |
| Literal HCSN | 0.681911 | 0.604563 | 0.513136 |
| Matched smooth price | 0.687760 | 0.602629 | 0.510791 |
| Causal SDPA | 0.681079 | 0.602558 | 0.517237 |
| Source-selected linear paired projection | 0.748546 | 0.640438 | 0.538285 |

The HCSN external improvement over smooth is 0.001934, with caption-cluster 95% interval **[−0.009394, 0.013541]**. The improvement over attention is 0.002005, interval **[−0.012158, 0.018007]**. Both lower bounds had to exceed zero for the registered specific-contribution claim, so that claim fails. On the source test, literal minus smooth is −0.005849, interval [−0.010869, −0.000915]. Shuffled, image-constant and text-constant HCSN external controls are respectively 0.498163, 0.499486 and 0.500255. These controls support actual paired-signal use, while the comparative result does not isolate an advantage from the financial law. [I: RESULTS.json, HARD_RESULTS.json]

The registered time-to-quality gate requires external concordance ≥.60 **in every seed**. HCSN's selected UCM scores are 0.617618, 0.594133 and 0.601938, so it fails this gate. Smooth and attention also fail the all-seed gate. There is no observed common successful endpoint from which to claim an external quality-matched acceleration ratio. The linear baseline reaches 0.640438 and has recorded 43.688 s preparation/fit/selection/confirmation wall cost. It is useful as a strong low-cost task baseline; the source acquisition of the already-existing RSICD RGB cache is outside that total. [I: RESULTS.json, RESULTS.md]

### 2.3 Selection, timing, and exposure

`fit.py` indexes only source train/development rows for optimization and checkpoint ranking. The input NPZ contains all splits, so this is a logical access discipline, not a separately secured test-data service. `confirm.py:seal` records the 27 neural checkpoints plus the selected linear fit before it creates the cold result directory. `cold` checks input and checkpoint identities and then scores the source-test and external galleries. `RESULTS.md` records the pre-confirmation seal commit `ed3d670d8961225001626b0f4ebe220a05da7532`. No test-driven checkpoint selection is visible in the inspected fit/confirmation code. Source selection is adaptive on development, as intended. Hash sealing does not independently establish all prior human exposure; the claim is the fixed procedure and publication record, not an omniscient historical non-exposure proof. [I: fit.py, confirm.py, SEAL.json, RESULTS.md]

CPU budgets 10/40/120 are measured from the training-loop clock and include source-validation work but exclude the separately recorded setup. Reported wall costs add data preparation, setup and cold scoring; source caches and their older acquisition costs are not fully metered. The code chooses the best source-development checkpoint among eligible endpoints, not simply the chronologically latest endpoint. All three arms stop at 512 updates, so the 120-second budget does not imply 120 seconds of additional optimization. [I: fit.py, RESULTS.json]

### 2.4 Existing stronger references and partially completed scaling

A separately evaluated **frozen OpenAI CLIP ViT-B/32** has 151,277,313 parameters, with model revision and file hashes in `pretrained/RESULTS.json`. Its UCM concordance is 0.812228 with the same cached 32×32 images and 0.935737 with native-image input. Recorded model acquisition is 33.053 s wall; setup .549 s; evaluation compute 453.887 s. Its prior training cost is not included, so this is an informative pretrained capability reference, not an equal-training-cost comparison. [I-C]

The follow-up scale protocol adds NWPU training and Sydney external testing, width 96 and three layers, plus a LIF control. It is not merely a prospective file: `scale/SOURCE_BUDGET_30.json` records all 12 architecture/seed cells reaching the 30-second training-CPU rung, with 563–1,282 actual updates depending on the cell and source-development metrics. It explicitly says `test_scores_observed=false`. The inspected folder does not contain completed cold Sydney outcomes or the planned 4,200-second ladder results. Treat the source-training progress as completed, and the new external scaling claim as pending at this pinned head. [I-S]

## 3. Hidden receiver editing on an independent audio corpus

Fixed head: `7dcce23693ad3d8a06283c41acd6715fcdee3990`, `research/hcsn-independent-audiomnist-edit-20261127-e0bf`; directory `qualification/hcsn_independent_audiomnist_20261127/`. [A]

### 3.1 What is trained and what is edited

FSDD is pinned at `26eb9aaf76e81b692f806f9140c2d2777410d7a1`; AudioMNIST at `630d7dab4c040882834de6fa21baf9a60372accd`. FSDD uses all six speakers with recording-index-separated parent/calibration/development/test sets. The parent fit has 2,100 recordings and the old test has 300. AudioMNIST has four calibration speakers, four development speakers and twelve disjoint primary-test speakers, respectively 480/480/1,440 recordings. The additional reserve contains 4,800 recordings from the other 40 AudioMNIST speakers. Source-rate PCM duplicates are checked. The reserve is a distinct speaker cohort within the same target corpus, not a second independent target corpus. [A: PROTOCOL.md, data.json, RESERVE_PROTOCOL.md, RESERVE_CHECK.json]

The frontend is fixed signal processing: mono/resample to 8 kHz, waveform normalization, 256-sample Hann frames, hop 64, sixteen log/filterbank energies and six temporal bins. Thus these are real waveform-derived inputs, but this study does not train a waveform encoder. [A: data.py]

`receiver.py:fitted_parent` initializes the 16×12 encoder and 12×12 receiver from Gaussian random weights, then fits a supervised ridge readout over the resulting physical features. The parent is a **trained random-feature classifier**, not a hidden representation pretrained end to end. The transfer study then freezes that readout, the first-layer encoder and normalizations, and edits the actual **144 coefficients of the 12×12 hidden receiver**. Its first-layer message is only the boundary field `h[...,0]`; own-unit price feedback is local to each receiver. This is a meaningful boundary-interface hidden edit, with a moment-reset table approximation rather than full active-density/refractory-age state. [A: receiver.py:58–84]

The direct solver uses generalized eigenvectors of new/old key covariance to select directions. It estimates a downstream Jacobian by paired forward perturbations of size .018, solves a 16-coordinate regularized local system, caps the proposed update norm at 1.5, and performs a finite-step calibration line search. Repeated updates have rank 12 in the selected matrices. It is forward-only in the sense of avoiding the reverse pass, but it still performs numerical-Jacobian optimization and repeated model evaluations. The BP baseline differentiates the same bilinear-table recurrence, including feedback; rank-3 LoRA trains two factors at exactly that site. Calling this closed-form replacement of arbitrary end-to-end BP would overstate what was solved. [A: fit.py:75–158, receiver.py:5–55, REPRODUCE.md]

### 3.2 Result at the prespecified primary endpoint

Each method gets a measured 45-second process-CPU budget, including its within-budget development checks and its fixed candidate search. The selected model must have development target gain ≥2 pp and old loss ≤2 pp, otherwise KEEP is retained. The primary confirmation requires that same rule for **each of the three parents**, not merely the seed-average score. [A: PROTOCOL.md, fit.py:82–158]

| 45 s CPU method | Target accuracy | Old accuracy | Target gain vs KEEP | Old change | Parents passing both test rules |
| --- | ---: | ---: | ---: | ---: | ---: |
| KEEP | 68.3796% | 88.7778% | — | — | — |
| Direct hidden editor | 78.6111% | 87.1111% | +10.2315 pp | −1.6667 pp | 1 / 3 |
| Full-site BP | 78.4028% | 86.7778% | +10.0231 pp | −2.0000 pp | 2 / 3 |
| Rank-3 LoRA | 77.4074% | 87.2222% | +9.0278 pp | −1.5556 pp | 2 / 3 |
| Wrong-label editor | 67.6157% | 85.7778% | −0.7639 pp | −3.0000 pp | 0 / 3 |

The direct editor's advantage over BP is +0.2083 pp, reported paired speaker interval **[−0.8565, +1.0880]**. The direct advantage over LoRA is +1.2037 pp, interval [−0.5324, +2.8009]. Two direct-edit parents lose 2.3333 old points, exceeding the retention threshold. The mean old loss therefore cannot be used to declare the all-parent primary gate passed. [A: PRIMARY.json]

On the 40-speaker reserve, direct minus KEEP is +9.5972 pp, speaker interval [8.0139, 11.3194], and the additional seed-and-speaker resampling interval is [5.6667, 13.0627]. Direct minus BP is −0.1597 pp, speaker interval [−0.6042, 0.2917]. No reserve score changes the retained model or the earlier old-test failure. This is useful independent-speaker transfer evidence, while retaining the same retention and comparator limits. [A: RESERVE_PROTOCOL.md, RESERVE_CHECK.json]

### 3.3 The useful positive result and the actual time comparison

At **3 seconds CPU**, direct and BP both satisfy the joint new/old rule in all three parents. Direct target accuracy is 77.5463% and BP is 78.4028%; their old accuracies are 87.6667% and 87.3333%. Direct exceeds rank-3 LoRA target accuracy by **2.0139 pp**, with the reported paired speaker interval **[1.1574, 2.8241]**. This is a real narrow positive comparison against that restricted-rank method. Direct updates have rank 12, versus LoRA rank 3, and it does not establish an advantage over full-site BP. [A: PRIMARY.json]

The first common registered joint-quality budget is 3 seconds for direct and BP. Recorded complete measured pipelines average **10.3186 s direct versus 10.1868 s BP**. These totals include shared waveform conversion, parent/key preparation, the stopped optimizer run and sealed-model inference/score writing. They exclude corpus download, Python startup, later reporting and evidence packaging. CPU budgets and measured wall costs differ substantially under the shared host; the 45-second direct wall average being lower than BP's cannot compensate for failed retention or prove a quality-matched speed win. [A: PRIMARY.json, REPRODUCE.md]

`seal.py` hashes all parent/candidate files, source code, data manifest and law table; `cold.py` verifies them and loads the test NPZs in a fresh process. Fit code loads parent/calibration/development only. This supports the recorded logical seal-before-test protocol. The reserve protocol was fixed before primary cold outcomes and reuses already selected models. The source archive's binary scores are available upstream, but this audit did not download/recount those matrices. [A: seal.py, cold.py, fit.py, RESERVE_PROTOCOL.md]

## 4. Actual billion-parameter execution, and a distinct prospective writer

At the same `931966...` raw-confirmation head, `cremad_recovery/` preserves both a repaired dataset record and early CPU model evidence. `PREPARED.json` records 7,442 clips from 91 CREMA-D actors, split 4,984/1,147/1,311 clips. The protocol uses 61/14/16 actors, 72 fixed natural-language candidates, width 4,096, six temporal layers, 32 groups and a shared 256-dimensional readout. This is a closed prompt-gallery task, not open-ended language generation. [B]

The inspected `CPU_LITERAL_EARLY_STEPS.json` records eight actual updates with loss, finite nonzero gradient norm, process/wall time and memory. Step 1 records **1,016,475,200 trainable scalars**, `grad_scalars` of the same size, 117 tensors and 117 changed probes. `cpu_quality.py:108` defines `grad_scalars` by `p.grad is not None`, so the record means every parameter tensor has a gradient array; it does **not** establish that every gradient element is nonzero. Similarly, changed probes are sampled tensor probes, not proof that every dense weight changed. Observed per-step CPU times are 19.57–21.75 s and peak RSS reaches 19,168,540 KiB. These are full-width execution receipts, not a claim based solely on allocating a billion-parameter object. This audit pins the receipts and driver; it does not rerun or independently reconstruct the imported original `encoder.AVText` dependency. [B: CPU_LITERAL_EARLY_STEPS.json, cpu_quality.py]

The published development records are steps 0 and 4 only: NLL 4.278458 → **4.279305**, and top-1 0 → **0.008929** on a fixed 112-example actor panel. This misses the predeclared descriptive 0.05-nat NLL reduction so far. The CPU protocol plans steps 0/4/16, four architectures, all fits sealed before held-actor scoring, and records a separate original accelerator campaign; those planned completions must not be inferred from the early eight-step file. There is no completed cold quality result in the inspected recovery directory. [B: CPU_LITERAL_EARLY_DEVELOPMENT.json, CPU_QUALITY_PROTOCOL.md]

The separate branch `research/hcsn-cremad-billion-local-20261128-e0bf`, fixed head **`4fe813c380cfa05013a39e770b0b75477c547b3e`**, contains one prospective `qualification/hcsn_cremad_billion_local_20261128/PROTOCOL.md` in that directory. It specifies a rank-accounted forward construction of the **actual** six-layer billion-parameter model, with supervised, shuffled, label-free and final-projection-only controls, fixed prefix budgets, rank-16 large-matrix sketches, frozen unsupported physical coefficients and actual dense-scalar/fitted-rank accounting. This is a concrete existing design, so a new proposed whole-model local writer should not pretend to originate it. The inspected fixed directory provides **no completed writer implementation/results**, and its protocol expressly forbids counting all allocated parameters as learned. [B-L]

## 5. Raw video and frozen pretrained AV providers

### 5.1 Raw-video training was real, but failed the content gate

Fixed head `4fe5d7051b61fba47930a8ea37501f5ed971f810`, `experiments/hcsn_video_raw_r2_20261101/`, includes a from-scratch **110,041-parameter 3D CNN** trained on one-second accepted-prefix mouth pixels. It uses 16 selected 48×32 grayscale frames, 288 clips from 24 training actors, four actor cross-fit models plus one full fit, each with 300 AdamW updates. This is a conventional frontend study in the HCSN research program, not a result obtained by an HCSN analytic core. [V: PROTOCOL.json, study.py, results/run002/TRAINING.json]

The valid run002 corrected an earlier emotion-versus-sentence target error; the erroneous run001 was aborted and excluded. On the original six **historically exposed development actors**, valid video sentence accuracy is **28/72 = 38.8889%**, compared with 47.2222% under time reversal and 43.0556% with static repeated frames. Nested training-actor OOF accuracy is 55.9028%. The new AVT relation head scores 71.9907%, versus the independently fitted clean AT head 71.7593%; the difference interval includes zero. AVT Brier is worse by .00554486, interval [.00114103, .00962661]. The video≥90% and positive-increment gates fail. These results are retained negative controls, not new independent-population confirmation. [V: REPORT_ZH.md, results/run002/RESULT.json]

The ledger reports a measured **161.923121 CPU-second lower bound** across nonoverlapping completed child envelopes, including failures and a GRID acquisition pilot. Inherited audio/text preparation, the wrong-target aborted run's full cost, several audits and other activity remain unmeasured. Offline decoding reads the whole media file even though accepted pixels are prefix-limited; a physical observation window is not a qualified one-second online end-to-end latency. [V: COST_LEDGER.json, REPORT_ZH.md]

### 5.2 Pretrained joint AV improves audio, not the registered combined claim

Fixed head `4c33e3707a71a5705ce6ddb40f73cfbe41381196`, `experiments/hcsn_joint_pretrained_av_r2_20261101/`, reuses a frozen official WAV2VEC2_ASR_BASE_960H audio provider and an original-author LRW video provider, plus fixed frontend heads. The newly trained joint models are ordinary C=1 logistic heads over three AT or seven AVT polynomial probability features. The stored training record has 1,152 relation rows, no new provider fitting and no development loading during training. [J: PROTOCOL.json, study.py, results/run001/TRAINING.json]

On the same six historical actors, audio accuracy is **95.8333%**, video **54.1667%**, AT relation **80.0926%** and AVT **81.7130%**. AVT–AT is +1.62037 pp, actor-bootstrap interval **[−2.31481, +4.86111]**. Both the video gate and the required positive interval fail. The record explicitly states `analytic_core_contribution=false`, `external_independent_confirmation=false`, `production_activation=false`, `all_blockers_closed=false`. These are real frozen-pretrained modality results; they do not demonstrate an end-to-end trained all-modal HCSN or an advantage attributable to the He–Xiong operator. [J: results/run001/RESULT.json]

The report's incremental relation work is 6.341840 CPU / 7.21523 wall seconds, with provider extraction/fitting costs separate and prior pretraining unmetered. The training JSON's .0261-second body is only the small-head training body; it is not the whole raw-input pipeline cost. [J: REPORT.md, results/run001/TRAINING.json]

## 6. Causal I/O engineering is an additional achievement, with a different claim

Fixed head `8fac2b5f51255902db92c7a8fad9036a2fa3617c`, branch named `hcsn-v15-raw-av`, records its delivered evidence under `experiments/hcsn_v14_causal_io_20261104/`. Its status is **ENGINEERING_CHECKPOINT_SCIENTIFIC_HOLD**. Durable SQLite actions make accepted READs idempotent and atomic, preserve pending operations through crashes, and make RESET cancel late responses. Exact addressed retrieval returns acquired content and citations or an explicit unknown. These are useful integration properties. The 1,024 intervening-read tests use synthetic fixtures and do not establish learned long-context semantic binding. [E]

The actual neural replay uses frozen historical audio/video feature inputs, with HX 31,430, GRU 32,550 and SSM 29,382 parameters; it is not exactly parameter or time matched. No new encoder is fitted, no raw-media encoder is executed in the diagnostic, and text/image adapters are not trained. The report does not claim a complete raw-media→encoder→core→content inference loop. Recorded 78.695 wall / 50.318 CPU seconds cover checkpoint loading, CPU forward, SQLite and subprocess recovery, excluding raw decoding, encoder execution, capture and original training. Calling this interface-only would miss real neural replay and transaction work; calling it completed raw all-modal learning would overstate it. [E: ACCEPTANCE.json, BOUNDARY.md, RUNTIME.md]

## 7. Scope controls and strict boundary messages

Two branch-name false positives were checked explicitly:

- `e6516717758c2b4e5fe5990011e5e92911bf2ac8` (`currentstate-saved-fullraw`) uses “raw” for complete serialized CTMC/current-state evidence, not raw audio/image training. Its own README remains on spatial-accuracy HOLD. [S1]
- `5e00592415e533bb086db99440a7fc08a5a77220` (`har9-raw-boundary`) contains a sole-boundary UCI-HAR training protocol, but the inspected study directory contains only that protocol. It is prior design work, not a completed six-arm HAR result. [S2]

The currently inspected examples also separate **boundary present** from **boundary sole message**:

| Implementation | Interface actually present | State-law scope |
| --- | --- | --- |
| Existing WikiText model, already audited separately | Entire inter-block output is centered log boundary | Reduced temporal filters and two-point bilinear financial evaluations |
| AudioMNIST two-layer receiver | First-layer output to receiver is boundary only; hidden transfer matrix is 12×12 | Interpolated prices, first-hit field and moment reset |
| Raw RSICD→UCM shared encoder | Boundary wire plus full residual hidden stream | Four live atoms and one refractory component |
| Current `varpro_pilot/source/model.py` | Dense 4×12 `direct` and `boundary` matrices transmit every cell's three moments in addition to boundary-level coupling | Complete finite active-grid and refractory-age law |

The last row follows directly from the local fixed pilot source: `initialize` constructs dense matrices and `forward:118–120` uses `moment @ direct.T` and `moment @ boundary.T`. Its two arms do not impose self-cell blocks. No sole-boundary claim follows from that pilot. A new strict 2+2 full-law variant needs self-only moment matrices, lower→upper boundary connections, zero upper raw-input rows and a terminal head restricted to upper cells; all optimizer/profiling paths must enforce the same masks. This is a concrete architectural qualification task, independent of whether earlier reduced-state boundary-only networks worked. [P, A: receiver.py, I: network.py, prior WikiText audit]

## 8. A precise raw-to-state identification condition

This is a mathematical observation for interpreting the conditional generator compilers, not a claim that representation learning is impossible.

Let a latent one-dimensional process on a known interval have generator

\[
\mathcal L f=b(x)f'(x)+D(x)f''(x),\quad D(x)>0,
\]

with absorbing boundary, reset law, running source and observation/emission map. Suppose raw observations do not fix the latent coordinate. For any increasing \(C^2\) bijection \(z=\psi(x)\), push forward the boundary, initial/reset laws and emission map, and define

\[
\widetilde b(z)=\psi'(x)b(x)+D(x)\psi''(x),\qquad
\widetilde D(z)=D(x)\psi'(x)^2,
\]

\[
\widetilde f(z)=f(x),\qquad \widetilde s(z)=s(x),\qquad x=\psi^{-1}(z).
\]

Then \(\widetilde{\mathcal L}\widetilde f(z)=\mathcal Lf(x)\). Hence a field satisfying \(\mathcal Lf=qf-s\) has an observationally equivalent transformed field satisfying the same discounted equation in the new coordinate. The time of hitting the transformed boundary is pathwise unchanged, as are discounted hitting values when payoffs are transformed consistently. **Proof:** apply Itô's formula to \(\psi(X_t)\), then the chain rule to \(f\circ\psi^{-1}\); pushforward of initial/reset laws preserves the process law under the coordinate change.

Even in the constant-coefficient subclass, \(z=ax+c\), \(a>0\), produces \(\widetilde b=ab\), \(\widetilde D=a^2D\) and transformed margins/reset gaps. Raw labels and such hitting observations alone do not identify the physical latent length scale. Fixing a positive diffusion scale, coordinate origin/boundary and orientation removes this particular affine freedom in the constant-diffusion family; it does **not** by itself establish all other model parameters or a unique raw encoder.

The existing rowwise compiler assumes **fields and known sources on the same identified state grid**, appropriate boundary payoffs, sufficient independent contrasts, and membership in a positive-rate generator family. A learned raw encoder must supply or define that common state representation, and a teacher must supply the required fields/sources. Task supervision can learn a useful representation without making it physically unique. None of the audited audio/image successes magically supplies full-state discounted-field supervision, and the conditional inverse itself does not infer it from raw examples. Conversely, the coordinate freedom is not a no-go theorem against useful finite-task training.

## 9. What to build on next

The best reusable task/evidence design here is the AudioMNIST hidden-site comparison: a fixed real table, exact same-site BP, restricted-rank LoRA, old/new calibration and development, an explicit retention gate, sealed parents, primary new speakers and a reserved speaker cohort. A new conditional inverse or strict full-law method should inherit that comparison discipline. It should not repeat a random-feature head result and label it end-to-end large-model training. The direct editor's 3-second result is useful evidence that a forward-only hidden update can work; its BP and retention comparisons remain active requirements. [A]

For raw image/text, retain the actual RSICD/UCM preprocessing and strong linear/pretrained references, but preserve the distinction between paired above-chance behavior and a significant financial-law advantage. The four-position, roughly 0.2M-parameter result is already a completed starting point. The source-only scale rung and early 1B CREMA-D receipts are checkpoints from which work can resume, not substitutes for completed held-actor or external quality/time curves. [I, I-S, B]

For the strict architecture objective, qualify a complete-law model with only intercell boundary messages before assigning existing dense-moment pilot results to that architecture. Then test performance with a locked common-cost and common-quality protocol. Mathematical closure of the interface can be established separately from an empirical advantage; neither needs to be inflated to stand in for the other.

## Sources and reproducibility

All local source paths below are under `multimodal_addendum_sources/`; `SOURCE_MANIFEST.json` maps every snapshot to a fixed upstream URL, Git blob, SHA-256 and exact byte count. The following are primary repository sources, not web summaries.

- **[I]** [Raw image–caption study at 931966…](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/93196613f9b1893288b8460688d146596c17ddd3/qualification/hcsn_cross_corpus_8559), local `raw_image_text/`.
- **[I-C]** [Frozen CLIP results](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93196613f9b1893288b8460688d146596c17ddd3/qualification/hcsn_cross_corpus_8559/pretrained/RESULTS.json), local `pretrained_image_text/`.
- **[I-S]** [Raw encoder scale study](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/93196613f9b1893288b8460688d146596c17ddd3/qualification/hcsn_cross_corpus_8559/scale), local `image_text_scale/`.
- **[A]** [Independent AudioMNIST hidden edit](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7dcce23693ad3d8a06283c41acd6715fcdee3990/qualification/hcsn_independent_audiomnist_20261127), local `audio_edit/`.
- **[B]** [CREMA-D recovery and early CPU evidence](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/93196613f9b1893288b8460688d146596c17ddd3/qualification/hcsn_cross_corpus_8559/cremad_recovery), local `billion_cremad/`.
- **[B-L]** [Prospective actual-model local construction](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4fe813c380cfa05013a39e770b0b75477c547b3e/qualification/hcsn_cremad_billion_local_20261128/PROTOCOL.md), local `billion_local_prospective/`.
- **[V]** [Raw-video R2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4fe5d7051b61fba47930a8ea37501f5ed971f810/experiments/hcsn_video_raw_r2_20261101), local `raw_video/`.
- **[J]** [Joint pretrained AV](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4c33e3707a71a5705ce6ddb40f73cfbe41381196/experiments/hcsn_joint_pretrained_av_r2_20261101), local `pretrained_av/`.
- **[E]** [Causal I/O engineering](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8fac2b5f51255902db92c7a8fad9036a2fa3617c/experiments/hcsn_v14_causal_io_20261104), local `causal_io/`.
- **[S1]** [Complete current-state scope](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e6516717758c2b4e5fe5990011e5e92911bf2ac8/qualification/hcsn_currentstate/README.md), local `screened_fullraw/`.
- **[S2]** [HAR9 prospective protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5e00592415e533bb086db99440a7fc08a5a77220/qualification/hcsn_har9_20261128/PROTOCOL.md), local `screened_har/`.
- **[P]** Local previously frozen `varpro_pilot/source/model.py`; provenance is in that pilot's upstream/source manifests. This addendum does not modify or newly freeze that artifact.
- **[M]** `multimodal_addendum_sources/SOURCE_MANIFEST.json`, `AUDIT_CHECKS.json`, and `verify_sources_and_claims.py`.

Recheck all downloaded text identities and the numerical claims derived directly from their JSON records:

```sh
python qualification/hcsn_boundary_mechanism_20261208/multimodal_addendum_sources/verify_sources_and_claims.py
```

The check passed for all 51 source files. It does not certify historical execution, every source dependency, prior exposure, or scientific superiority. No original report, historical branch, frozen pilot source, external remote, or training run was modified by this audit.
