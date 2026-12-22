# Fixed-snapshot semantic audit, batch 12: SCAN training and Hepta integration

## Scope and conclusion

This batch reviews 51 previously uncovered research-record paths at commit 22e9f7df460818ba9aaeadd0e08961ca1e81abda, tree 092e11e2f82905aa9703c3b098e97b69be7d5b0f. It uses seven already-covered implementation/result paths as support. All 58 bodies are bound through 14 complete shallow Git trees. No Python, Rust, solver, model, H process or Git ref was executed or changed by this audit.

The retained evidence supports 80 completed Adam updates and 80 completed backwards across eight candidates. The original process then timed out during final base scoring. The separately frozen winning same257 child has a later complete readout: 0/2568 new exact matches and 996/1000 old exact matches. Three official support families selected the original model under the frozen training-CE rule and reused its prior predictions. These are bounded-control findings, not a complete official dev-selected grid or proof that gradient training cannot solve the task.

The new independent numerical check covers the complete paired edit geometry. Both edits change the same 257 coordinates from identical old F32 bytes. Their update vectors have an exactly negative inner product. The direct edit's norm is approximately 131.120606825 times the BP norm; exact rational arithmetic proves the ratio exceeds 100. Their score difference does not isolate optimizer choice. The archive itself preserves that limitation; this review does not rewrite its protocol or result.

Checker 694c5071f863ea5132fe8ca716eba16b21078ac5 (56,350 bytes), result 242c4a68634f9cf9cdaabb1f25043ae50d7ffa0f (14,480 bytes), input map 763c5beef6deae6a5e1e0e541ee738bb12e04305. The checker completed 2,570 checks. This is new record arithmetic, not new training or inference.

## Actual fitter and candidate selection

The actual standalone driver consists of three frozen Python literals followed by the exact reduced_cpu_body.py body. A bounded data-only parser independently reads dictionaries, lists, strings, finite numbers, booleans and None without executing Python. The complete embedded protocol equals both protocol JSONs, the embedded WSP patch equals the saved patch, and the 558-entry embedded source catalog equals SOURCE_IDENTITY.json. The actual process receipt binds the complete standalone source.

The protocol's original WSP raw serialization digest differs from the later sorted saved JSON digest. Full object equality is established through the actual source. The original raw input serialization is not newly recovered merely from its listed digest. Similarly, catalog equality does not confer 558 new semantic source reviews or a new runtime verification.

The reduced driver calls the actual seqgrad.adam_checkpoints, derives three official supports using trainable_and_masks, and adds the separately labeled same257 support. Each family starts from the same parent, runs two learning rates, and preserves two ten-step checkpoints. Source review covers backward, Adam step, gradient masking, frozen-entry guards, counter timing and the selector. Selection minimizes the tuple (training CE, changed coordinates, grid index) over the parent and the two candidates; parent index is -1.

| Family | Allowed coordinates | LR .001 CE / changed | LR .01 CE / changed | Recomputed choice |
|---|---:|---|---|---|
| Full | 803,975 | 0.027689840644598007 / 738,697 | 6.947655200958252 / 757,678 | Parent |
| Embedding and head | 3,079 | 7.832660742224107e-9 / 2,951 | 0.06507460027933121 / 2,951 | Parent |
| New-token row | 128 | 5.234509714568958e-9 / 128 | 5.272717817916828e-9 / 128 | Parent |
| Additional same257 | 257 | 4.202891368265682e-9 / 257 | 4.088267058222073e-9 / 257 | LR .01, ten steps |

Parent CE is 5.234509714568958e-9. The equal-loss new-token-row candidate loses the declared zero-change tie. All four independent argmins agree with family files, frozen selection and stdout. No final-test metric enters this recomputation.

A possible source-reading error was checked and rejected. The seqops-specific seq_grad_generator applies a relative-Frobenius limit, but the actual SCAN scanrefs.scan_generator explicitly requires that limit to be lifted. Missing seqops checkpoint scaling is not a defect in this SCAN driver. Its differences from the official SCAN wrapper are the disclosed selector, reduced grid and independent orchestration; the complete execute_run/require_valid_candidate/scan wrapper was not claimed to run.

