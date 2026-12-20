# Frozen generation-prefix controller

The source protocol is `../continuation_theory/GENERATIVE_PORTFOLIO_PROTOCOL_ZH.md`.
`SPEC.json` fixes five stop/refine rules, each with cleaned and known-projected
terminal text, plus the input-copy shadow baseline. These 11 policies are fixed
development comparators. No critic is fitted and no quality-based winner is selected.

## Run after a complete retained pilot

Use the **retained runtime artifacts**, including its frozen inputs and output marker:

```bash
python freeze_decisions.py \
  --inputs /absolute/pilot/INPUTS.json \
  --outputs /absolute/pilot/OUTPUTS.json \
  --runtime /absolute/pilot/RUN_MANIFEST.json \
  --fixed /absolute/pilot/PREDICTIONS_FIXED_BEFORE_SCORING.json \
  --out /absolute/new_selection_directory
```

The command validates 32 unique completed calls, exact prompts and raw predecessors,
seeds, model revision, response identities, independently recomputed observable
features, token bounds, finite nonnegative measured costs, and durable attempt counts.
Its selector has no target or refinement-response argument. Admission reads the
complete retained record for consistency; decisions themselves use only the initial
response and its output-token count.

The output directory must be new. The command writes `DECISIONS.json`, followed by
`DECISIONS_FIXED_BEFORE_SCORING.json` with the exact selection identity. A rejected
batch produces `ADMISSION_REJECTION.json`, preserving its reported wall time and
unknown-effect count. It produces no quality table.

Then prepare a **separate scoring file** with this structure:

```json
{"packets": [{"packet_index": 0, "target_text": "reference text"}]}
```

All 16 packet indices are required. The reference must preserve the known input
characters and original character count. The scorer first checks the frozen
decision identity and then opens the target file:

```bash
python score_decisions.py \
  --decisions /absolute/new_selection_directory/DECISIONS.json \
  --fixed /absolute/new_selection_directory/DECISIONS_FIXED_BEFORE_SCORING.json \
  --targets /absolute/isolated_scoring/TARGETS.json \
  --out /absolute/new_scores.json
```

Optional `--numeric-qualities` accepts every unchanged numeric comparator as
`{"arms":{"arm_name":{"0":["image_fraction","audio_fraction","video_fraction"]}}}`.
Every arm must contain all 16 indices, with exact fraction strings in `[0,1]`.
The legacy joint utility uses UTF-8 **byte** edit quality, assigning zero when
text exceeds the legacy 63-byte payload contract. Unicode-character edit quality
is reported separately. No codec truncation is hidden inside the score.

The batch ledger includes all actual calls and full run wall time. Policy ledgers
sum only the selected recorded prefixes and are explicitly labelled replay costs.
They do not represent fresh online runs. The 96-output-token rule reserves the
full 64-token refinement bound before admitting refinement; it is not a wall-time bound.

## Verification and evidence

`python verify_controller.py` verifies decision information separation, all gate
branches, token admission, serialized two-process scoring, cost accounting and
strict metric compatibility. Its 32 records are synthetic functional fixtures;
they are never reported as GPU/model outcomes.

`python exact_stopping_oracle.py` compares backward induction with independent
complete-policy enumeration using exact rational probabilities and exponential
factors. It also shows why hidden-state routing is inadmissible even when it would
give a better value.

The initial Colab failure has been run through the real admission command. Its
`colab_v1_admission_diagnostic/ADMISSION_REJECTION.json` records the expected
rejection before scoring. Successful decoder execution, semantic calibration,
new-cohort performance and online latency remain separate empirical requirements.
