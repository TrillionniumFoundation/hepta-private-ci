# Actual pocket4 checkpoint and training observation

The read-only observation in [pocket4_live_audit.json](pocket4_live_audit.json)
was taken on **December 14, 2026, at approximately 23:42 America/New_York**.
It supersedes the earlier R21 transport failure as the status of pocket4 access.
It is a sequence of stable file reads and process observations, not an atomic
snapshot of the entire machine. No training or trading service was stopped or
started, and no live parameter was changed. Separate bounded diagnostic
processes performed the reads and replay described here.

## Actual bytes and current training status

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Latest source adapter | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| Configured parent adapter | 9,572 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| Base model | 643,835,514 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |

The two adapters were transferred using stable native binary reads and rehashed
locally. The base was hashed in full on pocket4; only its 17,504-byte, 170-tensor
header was transferred. Its full weights were not copied to this workspace.

The latest candidate was created on **November 4 at 17:17 America/New_York**.
The observed task processes included training/evaluation resource guards,
source readiness, resident feed and shadow-source services. No active
`resident_train` worker was observed in that process snapshot. Readiness was
`HOLD_NEW_FUSION_WINDOW`: 0 usable and 24 unusable windows. Its reasons were
insufficient complete history, stale authoritative quotes and insufficient
endpoint/path coverage. The latest authoritative quote was from **November 3
at 23:59 America/New_York**. Thus this observation does not support a claim that
the latest model is currently accumulating training updates.

All 114 candidate manifests and their actual adapter hashes were checked.
There are 114 different adapter hashes, data-file hashes, data fingerprints,
and dataset IDs, with no manifest/adapter mismatch. No repeated group with
the same dataset bytes, parent, objective and profile was found. Distinct
dataset files can still overlap in observations; that was not measured here.
Fixed parentage alone is not evidence of duplicate training.

The most recent lineage is a bounded continuous four-epoch episode. Its optimizer
persists between epochs of the same job, but resets for the next job, which starts
from the configured parent. Fifty-seven manifests explicitly describe that mode,
one describes independent candidates, and 56 older manifests omit the lineage
field. All 58 that specify job reset say it is enabled. Two recorded parent labels
are the candidate ID and manifest hash of the same verified parent. They do not
represent two different parents, and 114 candidates do not represent 114 cumulative
updates to one model.

## The editable coordinates have explicit semantics

[actual_profile.json](actual_profile.json) binds the actual candidate manifest,
profile and the trainer release's two implementation files. The complete base
has different dimensions from its editable slices:

| Module | Full base matrix | Editable slice | Factor rank | Scale |
| --- | --- | --- | ---: | ---: |
| `scorer.1` | 768 × 768 | Output rows 0–3, all input columns | 2 | 1 |
| `scorer.3` | 1 × 768 | The output row, all input columns | 1 | 1 |
| `act_head.2` | 2 × 256 | Both rows, input columns 0–63 | 1 | 1 |

The source implements the update as `B @ A` scattered into those coordinates;
there is no extra alpha/rank multiplier. The base F16 storage is widened for the
explicit F32 runtime profile. **The two action outputs mean ACT versus ESCALATE,
with targets based on frozen-parent answer correctness. They are not trading
Call/Put or BUY/SELL channels.**

The trainer source hashes are `64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d`
for `model.py`, and `5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb`
for `resident_model.py`. An earlier feed-release source was inspected during
discovery; the published profile uses the actual trainer release above.

## Direct numerical inspection

[inspect_adapter.py](inspect_adapter.py) parses only the exact small F32
safetensors identity. [actual_adapter.json](actual_adapter.json) is its executed
output on the actual source and parent files. The six source tensors contain
**2,379 finite F32 parameters**. The unscaled numerical `BA` ranks are 2, 1 and 1
for the two scorer slices and action slice respectively. Both scorer operators
change relative to the parent; the parent file has no action-factor pair.

| Slice | Source BA Frobenius norm | Parent BA norm | BA-difference norm |
| --- | ---: | ---: | ---: |
| `scorer.1` | 0.006451160664 | 0.000730405424 | 0.006038992990 |
| `scorer.3` | 0.002225649953 | 0.000290049931 | 0.001952419352 |
| `act_head.2` | 0.001376527637 | Pair absent | Not compared |

These calculations use F64 products of the stored F32 factors. They describe
the mathematical low-rank updates, not bitwise equivalence between two-step
LoRA inference and a merged F32 weight matrix. The numeric script does not load
the model graph or verify the profile, which is why its standalone
`adapter_scale_verified` field is false. The independent profile/code audit
above supplies that mapping. No norm by itself proves a defective or useful
coordinate, a quality gain, or a change in downstream actions.

`BA` also avoids a basic attribution error: replacing factors by `BQ` and
`Q^-1 A` preserves the operator for any invertible rank-space basis change.
The largest raw factor entries therefore need not be the most causal weights.
Authenticated activations and matched forward counterfactuals, described below,
provide the next localization step, with outcome and action semantics separate.

## Actual activation replay and causal factor ablations

[activation_cache_identity.json](activation_cache_identity.json) binds the old
32-row training cache to this actual source, parent, base and trainer. Its scope
is explicitly `ORIGINAL_ALREADY_USED_32_TRAINING_ROWS_NOT_HELDOUT`. The R18 cache
contains previously reported B/C/F diagnostics; it was not reopened as a fresh
test set. The initial identity pass read its array headers and published output.

[live_activation_replay.py](live_activation_replay.py) was executed on pocket4
CPU, without gradients and with two threads. The accepted run took about 2.04
seconds. Parent hidden states, parent probabilities and source probabilities
matched the old training cache with maximum error zero. The actual base head
tensors and saved parent factors were bitwise identical. Reconstructed source
preactivation, hidden, logits and probabilities were also bitwise identical,
including the untouched 764 hidden channels.

| Restore one source factor to parent | Maximum probability change | Argmax changes / 32 |
| --- | ---: | ---: |
| `scorer.1.A` | 0.0000184774 | 0 |
| `scorer.1.B` | 0.0000187159 | 0 |
| `scorer.3.A` | 0.0014123321 | 0 |
| `scorer.3.B` | 0.0016468167 | 0 |
| Complete parent versus source | 0.0018640757 | 0 |

Thus all four factors participate in the actual PRICE computation. This is
causal localization on old training inputs; no labels were read for this replay
and it establishes neither a quality gain nor improved trading returns.
See [live_activation_result.json](live_activation_result.json).

An important boundary check was required: the old `scorer_features` cache is
**before LayerNorm**, whereas R18 native `z` is after LayerNorm. An attempted
replay that skipped this normalization produced a hidden mismatch of 4271.554
and probability mismatch of about 0.808. It was rejected, not diagnosed as a
checkpoint defect. The accepted replay binds the actual upstream scorer source
SHA `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`
and follows `LayerNorm -> Linear -> GELU -> Linear`. Rejected attempts are kept
in [live_activation_attempts.json](live_activation_attempts.json). A future
activation receipt must bind the semantic boundary and upstream transform,
in addition to shape and checkpoint identity.

Reproduce the numerical inspection on private inputs:

```sh
python3 -B inspect_adapter.py /private/source_adapter.safetensors \
  --sha256 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 \
  --parent /private/parent_adapter.safetensors \
  --parent-sha256 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73
```

The published artifacts contain aggregate evidence, code and identities. Private
weights, raw trading observations and unrelated account data are not included.
