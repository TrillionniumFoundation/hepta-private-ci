# Useful memory: frozen follow-up protocol

The previous400-step run preserved lag256 prefix effects with duration-spectrum initialization but worsened byte NLL. This new experiment tests predictive benefit and mixed fast/slow initialization, preserving every negative comparison.

## Data and separation

Training is the exact Alice source:174311 bytes, SHA256 `01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e`. Chapters I-VIII train; IX-X select checkpoints. The old XI-XII test is not evaluated here.

Confirmation is *Through the Looking-Glass*, Gutenberg12:196534 bytes, SHA256 `e40a38f5da841f9fb6acc557355c447b7c2ccb56a208caf5fcf2b05081f14d42`. Official catalog: public domain in the USA, updated2026-06-11. Source identity and chapter boundaries were prepared before model evaluation. All twelve checkpoints/configurations are sealed before the scientific program opens this new book; no confirmation score selects anything.

Whole-book NLL covers every within-chapter next-byte target once with state reset every256 inputs. All short chapters and tails are retained. Twelve standalone chapter headings exclude headers/contents/footer. Prefix tests use128 disjoint within-chapter385-byte windows, ranked by SHA256 of `2961:chapter:offset`:64-byte prefix and320 common teacher-forced inputs/targets. Score64 targets at lags0,32,128,256. Wrong prefixes are the cyclic predecessor in rank order; absent prefixes use the ordinary initial state. Count exact385-byte train matches and identical paired prefixes, without silently discarding them. Raw sources/checkpoints remain private; numeric per-window results are public.

## Models and training

| Arm | Fixed initialization |
|---|---|
| fast_baseline | HCSN width32/layers2, dt[.0001,1], ordinary time weights/biases; prior range_only |
| duration_spectrum | Same HCSN,32 horizons4..256, log-spaced, layer rotation17 |
| hybrid_fast_slow | Same HCSN,16 ordinary fast channels and16 slow horizons16..256; slow set starts16 and rotates17 per layer; slow time weights initially zero |
| gru29 | GRU width29/layers2, same256-byte inputs/outputs |

All time parameters remain trainable. HCSN has25088 parameters, GRU25544 (+1.82%); equal parameter count or wall time is not claimed. Kernels remain pinned to model `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`, config `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`.

Seeds2963/2965/2967;100 updates each; batch8; sequence256; exactly204800 target updates per arm. AdamW lr.003, weight decay.001, gradient norm cap5; mean next-byte NLL trains embedding/body/readout. Identical per-seed windows are verified by byte-level stream hashes. Validation at0/25/50/75/100; smallest mean NLL selects, earlier exact ties win. Step0 selections remain visible as untrained. This longer-context regime is distinct from the old400×64 run despite equal target count.

## Outcomes and execution

Retain all seeds/arms/checkpoints and128 cases at four lags. Report book mean/entropic/P90 NLL, train-only bigram, actual logits and `NLL(wrong)-NLL(correct)` / `NLL(absent)-NLL(correct)`. Positive differences favor the correct encoded state. Descriptive finite-window results have no IID confidence interval over this single dependent book.

Exploratory hybrid goal: positive mean benefit at both128/256, and new-book NLL no more than.01 nats/byte worse than fast baseline, for each seed. Failed goals remain results, not execution errors. No semantic, broad language, four-modal, NDU optimality or wall-time advantage follows automatically.

Prefer HeptaRuntime Colab; scientific budget900 seconds,2 CPU threads,2GiB, cloud contract1200 seconds. If no eligible cloud resource exists, use an isolated ROG CPU environment under the same contract and preserve routing failures. A timeout retains partial evidence and needs a separate declared revision; no scheduled continuation or artificial elapsed-time job.

Primary catalog: <https://www.gutenberg.org/ebooks/12>. Source: <https://www.gutenberg.org/cache/epub/12/pg12.txt>.
