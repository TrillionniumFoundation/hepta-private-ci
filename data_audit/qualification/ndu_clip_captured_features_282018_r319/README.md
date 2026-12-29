# Frozen CLIP image/text feature capture

This archive preserves the completed single encoder run and the independently
recovered physical outputs. OpenAI CLIP ViT-B/32 was loaded once and encoded
eight images and two text prompts once each. There were no encoder or head
updates. Training and validation each contain four distinct image groups and
eight labeled image/text pairs.

## Contents and reconstruction

`INDEX.json` binds the original job, complete-stream hashes, ordered part hashes
and exact native inputs. Parts are byte-preserving UTF-8 slices of two JSON
packages. Concatenate parts in index order without adding separators or newlines.
The `actual` package contains all 18 original outputs, frozen producer intent,
original run record and physical review. The `physical_transport` package retains
18 original file-info and 25 binary-read request/response pairs. Binary outputs
remain base64 inside the package.

| Stream | Bytes | SHA256 |
|---|---:|---|
| actual | 1710808 | 957a5fface923cce98957ce940bda7ea1e696cae25cfcb8550bd4b0307436075 |
| physical_transport | 1078433 | 7e29179d41536aa0b2f506c62976c2e7b40dba7beb225ea80e2c87c20bd89276 |

Use the preserved `TRAIN_FEATURES.json` and `VALIDATION_FEATURES.json` text
verbatim. Reordering or reserializing JSON changes the native input identity.
Exact-word feature archives, selected pixels, prompts, source and package pins,
RNG snapshots and unchanged encoder state hashes remain in the original outputs.

## Interpretation

This is a real frozen image/text encoder-interface result. It does not measure
policy improvement, train the encoder or generate audio/video. Validation supports
the registered single-candidate decision and is not an independent final test.
Follow the [real-capture estimand analysis](../../../experiments/multimodal_output_portfolio/REAL_CAPTURE_ESTIMAND.md)
for the fixed-law pilot and the separate requirements for dynamic control.

Archiving starts no model, head, reference experiment or resource acquisition.
Earlier failures and measured resource costs are retained in the evidence chain.
