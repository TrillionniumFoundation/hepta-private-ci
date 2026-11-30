# Current ScaleNet: direct readout edits and original-objective training

This is a **draft scientific execution bundle**, not a report of a successful current-checkpoint experiment. It integrates separately qualified helpers with an owned two-phase driver. It has not loaded either original private checkpoint, allocated a GPU, or measured a current-model gain. `entry.admit` refuses the draft before importing Torch. A frozen source closure, an actual GPU numerical-profile smoke, the whole-input transport smoke, and the external owner qualification are prerequisites for an actual run.

## Scientific question and scope

The current ScaleNet performs six-direction cross-modal retrieval. Its frozen 30-tensor state has 1,047,612 F32 words, including 17 parameters and 13 buffers. The direct method changes only `center` and the three `head.*.weight` tensors: 3,264 F32 words. It uses the original encoder's cached features, an affine CCA readout construction, and a common orthogonal alignment. It does not update the encoder or call backward. This tests whether readout geometry and centering account for a measurable portion of the current model's end-to-end deficit.

The two original parents are fixed in `vendor/model_assets.py`, including the complete checkpoint SHA, the original `binding / selected_step / model` wrapper, selected steps 2638 and 2666, and the exact 30-tensor layout. No new parent is chosen after observing results. The full and noprice parents were separately trained: their comparison is not a same-parent Call/Put causal ablation. The distinct renewal-policy research model has Belief, Continuation Q and NDU semantics; this retrieval study does not claim to test those components.

## Panels and comparisons

`panels.py` preserves the original one-dimensional NumPy index containers and image groups. TRAIN contains 2,048 sampled groups from indices 0 through 5,999. DEV contains indices 6,000 through 6,999 with one fixed caption per group. Historical HELD contains indices 7,000 through 7,999 and all 5,000 corresponding captions in each caption view. Groups are disjoint. This HELD panel has been observed previously, and original preprocessing decodes the complete source dataset before selection. The gate prevents HELD model forwards and metrics before selection; it does not claim the data bytes were never read or that this is fresh confirmation.

Each parent has eleven fixed direct arms: KEEP, CENTER, HEAD, JOINT, JOINT_MINIMUM_GAUGE, three shuffled-pair controls and three norm-matched random controls. JOINT is the prespecified primary direct arm. The minimum-gauge arm is a numerical experiment; real-arithmetic equivalence does not imply F32 bit identity.

Training uses the original objective function and three fixed seeds. Centers-only, heads-only and centers-and-heads trials each run 512 AdamW steps on cached TRAIN features, retaining steps 0, 32, 128 and 512. Full-parameter training uses the original cached-gradient procedure for 128 steps and retains steps 0, 32 and 128. Both retain the original objective and F32 readout operations. All three seeds remain in the report. These schedules are not asserted to have equal compute cost: actual phase costs, forward counts, gradient work and quality at retained checkpoints must be reported separately. A quality-versus-cost comparison does not become a matched-budget claim merely by comparing the final snapshots.

## Two-parent selection barrier

Phase A runs all TRAIN and DEV work for one parent. There are 56 committed DEV records per parent, including twelve step-zero records that reuse KEEP only after exact word comparison. Forty-four scheduled DEV metric calls remain. Full-training records are published only after the original 30 tensors and temporary modes/hooks have been restored. A complete parent seal requires every trial and every original-state restoration to finish.

Both Phase A runs must finish before either Phase B. Phase B reads the complete original observation packs and their separately pinned packaging receipts, recomputes the selections, checks the common source/protocol/panel/numerical-profile commitments, and writes and reads back the global DEV seal before its first HELD forward. Each training family and seed selects its maximum original DEV `mean_r10`, with the earliest retained step winning an exact tie. Each parent then reports exactly 23 prespecified HELD arms: eleven direct, nine head-training and three full-training arms. HELD results never select a new winner.

The internal `RESULT.json` and `PACKS.json` are not external owner authority. The enclosing controller must authenticate both original Phase A job identities, terminal success, exit code zero, child reaping, process cleanup, complete costs and complete artifact fetch before it can authorize either Phase B. A still-owned allocation may be reused for Phase B with its authenticated lease intact; final allocation release is a separate lifecycle event with its own receipt and cost. The controller supplies a canonical, source-bound two-parent admission that this driver checks before reading either parent pack. Linux process controls qualify the supervisor mechanics; authenticated provider transport, whole original inputs, actual GPU numerical qualification and final release remain prerequisites for an actual study. A late nonzero process exit overrides an earlier internal `COMPLETED` receipt.