Supporting source pins:

- reduced_cpu_body.py: c4954354fcc63b1741dc6b88e1573189a078e64b.
- run_reduced_scan_bp_cpu.py: e7582e97b738672cb58b6570e1f0fcac1423f4b2.
- upstream/weightcode/baselines/fit/seqgrad.py: b10356ea66ca4a5a1cc49a8dcc8224431c9f42c3.
- upstream/weightcode/baselines/fit/scanrefs.py: ffdba0601512317c752447783af2c406c51ecc59.

All are under research/wsp_scan_backprop_comparison_20261221_a467/. Current scanrefs review covers the SCAN specification, method identities, generator and execution-wrapper boundary; unrelated LoRA/regularization branches are not new coverage.

## Completed work and retained failures

The eight trajectory files form an exact cumulative counter chain. Each transition adds ten completed backwards, ten completed optimizer steps and eleven completed Torch forwards over 65 rows. Including parity/base-loss work, the retained total is 90 Torch calls / 5,850 rows. Two completed NumPy experience/parity calls account for 130 rows.

RUN_RESULT remains completed:false, TimeoutError, phase final_score/base. One additional 256-row NumPy batch was attempted without a completion counter. LIVE_PROGRESS, stdout and outer returncode 1 agree. Outer process time is 421.9611664419999 wall seconds and 317.994223 CPU seconds. The original event total is 1187.798413991928 seconds within its 1200-second cap. These scopes differ from the inner pre-archive timer.

The earlier full-grid attempt persisted no complete candidate. Its partial update/backward/forward counts and exact CPU remain null/unknown. Eighty completed updates are a known subtotal, not the campaign's total work. The independent parallel readout preserves 20 completed / 21 attempted calls, 4,848 completed / 5,104 attempted rows, one unknown in-flight batch and no complete new candidate score. Its full-process CPU remains unknown.

That parallel protocol explicitly relaxes the process-external all-family-before-test order while consuming already immutable per-family selections and declaring no feedback into fitting. It should not be represented as satisfying the original global gate unchanged.

All 29 text files enumerated by EVIDENCE_MANIFEST are retrieved and their full hashes and lengths checked. Eight NPZ entries are cross-bound to candidate metadata and historical restoration records only. Their bytes were not newly fetched or reconstructed. The earlier restoration report correctly labels same257 full-test quality unmeasured; a later separately frozen readout supplies its score. Seven unselected candidates still lack complete scoring.

The two denormal diagnostics perform two backwards and no updates, separately from the 80 training steps. Their scalar losses agree while their gradient arrays differ, with a nonzero recorded maximum difference of 4.81482486096809e-35. Training records Torch 2.9.1+cpu / NumPy 2.3.5, denormal flushing on for fitting and off for scoring. Later readout reports NumPy 2.5.4 elsewhere. Those timings cannot establish a strict optimizer speed ratio.

## Exact paired parameter geometry

For each of three tensors, the checker validates shape, F32 little-endian encoding, unique in-range indices, identical old bytes, every old/new word change and the WSP redundant decimal values. Finite F32 values are converted to exact integer-over-power-of-two fractions before subtraction. Squared norms and inner products use BigInt rationals; displayed square roots and cosine are approximate.

The fixed coordinate sets are head.bias index 3; head.weight indices 384 through 511; tok_emb.weight indices 896 through 1023. There are 1 + 128 + 128 = 257 coordinates.

For direct update d and BP update b,

\[
\|d\|_2^2 =
\frac{13998841769305329989941}{147573952589676412928},
\qquad
\|b\|_2^2 =
\frac{50889738714986677}{9223372036854775808},
\]

\[
\langle d,b\rangle =
-\frac{1584462629526699621}{18446744073709551616}<0.
\]

Exact comparison gives \(\|d\|_2^2>10000\|b\|_2^2\). Approximate norms are 9.7396017175 and 0.07427971814, ratio 131.120606825 and cosine -0.1187273661. Bias-only absolute changes are 9.0942536592 and 0.0024015903473. This is not an equal-radius comparison.

