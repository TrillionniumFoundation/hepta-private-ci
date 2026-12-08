# Independent raw review of six recovered Ordinary endpoints

This bundle preserves the completed read-only audit of the original Kaggle ordinary6 outputs. It does not run new training, evaluation, model forward passes, autograd, or optimizer steps. The source and original failures are preserved as exact UTF-8 bytes.

## Actual result

The v2 audit passed, with REVIEW_V2.json SHA256 `1065ff2cc6599ef6d6f9c1ed666c69e5e8bf6ab15907eab13e3284eaac0165c8`. It verified all 69,127 regular archive members and 11 nested inventories, 22 saved checkpoints using weights_only loading, 10 retained original ancestor payloads, 1,536 formal updates, and 23,040 formal training cases with 92,160 latent paths. The six endpoints each own final evaluation on 16 sources × 15 masks: 1,440 final cases, 46,080 evaluation latent paths, and 23,040 emitted media files. The original four-ancestor qualification adds four updates, 60 training cases, 60 evaluation cases, and 960 decoded media files. Another 88 component-fixture media files were hash-verified only. The audit decoded 24,000 media files in total.

The original qualification reports 37 successful component tests and four ancestor exercises. This audit reads and checks those retained records; it did not rerun their test bodies. All six formal endpoints have 256 actual updates. Runs 16 and 17 report clipping in all 256 updates; the other four recovered endpoints report none. These are retained descriptive facts, not evidence of a new optimizer comparison.

## Exact scope and limits

The recovered runs are indices 3, 4, 12, 16, 17, and 19 of the frozen proper-fitting protocol, covering Ordinary-17/29 × reconstruction_k4, joint_bound_k4, and kernel_cv_k4. These K4 owners have final DEV only. Initial DEV belongs to the still-unavailable K1 owners. The other fourteen original endpoints remain unknown and untouched; this review does not accept the complete twenty-run study or establish Hepta-versus-Ordinary superiority.

The audit independently checks raw saved model tensors, Adam state, checkpoint/history hashes, frozen-head identity, owned seeds/cases, actual codec bytes, observable class laws, and available DEV joint-kernel/Brier/likelihood arithmetic. It does not reconstruct unsaved neural states, scores, or raw gradients. The TRAIN kernel scalar cannot be independently recomputed without the class laws that were not retained; reconstruction TRAIN scalars are aggregated from retained scores, not from a new neural forward. A second live restored instance was not saved, so its in-memory restoration claim cannot be independently replayed from this evidence alone. No global NDU or natural-language/multimodal semantic benefit is claimed.

## Retained numerical audit correction

The v1 audit failed two joint-bound normalized-weight reference comparisons because subtracting a rounded large log-normalizer introduced cancellation. Version 2 uses mathematically equivalent shifted exponentials divided by their sum. The original 5e-11 threshold is unchanged. Original source, v1 failure, both durable jobs, and formatting/AST receipts are included; see audit/REFERENCE_NORMALIZATION_CORRECTION_V2.md. Across 4,446,180 checks, v2's maximum scaled error was 4.778044626618794e-11.

## Reproduction and data location

The standalone audit imports no original neural implementation. It uses Python, NumPy, Pillow, and Torch only for safe checkpoint loading, tensor inspection, and saved-byte arithmetic. The actual audit interpreter was Python 3.12.3 / Torch 2.10.0+cpu / NumPy 2.2.6 / Pillow 13.0.0. This is an independent read environment, not the original Kaggle execution environment, which remains recorded in REVIEW_V2.json.

The original frozen 49-source manifest is `36303c54bf4b34043eabc877824888a3eaa782f99029343a67dddba1e9aa2cb9`; its exact manifest and protocol/input manifests are retained under provenance/. Raw archives and safe extracted files remain at the pinned absolute paths in evidence/original/STAGE_RESULT.json and RECOVERY_RECEIPT.json. They are not copied into this small Git bundle. With that exact read-only staging available, execute:

```sh
python -B audit/review_ordinary6_science_v2.py --output /an/unused/audit-output-directory
```

The audit keeps its original pinned staging root in source. It refuses missing, extra, or altered members and preserves failures. Its complete 1,500-case CSV is retained remotely as CASE_METRICS.csv (861,636 bytes, SHA256 `8aa5bdcc92417412892d091e12f5e8d7fa38f4d99500904bb8976ab25b66ca25`); this small bundle carries exact endpoint summaries and the CSV pin, not a truncated replacement.

This is an isolated research branch from main commit `494689d10dde0883f9140b9ed6c42f1c97833fac`. It modifies no production implementation and is not merged into main.
