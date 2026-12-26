# One fresh GPT candidate: complete B outputs and after-only audit reconstruction

**Compute completed; the frozen quality gate failed.** The main-format author score rose 3/114→102/114, while arrow declined4/114→2/114. The original model was restored. No repair, replacement or post-quality-feedback proposal occurred.

Read [the report](B_Fresh_GPT_Actual_Validation_ZH.md), [original result](raw/RESULT.json), [independent audit](analysis/AUDIT_RESULT.json), and [figure](figures/B_Fresh_GPT_Validation.png).

The32 raw science artifacts are original bytes from the same completed remote export. After an environment reset erased temporary local files, they were recovered byte-for-byte. The bound configuration and cloud source match their original prelaunch hashes. Audit v2 and this report are explicitly new after-only reconstructions; they are not claimed to be the lost v1 files. No model, tokenizer, editor or DAG execution was repeated. The regenerated PNG happens to equal the earlier PNG byte-for-byte; SVG is retained with its new identity.

## Repeat the offline audit

Use a fresh output directory:

```bash
python3 -I -B source/audit_B_after_storage_loss_v2.py --artifacts raw --manifest analysis/AUDIT_INPUTS.json --config source/CONFIG_B_ACTUAL_BOUND.json --output /tmp/B_audit_new
```

This uses only the Python standard library. It checks32 original identities,1026 saved-string labels,456 pairs,114 restored saved-token/string identities,2688 exact F32 budget words, saved full-model/runtime manifests,338 forward events,48 saved PPL losses,41 teacher target tokens, counts and the fixed six gates. A consistent audit is distinct from a successful candidate. Full tensors and logits are not locally recomputed. Saved decoding and token boundaries are not freshly tokenized. Ordinary finally cleanup is not a process-kill/device-loss/concurrent-serving atomicity guarantee.

## Repeat the figure

```bash
python3 -I -B source/plot_B_after_loss.py --audit analysis/AUDIT_RESULT.json --out /tmp/B_figure_new
```

Plotting needs Matplotlib and NumPy and verifies the retained audit SHA. It makes no target calls. The audit's new execution timing can differ from the retained timing.

`raw/SOURCE_EVIDENCE.zip` contains the exact six worker modules, model license, public dataset/model metadata, candidate program/support, original support, frozen data and protocol. The actual outer cloud source/config are separately included. `analysis/CHECKS.zip` retains all v2 deterministic assertions. Private account/controller/router data remains outside this public whitelist; its scope-correct projection is labelled as derived. Known support, exposed114, three cumulative editor launches after two transport failures, one candidate, unknown editor token/fee accounting and absence of whole-network or total-cost superiority claims remain explicit.