## Failure evidence, state restoration and costs

The owned store retains each returned embedding and ranking array before the next operation. A failed third ranking call therefore leaves the first two completed ranking returns and all earlier work available; failed or unresolved work is not entered as zero. Arrays use complete-byte SHA commitments. Nonfinite failure outputs may be preserved, but cannot be admitted as candidate parameters. Output creation is exclusive, files and ancestor directories are synchronized, and committed selection dictionaries are immutable copies of live counters.

Direct evaluation temporarily installs only the four readout tensors and checks all 30 original tensors on restoration. Full training and full-state evaluation preserve protected buffers, modes and relevant random state. Every snapshot is retained before acknowledgement. There is no production promotion path in this bundle.

Observation, weight and causal outputs use three separately bounded, uncompressed ZIP packs. Each whole pack and every member are verified. The per-pack ceiling is 32 MiB; arrays, metadata, file counts and event streams have additional limits in `owned_io.py`. Capacity estimates are not a substitute for an actual complete run. Failures preserve their bounded original prefix.

The soft 3,000-second CPU and wall budgets start at entry before admission and profile checks. They are cooperative and are not hard preemption. The external owner must provide a 3,300-second process deadline inside a 3,600-second job budget, with cleanup and complete fetch. Nested inclusive phases, exclusive child-subtracted phases, encoding, packaging and whole-process owner costs are distinct; their totals must not be added twice.

## Historical paired report

`paired_report.py` reads both complete Phase B observation packs and original packaging receipts. It retains all 46 original HELD metrics and all six direction arrays per arm. Its three fixed comparisons for each parent are JOINT minus KEEP, JOINT minus the average of all three selected centers-and-heads seeds, and JOINT minus the average of all three selected full-training seeds. Original six-direction mean reductions remain separate from per-image reductions; no bit-equivalence is assumed.

The report uses 2,000 shared PCG64 resamples of 1,000 image groups with fixed seed 20261130. The percentile range is a descriptive range conditional on the historical gallery, fitted candidates and training seeds. It is not fresh significance or a confidence-coverage guarantee. Both Phase B packs must retain byte-identical copies of the original Phase A RESULT/PACKS/PROVENANCE records before any Phase A cost is counted once. External provider/process/fetch costs remain unauthenticated and null until the controller supplies the original owner chains.

## Qualification already performed

Nine local controls of the new driver passed using Python 3.12.14 and NumPy 2.3.5, without Torch, private data, model calls or allocations. They exercise panel identity, complete two-parent DEV selection, failure-prefix retention, candidate and pack tampering, directory durability, immutable seals, cost nesting and entry-budget origin. The complete original local record and log are retained in `evidence/driver/`.

Three local manufactured whole-pack reporting controls passed using the exact current Store, panels and selection source. The original sources, log and measured waited-child costs are retained in `evidence/paired/`. The imported scientific helpers retain their separate immutable source commits and actual control evidence in `DEPENDENCIES.json`; their original code is copied byte for byte. In particular, the exact-wrapper model-assets revision passed five official CPU controls. None of these controls is an original-checkpoint scientific result.

To execute only the already specified public controls from this directory:

```sh
python -B -m unittest -v test_owned_study.py test_paired_report.py
```

No actual scientific configuration, private input, credentials, provider identity or model bytes are included in this repository. The draft protocol cannot be made executable by filling in invented hashes or treating a manufactured control as a GPU smoke. The remaining qualification and owner-chain work must produce actual original receipts first.

Four short Linux owner controls passed once, including six actual observed children: the production -B worker, exit7, timeout, an exited leader with a remaining descendant, and manufactured pidfd/wait-receipt failures. The original log, full process-cost observations, and exact Runtime244 source mapping are retained in evidence/owner_barrier/. A separate pair of controls called this actual patched Study.phase_b and its actual admit_parents method: missing admission, wrong admission SHA, and an original outer exit1 all refused before pack opening, model preparation or HELD caching. These controls establish mechanics and rejection order under manufactured receipt data; they do not authenticate a real provider response or qualify a GPU run. The complete original control sources remain at PR7639 and the integration/evidence sources at PR7640, without rerunning either original control set.
