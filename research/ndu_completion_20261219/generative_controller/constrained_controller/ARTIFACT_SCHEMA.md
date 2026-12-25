# Constrained raw evidence and parser contract

The actor is `new_cohort/constrained_generation_v1`; its final source and plan are separately
frozen before dispatch. This contract does not relax the old free-generation parser.
No actor input or controller feature contains a target caption or participant identifier.

## Original records

`OUTPUTS.json` uses `hepta.ndu.constrained-text-payloads.v1`, with 96 initial and 96 refinement
records across global packet indices 0–95. Every record retains:

- Packet index, experimental split, action, predeclared seed and exact prompt.
- `raw_text`, its SHA256, input SHA256, and token-table SHA256.
- Actual generated token IDs including the final EOS, input/output token counts, and measured costs.
- `maximum_new_tokens = input ASCII byte length + 1`, `terminal_eos_id`.
- `termination_record` with schema `hepta.ndu.ascii-mask-termination.v1` and ordered
  `[token_id, start_byte, end_byte]` steps. Ordinary tokens advance; only the final EOS has zero advance.
- `token_observations`, one per actual generated token, with `step_index`,
  `selected_token_id`, `is_eos`, `support_token_ids`, `post_warper_scores`, and the five
  statistics returned by canonical `step_statistics`.
- `score_stage` identifying actual returned post-mask/temperature/top-k/top-p scores.

There is no `cleaned` or `known_projected` candidate. Parser checks and scoring use `raw_text`.
Refinement prompts contain the same packet's exact validated raw initial output.

## Tokenizer and language evidence

`TOKEN_BYTES.json` retains the complete eligible ordinary-token ID to ASCII-byte table.
`TOKENIZER_ADMISSION.json` binds it to the fixed tokenizer files, fixed library versions,
sole ByteLevel decoder, excluded added/special IDs, and the live singleton/concatenation checks.
Exact `tokenizer.json` and `tokenizer_config.json` originals are retained in the archive;
their large bytes need not be copied into GitHub.

The offline parser verifies their pinned byte lengths and SHA256, independently reconstructs
the canonical byte-alphabet inverse from the tokenizer vocabulary, excludes all added/special
tokens, and compares the entire resulting table. Every printable non-underscore ASCII byte,
including space, must have a one-byte ordinary token. It verifies the expected EOS identities.
A `passed` declaration alone is insufficient.

For every frozen mask, build backward co-reachability from exact final length. For each
observed generated sequence, replay every committed token against the completing transition
set. Recompute the byte offsets and terminal-only EOS, prove the length bound on that observed
path, concatenate bytes, and require exact equality with raw text. Every visible mask byte is
unchanged; each hole consumes byte 33–126 excluding underscore 95. No repair fallback exists.

The parser also checks each post-warper finite support is a subset of the FSA-allowed token
IDs at that actual prefix, contains the selected token, has no duplicates, and has finite exact
binary32 scores. It does not truncate support to twenty. Runtime source/version binding proves
where the scores were captured; replaying final scores alone does not independently reproduce
the decoder's neural forward pass or all intermediate sampling-warper arithmetic.

## Canonical confidence observation

`uncertainty_observation.step_statistics(support_token_ids, post_warper_scores, selected_token_id)`
returns these exact names:

- `finite_support_count`
- `selected_normalized_score_log_probability`
- `selected_normalized_score_nll`
- `normalized_score_entropy_nats`
- `normalized_score_entropy`

The actor bundles the canonical source unchanged. The parser recomputes these fields from the
retained support and scores. `initial_confidence_features(steps, output_token_ids, eos_token_ids)`
verifies alignment and returns the three bounded initial-only coordinates. The full initial
token count includes EOS for real cost; confidence aggregation excludes EOS. Refinement
observations may remain in the execution evidence but cannot enter the initial decision API.

These are deterministic normalized-score observations. No field is called an independently
calibrated semantic posterior or a bit-identical GPU multinomial probability.

## Ledger, fitting and scoring boundary

Bind original manifests, source modules, plan, all 96 inputs, token files, and all 192 outputs
before fitting. Join every record to a unique durable attempt and reconcile physical counts,
seeds and actual costs. Unknown or partial physical effects remain failures with preserved costs.
FSA failure, missing score support, a missing EOS or a changed source cannot be replaced by an
unconstrained output, projection, guessed observation or a new participant.

Only train/calibration target files are accepted by fitting and lambda selection. Test
prediction has no target-file argument. All 36 candidates and 12 selected families retain
their heads, numerical diagnostics and calibration evidence; all 15 sealed-input policies are
fixed before the isolated final scorer can read sealed targets. Scores report all three rates
and participant groups, with actual full-batch execution separated from replay prefix costs.
