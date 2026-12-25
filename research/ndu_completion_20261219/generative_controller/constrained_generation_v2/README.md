# Fixed-tokenizer constrained generation, revision 2

This separately frozen follow-up corrects a verified precondition defect in
revision 1. It preserves the failed experiment, the existing FSA, historical
outputs and all target-side evaluations.

## Exact cause and correction

The original T4 task stopped at the no-normalizer admission gate, with zero
model calls and before downloading model weights. Its nine artifact files
and its successful collection/release receipts are retained in
`../constrained_generation_v1/runtime/`.

The fixed tokenizer file was subsequently downloaded independently. Its
11,422,654-byte size and SHA-256
`aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4`
match the original fixed identity. Its actual normalizer is exactly
`{"type":"NFC"}`; see `TOKENIZER_DEFINITION_EVIDENCE.json`.
The file is published at the fixed
[Qwen model revision](https://huggingface.co/Qwen/Qwen3-0.6B/blob/c1899de289a04d12100db370d81485cdf75e47ca/tokenizer.json).

The version 0.21.4 Tokenizers implementation uses its normalizer in
`encode_single_sequence`, through extraction and normalization. Its
`decode` function obtains token strings and calls the decoder, without using
the normalizer. The sole ByteLevel decoder maps the canonical byte alphabet
back to bytes, concatenates those bytes, and decodes UTF-8. For the admitted
ASCII payloads this equals ordinary ASCII concatenation. NFC also fixes every
ASCII character in the public input prompts.

The reviewed primary source is:

- [Tokenizer execution](https://github.com/huggingface/tokenizers/blob/v0.21.4/tokenizers/src/tokenizer/mod.rs),
  blob `84f77a523a0c2410946f71e939907169a7f4f8b9`.
- [NFC normalization](https://github.com/huggingface/tokenizers/blob/v0.21.4/tokenizers/src/normalizers/unicode.rs),
  blob `502b4239b49d6ec5deadde1785dbd7799f1b59cd`.
- [ByteLevel decoder](https://github.com/huggingface/tokenizers/blob/v0.21.4/tokenizers/src/pre_tokenizers/byte_level.rs),
  blob `8bc0f30af001bbbde065effec7b4927248d02e44`.

The independent v2 admission requires this exact NFC object. It does not
accept arbitrary normalizers, composed decoders or modified vocabulary.
Pinned file sizes and hashes, package versions, actual tokenizer class,
the complete live contract binding, full admitted singleton decoding,
concatenations covering every token, all 8,836 one-byte ordered pairs, EOS
behavior and every final whole-output decode remain mandatory. Normalizer
configuration stays inside the live contract digest, so later mutation is
rejected.

## Explicit generation settings

The cloud call now passes `use_model_defaults=False`, supported explicitly by
[Transformers 4.51.3](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/generation/utils.py).
It records the result of that pinned library's
`_prepare_generation_config` before each model dispatch. That method may
still fill an unset BOS or decoder-start ID through its legacy special-token
path. Those differences are allowed and recorded; all other differences are
rejected. EOS and PAD are explicit. Inputs already contain the complete prompt.

The separately recorded `resolved_sequence_max_length` equals prompt token
count plus the requested new-token bound. It is not confused with the earlier
configuration method's unadjusted `max_length`. Each call still uses the
mask FSA before temperature 0.7, top-k 20 and top-p 0.8.

## Frozen experiment and evidence boundaries

The original 96 damaged captions, ordering, Qwen3-0.6B checkpoint, prompt,
seeds and metrics are unchanged. The cohort was previously scored and remains
a reused-cohort follow-up. The actor contains no targets and receives only
damaged inputs. There is one generation per input, no actor training,
projection, output cleaning, hyperparameter search or target-dependent retry.

The cloud actor performs actual admission and actual Torch boundary checks
before downloading the unchanged weights. It records attempted dispatches
before calls, raw tokens before completion verification and measured physical
costs. Its 600-second Colab T4 ceiling is a resource bound; it is not a claim
of 600 seconds of useful training. Any interrupted cost remains unknown.

The completed outputs, if all gates pass, establish a constraint-correct
text-restoration action and support target-side semantic evaluation. They do
not establish globally conditioned sampling, optimal portfolio allocation,
weight training or full multimodal performance.

## Reproduction

```sh
python3 -B -m unittest discover \
  -s research/ndu_completion_20261219/generative_controller/constrained_generation_v2 \
  -p 'test_*.py' -v
```

Freeze a fresh source directory using `freeze_experiment.py --output`. The
builder reads only fixed target-free actor inputs and source. Existing frozen
directories are never overwritten. Validate collected originals with
`verify_originals.py --originals <directory>` before target-side scoring.

## Relationship to an earlier working copy

After this version was frozen and submitted, a read-only inspection identified
an earlier continuation workspace with a separate 192-call initial/refinement
actor and its own NFC correction. Its local v3 receipt described actual
corrected CPU admission as pending. The present NFC correction is therefore
not claimed as a novel discovery. That workspace was not modified, and its
source or outputs did not select this 96-call actor's frozen parameters.
The current plan observed zero active runtimes on its selected account before
allocation. Separate source, request and artifact identities are retained.

For additional local verification, the collected token IDs can be reconstructed
independently from the exact pinned tokenizer vocabulary using
`verify_originals.py --tokenizer-json <pinned-file>`. This checks byte identity
without loading model weights. Its report distinguishes that reconstruction
from reexecuting the tokenizer library itself.
