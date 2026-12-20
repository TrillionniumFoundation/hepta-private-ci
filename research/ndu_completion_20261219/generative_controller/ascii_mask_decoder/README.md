# ASCII mask constrained generation

This is an independent text restoration action for the pinned Qwen3-0.6B decoder.
It changes no weights and uses no caption targets. The free-generation actor and
its negative results remain unchanged.

`mask_fsa.py` defines the language, backward completing paths and committed-token
replay. Known printable ASCII characters and every space are exact. A hole accepts
a printable non-space byte other than underscore. Each ordinary token advances
at least one byte; EOS is available only at exact final length. A mask of at most
63 bytes therefore needs at most 64 generated tokens including EOS, conditional
on finite live legal scores and the declared sampling path. See `PROOF_ZH.md`.

`tokenizer_admission.py` verifies the pinned files and versions, the sole ByteLevel
decoder, exclusions, one-byte coverage and actual singleton/concatenation decoding.
It does not independently decode arbitrary UTF-8 fragments and concatenate them.
Whole actual output decoding is checked again on each call.
The pinned original and live normalizer must be exactly `{"type":"NFC"}`.
The live backend must preserve the declared ASCII observation corpus; unsupported
normalizers fail. `None` remains only a data-level synthetic fixture contract.
See `NFC_ADMISSION_PROOF.md` for the ASCII-specific proof and retained first
actual admission failure, which occurred with zero model calls.
`validate_tokenizer.py --model-dir PATH --out RECEIPT.json` performs admission with
existing local files only, without downloading or loading model weights.

`transformers_adapter.py` binds the actual prompt prefix and replays only its
generated suffix. Its fresh GenerationConfig removes conflicting processors and
stops. The custom mask precedes temperature, top-k and top-p in the pinned
Transformers sampling path. Calls are one-use. A durable caller callback records
physical synchronization before decoding or output validation. Exceptions cause
no retry, repair, projection or unconstrained fallback.

`generate(use_model_defaults=False)` is explicit. In Transformers 4.51.3, simply
constructing a fresh configuration does not prevent default-valued fields from
inheriting model settings. Preflight invokes the actual upstream merge method on
a configuration-only shim, checks a positive inheritance control, and verifies
that the explicit switch preserves the complete requested configuration.

Actual returned scores are reduced to complete finite sparse support, including
top-k ties. The actor records exact binary32 values and reuses the separately
frozen `uncertainty_observation.py` for binary64 normalized-score observations.
These are not bit-identical GPU probabilities or calibrated semantic posteriors.
Reduction and validation cost are measured. Initial uncertainty features exclude
EOS; physical token cost includes it. Dense score matrices are released.

`processor_preflight.py` executes the pinned CPU processor and warpers with
synthetic logits, checks supplied masks, reaches the 63+EOS boundary and rejects
nonfinite legal scores and changed prefixes. This is not a neural forward pass.
The independent actor runs it before weight loading or model generation and
retains any failure with zero model calls.

Local pure tests do not establish actual tokenizer/processor admission success.
The first actual gate failed on the overly strict no-normalizer requirement;
the corrected exact-NFC gate remains pending until its separate CPU validation.
Structural validity is not evidence of improved missing-character accuracy or
semantic quality. Stepwise constrained sampling is not claimed to reproduce the
model law globally conditioned on the complete valid-string language.
