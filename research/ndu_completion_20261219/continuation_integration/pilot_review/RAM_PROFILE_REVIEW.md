# Review of bounded model loading in memory

The reviewed candidate is `run_cloud.py` SHA-256
`d4494165279af35a40dd271b91c366155fa7dc944312fc8386aa687bef43ab12`.
Its model, prompt, inputs, seeds and two-calls-per-packet generation schedule
remain the v1 scientific specification. This note reviews the transport and
records the independent CPU check's actual failure. It does not claim that the
public model loaded or generated successfully on Colab; those outcomes require
the separate v2 execution receipts.

## Current resource contract

The installed account wrapper, dispatcher, release map, selected launcher,
resource definitions and runner were read through HeptaRuntime on `rog`.
Their exact identities and the selected release are retained in
`ram_profile_sources/BINDING.json`, alongside five complete source snapshots.
The wrapper and dispatcher hashes match their pinned entry identities, and the
selected resource/runner hashes match the current release registry.

| Profile | Wall time | Maximum artifact file | Maximum captured output |
| --- | ---: | ---: | ---: |
| `legacy-600s-32m-v1` | 600 seconds | 32 MiB | 8 MiB |
| `research-3600s-128m-v1` | 3,600 seconds | 128 MiB | 8 MiB |

These are the three declared profile fields. Neither profile declares an
address-space or resident-memory quota. The actual runner installs
`RLIMIT_FSIZE` using `max_artifact_bytes` before starting the task. It monitors
the wall deadline and captured output size. It does not install or raise
`RLIMIT_AS` or `RLIMIT_DATA`. This finding comes from the current runner with
SHA-256 `e5c1ab1259a466772f91254f4ca2d87323083fab54ade944a795fe4eba73d9a7`,
not an older retained router implementation.

The installed router, SHA-256
`bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9`,
still admits Colab source only up to 262,144 bytes, at most 600 seconds and 32
declared artifacts. Explicit input references are unsupported on that route.
The candidate retains this route and its resource selection. No wrapper,
registry, profile, resource limit or permission was changed for this review.

An in-memory public byte sequence is not an artifact file under this contract.
Using the documented bytes loader therefore does not require a larger file
limit. The task must still obey all inherited process controls and available
host memory. The candidate reads the inherited limits and refuses a finite
address-space limit below 8 GiB; that threshold does **not** prove 8 GiB of free
physical memory. Deserialization, dtype conversion and model construction can
hold multiple copies. Memory exhaustion or a hard process failure remains a
possible unsuccessful outcome, with the retained checkpoints defining what is
known. This review does not assert that the standard Colab host has sufficient
remaining memory.

## Loading and generation identity

The public weight remains the pinned `model.safetensors` at model revision
`c1899de289a04d12100db370d81485cdf75e47ca`, with 1,503,300,328 bytes and SHA-256
`f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b`.
The candidate bounds each received chunk before appending it, checks complete
length and digest, and only then deserializes. It writes no weight file. Small
configuration and tokenizer files follow the ordinary pinned snapshot route.

The [safetensors API](https://huggingface.co/docs/safetensors/api/torch) exposes
`load(bytes)` returning CPU tensors. The
[Transformers 4.51.3 model API](https://huggingface.co/docs/transformers/v4.51.3/en/main_classes/model)
supports a null pretrained path with explicit configuration and state dictionary.
The candidate supplies those arguments, checks all loading-info error lists,
restores the pinned generation configuration, and moves the loaded model to CUDA.
It keeps the fixed EOS set, exact attempt bookkeeping and no-retry policy.
The independent review read the final extracted download function and unchanged
generation loop; the parent's separate bounded-transport tests remain separate
evidence from any actual network or model execution.

The initial-to-refinement prompt is conditioned on the cleaned raw initial
response. Known-coordinate projection remains a separate output variant. A
later portfolio comparison must retain that actual transition identity and the
cumulative first-plus-refinement cost.

## Tiny CPU check: dependency failure, no API result

Job `1a29105c2c8-774e-a6fd` used the existing desktop Python interpreter with an
isolated task directory and `pip --target`, leaving the original package
environment intact. The request bounded this small job to 240 seconds, 2 GiB
and two CPU equivalents. Its exact source is `tiny_ram_api.py`, SHA-256
`44deb774bf43a441902a8d351df714a68d6592c899f18538e75fedea7b48d1db`.

The process failed after 62.8468 seconds with exit 1 during dependency
resolution: that pip invocation found no matching binary distribution for
`safetensors==0.5.3`. Model imports, the byte loader and both planned tiny-model
forward calls were never reached. No replacement version was used. This is
neither a successful API test nor evidence of an API incompatibility. The
provider's earlier v1 Colab receipt independently records successful imports of
Transformers 4.51.3, Hub 0.30.2 and safetensors 0.5.3.

`tiny_cpu_v1` contains the exact result, dependency log, traceback, complete
stdout/stderr, launch and terminal receipts, and the transport-read failure.
A subsequent read-only wheel diagnostic had an unobserved launch. Its original
identity was fenced as `retired_unobserved`; historical execution remains
unknown and it must not be replayed. No additional installation was attempted.
The diagnostic supplied no interpreter/index conclusion.

The original v1 failure-bookkeeping checks remain bound to source SHA-256
`34f1e6058c6c44ba8b8603ce8893e74683ea3e4529773658338ab776a78532cc`.
Their replay script now points to the immutable `transport_v1_source` directory
so a later transport revision cannot silently replace the tested source. Its
assertions and original retained results are unchanged.
