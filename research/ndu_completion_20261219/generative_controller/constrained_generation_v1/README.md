# Constrained generation on the fixed 96-caption cohort

## Observed v1 outcome

The first actual Colab run failed safely at `actual_tokenizer_admission`:
`ConstraintError: the fixed no-normalizer BPE contract is required`.
The actual pinned tokenizer failed that original precondition. No model
weights were downloaded, no model call was attempted, and no output was
generated (`attempts=[]`, `verified_outputs=0`). This is a failed experiment,
not a passed constrained-generation result. All nine original artifact files
were collected and independently byte-verified. The archive SHA-256 is
`f0325f6e489a740775377eb726e8765b0dcd3fc8413bfa0c9f13f14138965efb`.
The task-owned T4 runtime was released after collection. A separate v2 may
correct the overstrong normalizer precondition only after checking the actual
fixed tokenizer and library decode semantics. This frozen v1 source remains
unchanged.

This experiment adds the missing Transformers execution interface to the
existing ASCII-mask FSA. It executes one new constrained generation per actor
input with the frozen Qwen3-0.6B checkpoint. The original free-generation
outputs, controls, scores, FSA and tokenizer-admission source remain intact.

The cohort has already been used and scored in earlier work. This is a
follow-up on reused inputs, with the new action and all its parameters fixed
before its new outputs. It is not a new independent test set. The task source
contains damaged text and opaque indices only; the builder and actor never
read scoring targets.

## What the interface implements

`adapter.py` binds the complete prompt-token prefix and reconstructs FSA state
from every actually committed generated-token prefix. Its Torch logits
processor retains only transitions which satisfy the observed-character mask
and have a path to completion. All legal logits must be finite. At the final
byte position, only the two admitted EOS IDs are offered.

A fresh `GenerationConfig` fixes batch size one, one beam, temperature 0.7,
top-k 20 and top-p 0.8. Its requested configuration disables unrelated forced
tokens, repetition constraints and stopping rules. The maximum number of new tokens equals the
mask length plus one EOS and is at most 64. The FSA runs before the pinned
sampling warpers. Each completed whole decode is checked against the exact FSA
bytes. It is returned without trimming, quote removal or known-character
projection.

Independent source review identified an additional scope condition in the
pinned Transformers 4.51.3 implementation: default-valued fields in a supplied
`GenerationConfig` can be filled from the model's generation defaults. The
fixed Qwen configuration used by this actor has no additional forcing or
stopping rule. The interface's source comment about avoiding inherited rules
should therefore be read only for this pinned checkpoint, not as a general
guarantee for arbitrary models. A future generalized adapter should explicitly
disable model-default merging and record the complete effective configuration.
The failed frozen source is retained unchanged.

The cloud actor first performs the original admission on the actual pinned
tokenizer files and versions. That admission checks the vocabulary/decoder
contract, every admitted singleton, bounded concatenations, all one-byte
ordered pairs, EOS behavior and each later completion. It then exercises the
actual Torch mask and pinned warpers with synthetic logits. Both checks precede
the public model-weight download and all model dispatches.

The original source proof explains why ASCII token bytes concatenate correctly
and why every accepted trajectory terminates within the token bound. The
local masking distribution is generally different from the original model
conditioned on a legal complete string. Completion validity alone does not
establish semantic correctness or an optimal NDU portfolio.

## Frozen experiment

The complete specification and source identities are in `frozen_bundle`.

- Model: `Qwen/Qwen3-0.6B`, revision
  `c1899de289a04d12100db370d81485cdf75e47ca`, unchanged weights.
- Target-free inputs: the existing 32 train, 32 calibration and 32 sealed-test
  actor packets, in that fixed order; one attempted model call per packet.
- Seed: `2026124700 + packet_index`; no policy search or fitting in the actor.
- Cost: at most 96 calls and 6,144 new tokens; actual input/output tokens,
  synchronized generation time, CUDA event span, tokenizer admission, model
  setup and FSA preparation are retained separately.
- Resource: one Colab T4 request through the original `sunfo` account on the
  configured `rog` worker. The 600-second limit is a ceiling. There is no
  account rotation, long-running placeholder calculation or keepalive loop.
- Failure: stop at failed admission or first invalid/incomplete generation.
  Retain original attempts and physical-cost uncertainty. There is no free
  generation fallback or automatic replay of an uncertain cloud effect.

The frozen source is 61,913 bytes, SHA-256
`4ba58546a5939d33325890aaedccd88ea7ee7bfb460c9e81553bf34fa12958db`.
Its plan is SHA-256
`c9b4dd72df9c16cb71b03f25ffd803e7ec9f9a05eab02ebf64a594cfe7517ec4`.
The controller request ID is `ndu-constrained96-cbdf-20261219-v1`.

## Reproduction

The pure adapter checks require only Python and the existing FSA source:

```sh
python3 -B -m unittest discover \
  -s research/ndu_completion_20261219/generative_controller/constrained_generation_v1 \
  -p 'test_*.py' -v
```

They cover alternate tokenizations, actual-prefix state, prompt corruption,
incomplete/post-EOS outputs, the cohort mask convention and unchanged prompt
text. They do not claim that local Torch, Transformers or model execution was
available. Actual-library checks are recorded by the cloud task.

To regenerate a reviewable source without running a model, pass a fresh output
directory to `freeze_experiment.py --output`. The builder reads only the three
fixed actor-input files and the numerical source modules; it does not import
or execute the cloud runtime and does not read scoring targets.

## Execution and integration boundary

`runtime/` retains the original planning, launch and observation records. The
first operator launch was unobserved. Its future launch was explicitly fenced
under the original request digest, while its historical outcome remains
unknown. A read-only observation then found the same compute request still
`PLANNED` with no recorded effects. The continuation keeps that request, source,
account and original router lock; it does not replace an uncertain cloud job.

After a terminal outcome, collect every original artifact before releasing the
task-owned runtime. The verified raw output should be scored using the existing
target-side task metrics. Fixed old baselines stay available, including their
unfavorable outcomes. Compare semantic accuracy and cost as well as constraint
validity. This new inference action can later enter the NDU action menu; its
existence does not imply that an allocator is already trained or that model
weights were updated.
