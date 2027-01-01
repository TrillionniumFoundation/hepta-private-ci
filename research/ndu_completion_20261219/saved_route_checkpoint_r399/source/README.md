# Saved validation-route checkpoint

This independent task assembles final image and initial speech weights from the completed one-update training. It preserves CURRENT and GRADIENT_POINT and performs no model construction, forward, backward, new training, or production activation.

The frozen validation-only selection is 18,523 bytes / b80d64a85ab5209d6850f878ed0328a238d9cca9cf4318d424b2570deb946c72. This task does not select on test. The source RESULT is 115,993 bytes / b41e711d4c62a2fdcb44fa6bcc15e44e6b37825206dd8d33ae491611554bcb85.

## Source and ownership

The complete originals training_models.py, training_updates.py, training_update_utils.py, training_runner.py and training_evidence.py show the checkpoint contract. GRADIENT_POINT is saved after gradient calculation but before any proposal copies parameters. CURRENT is saved after the accepted proposal. Both contain full image and speech model and context-head state_dicts, including inactive model tensors.

Six original source contracts, the RESULT, two checkpoints and original private ZIP are hashed at their exact physical work-root paths before and after. The scientific Python sources are never imported. The original 37-source freeze remains unchanged.

The private ZIP must first be fully collected at its fixed version, all333 page identities, full SHA256, and all29 member SHA256/CRC checks. The null collection prerequisite in CONFIG.template is deliberate and cannot execute. BIND_READY checks the saved-byte join and rehashes the local complete ZIP; it does not load any tensor.

## Complete tensor correspondence

ASSEMBLE_ROUTE uses copied ordinary Python3.12.3 and pinned Torch2.9.1+cpu. All loads specify weights_only=True and map_location=cpu. The full48 entries of each original state are checked against initial_parameter_identities/final_parameter_identities in the saved RESULT, with original model-key schema and complete two-key context heads checked separately. The composition contains the final24 image entries and initial24 speech entries.

The new hepta.saved-route-checkpoint.v1 schema records full models, model configuration metadata, source checkpoint identities, frozen selection and route. Its new deterministic content-route generation is explicitly not an episode Fence and differs from both old generations. A later inference caller must create its own proper Fence for its new input episode.

The independent checkpoint ROUTED.context_ndu.image_final_speech_initial.pt is create-only and bounded to4MiB. After full-byte readback, weights-only reload must preserve all48 tensor identities, exact tensor values, strides and storage offsets. RNG must remain unchanged. This is assembly and reload verification, not a new inference-quality experiment or serving-cost measurement.

## Resource and failure contract

H120s, CPU100%, MemoryMax2GiB, nice15; owner alarm110s, CPU110/115s, AS16GiB, one CPU affinity and one Torch intra/inter-op thread. AS bounds address mappings separately from physical-memory enforcement. No subprocess is created. Six fixed remote files have aggregate declared upper bound4,853,760 bytes; checkpoint<=4MiB, request/RESULT<=256KiB each.

Partial writes/fsync/close preserve the first failure and bounded secondary errors. Serialization finalization cannot replace the first latched buffer error. Final metadata may precede a later sync/stdout error; acceptance therefore requires actual H0/full/durable/dualEOF plus passed RESULT and complete output readback. Unknown execution retains its original identity. There is no retry under a different key.

Ancestors and leaves are checked as ordinary owned paths; this cooperating-owner contract is not a claim against malicious same-UID concurrent replacements. File/directory fsync is required but no broader power-loss guarantee is claimed.

## Draft preservation and status

ASSEMBLE_ROUTE.before.py is an unexecuted draft. DRAFT_CORRECTIONS.diff fixes checking a nonexistent new root prematurely and retains the first serialization write error. Current owner/binder have only been AST parsed; source packet status is SOURCE_ONLY until the actual result is separately retained. No original CURRENT or scientific source is overwritten.