The calculation concerns the provided paired coordinate words. Full checkpoint hashes are retained metadata bindings; this audit does not reconstruct a complete checkpoint or evaluate its forward.

## Separately frozen readout

The readout source accepts only the selected child's parameter identity for new forwards, uses the existing same-model base prediction cache and rejects a new base forward through that wrapper. Its full digest matches the process receipt.

All 30 begin/complete events are replayed independently: ten 256-row batches plus eight rows, then three 256-row batches plus 232 rows. Every cumulative counter matches fifteen complete calls / 3,568 rows with zero new base, gradient, optimizer or selection work. Inner and outer elapsed/CPU scopes are ordered consistently. The retained outer process returns zero within CPU300/wall360.

Same257 retains 0/2568 new and 996/1000 old exact matches; new token accuracy declines from 0.8759410695742471 to 0.873791212357217. Prior direct WSP retains 2563/2568 new and 996/1000 old. Integer/rate arithmetic and subgroup fixed/broken values agree. Construction masks overlap and are not a partition to sum.

The three official choices reuse original-model predictions, not three fresh full inference runs. Prior direct-WSP execution is not repeated here. Prediction arrays and raw datasets were not re-scored.

## Consequences for Hepta's requested training architecture

This archive supports the narrow statement that lowering a saturated local supervised loss on a known editable support need not improve missing composition. It does not evaluate global NDU, multimodal action-dependent dynamics, or the requested shared-parameter training system.

The separate core review DEL 380945af9fab2981f595a5ce00cffd7ebb378acb, review 009fef5259d1cfbe7b765b32955070d85ab20f8c, identifies a concrete fixed-snapshot API gap: IndependentModulatorV1 has private fields and getters, but no non-test producer/constructor in its complete defining-module closure. Four actual constructors are test-only. A safe external production caller has no API to construct its first legitimate instance. Exporting arbitrary values plus a nonzero digest would bypass the missing owner-derived feedback contract and is not an adequate repair.

That review distinguishes shared features from shared trainable parameters, numeric projectors from raw multimodal codecs, externally applied selected actions from an internally integrated generation transition, and owner-bound tabular terminal training from neural multimodal training. Actual owner-derived terminal fitting exists; this is not a claim that the repository has no training.

The required implementation evidence must connect encoded input, action-conditioned forward state, actual shared-parameter updates and one fixed global root-mixture NDU. The SCAN CE selector is not that objective. Support, radius, semantics, supervision and query exposure also matter when comparing direct editing with training.

STRONG-BASELINE-SCOPE therefore remains open: complete predeclared dev-selected comparison or a justified alternative; supervision/query accounting; matched radius/cost when claimed; independent admission data; and actual same-objective model evaluation. The source already records those missing conditions. There is no defensible one-line patch to the historical records that could close these experimental or feedback-ownership gaps. No archived source/protocol is changed.

## Coverage and replay

The fixed index advances from 3,661 to 3,712 reviewed paths. All 51 additions are original research records, not new executable source reviews. Recognized changed executable coverage stays 156/156. The complete changed inventory remains 782 paths, with 348 reviewed and 434 pending.

The denominator remains the established chain-derived 15,206 leaves: prior accepted 14,428 plus 778 verified additions and no deletion. This is not a fresh uncapped census of unchanged subtrees. Remaining semantic coverage is 11,494 paths, including 11,060 unchanged-subtree paths without established review. The source manifest and serialization checks do not reduce that denominator.

To replay the bounded arithmetic, fetch the input map and its 58 blobs, load integrity helper ecfc9c63df9f85c23432d86c4249f37f9a4b88d6, then call checkScanTrainingSavedEvidence(blobs, integrity). Compare the complete structured result to 242c4a68634f9cf9cdaabb1f25043ae50d7ffa0f. The delivery also includes the complete shallow-tree input, existing checkFixedTreeLeaves implementation, and a separate prior-to-new coverage increment checker.

No model run, native qualification, binary recovery, historical result rewrite or new runtime authorization is implied by this replay.
