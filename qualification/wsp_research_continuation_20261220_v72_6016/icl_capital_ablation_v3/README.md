# V3 public evidence: eight patch subsets and one real sparse Adam arm

Start with [ICL_V3_Same_Support_Comparison_Actual_ZH.md](ICL_V3_Same_Support_Comparison_Actual_ZH.md).

This directory preserves one completed Qwen2.5-0.5B run, all 32 scientific artifacts and both logs, the frozen scientific source/protocol, saved-evidence review (including its first offline schema failure), and a PNG/SVG figure. The raw `analysis/` and `actual_v3/analysis/` paths are retained. The main score remains the original author's prefix-accepting scorer; strict first-line and full-generation alias matching are descriptive secondary metrics.

The full patch scores 103/82/10/92 and Adam 67/65/50/82 across the four formats (each out of 114). Q&A strict-first-line scores reverse the ranking: 26 versus 58. Same support means the same 2,688 editable coordinates; delta norms and total discovery cost are not matched. Historical Claude discovery is separate; this run made zero new editor calls. Neither these counts nor a successful execution status establishes automatic GPT circuit discovery or HeptaTrader profit.

## Reproduce the offline review

With ordinary Python, from this directory, choose a new output directory:

```bash
python analysis/independent_review_v3.py --artifacts actual_v3/artifacts --output local_review
```

This reads saved words, gradients, generations and events; it performs no model/tokenizer/network execution. It deliberately refuses an existing output directory. The saved V2 prompt-token reference is already provided. The optional historical extraction helper requires the separately published V2 source bundle; it is not needed by the review command. `analysis/build_delivery_projections.py` additionally requires private control receipts and is included for projection provenance, not as a public-only reproduction prerequisite.

The figure source is [analysis/plot_comparison_v3.py](analysis/plot_comparison_v3.py). Its saved process used Matplotlib 3.10.8 and NumPy 2.3.5; the actual cloud model runtime is recorded separately in `actual_v3/artifacts/RUNTIME.json`. Choose a new figure output directory if re-rendering. No scientific run is required to inspect or re-render this package.

## Identity and scope

[PUBLICATION_INDEX.json](PUBLICATION_INDEX.json) lists exact bytes and SHA256 for every payload file except itself. The external publication whitelist additionally binds the index. [PUBLIC_SCOPE_AND_EXCLUSIONS.json](PUBLIC_SCOPE_AND_EXCLUSIONS.json) distinguishes public science from private controller/account material. No raw 1.98 GB FP32 model is included: full-model identity is represented by cloud per-tensor manifests, and the actual edited slices and training states are included as raw bytes.

Third-party source notices are retained in `actual_v3/artifacts/SOURCE_EVIDENCE.zip` and `analysis/source_pins/`. The public author source is pinned to commit `82a218c340b4ba32b5f224d552100090cd70a69e`. Git publication is a separate root-owned action; this package does not assert an unobserved remote commit.
