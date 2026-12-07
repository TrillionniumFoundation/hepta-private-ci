# Actual software-model failure and the frozen v2 repair

The original provider request `hc-44611dd8c0af15a14cc6150da405e21662c0481e`
was accepted as kernel `150251842`, version 1, and reached provider `ERROR`.
The result explicitly reports zero attempted cases, zero model forwards and all
180 planned cases as not run. Python 3.13.18 and Torch 2.11.0+cpu were observed;
the ten runtime checks passed before loading the pinned assets. The experiment
then failed with `AttributeError: 'dict' object has no attribute 'model_type'`.
The 73.381804401-second wrapper duration is failed setup cost, not a training run.

The failure JSON was recovered from the original account, notebook version and
source identity, with an HTTP length check and independent local SHA256:
`5103b25e2d820bfefabdb52e4a8521f62d79423aa366f5a6e5d09da5533285d4`
(756 bytes). No execution manifest was published after the original script's
`SystemExit(1)`. It is therefore labelled `UNMANIFESTED_FAILURE_DIAGNOSTIC`,
not scientific efficacy evidence. The provider's original ERROR is unchanged.

The observed error matches the local-tokenizer regression documented in the
upstream [Transformers issue 42374](https://github.com/huggingface/transformers/issues/42374)
and [issue 42395](https://github.com/huggingface/transformers/issues/42395).
An upstream maintainer identifies 4.57.3 as the patch release containing the fix.
The v2 dependency pin changes from 4.57.2 to 4.57.3. Model revisions, tokenizer
assets, model configuration and weights remain unchanged; nothing edits the
model's `transformers_version` field or bypasses its content hashes.

The v2 body additionally preserves full native tracebacks, prints progress
without target labels, and keeps all source/model/intermediate files in `/tmp`.
Only `software_result.json` and `software_evidence.tar.gz` are provider outputs.
It returns normally after writing a FAILED result so the router can emit its
execution manifest. Consequently a provider COMPLETE or process exit 0 only
means diagnostic transport finished. Scientific success requires the separate
result status, all planned cases, original-source audit, and fresh live-backend
checks. A failed experiment remains failed.

The same 180-case task roster, model inputs, fitting recipe, calibration split
and confirmation criteria remain fixed. Confirmation has not been observed in
v1, so this dependency/transport repair does not select on held-out outcomes.
