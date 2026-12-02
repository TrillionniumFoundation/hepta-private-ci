# Independent artifact audit of the fixed single-row BabyAI qualification

This audit reads the existing qualified execution, its original evidence ZIP, frozen inputs, source capture, native supervisor receipt and recorded arrays. It imports NumPy only for decoding stored arrays. It does not import Torch, the task, the model, the rollout engine or the qualifier, and does not execute model source, compute activations, create environments, fit parameters or run a new final seed.

## What is independently recomputed

Verify the outer ZIP SHA, each complete member SHA/CRC, its exact manifest member set, the19 frozen source pins and the captured source bytes. Verify the frozen input ZIP and every declared input member against its manifest; match retained work inputs to those exact bytes. Recompute canonical identities of all six finite F32 weight files from their stored20 tensors, as well as all15 policy identities and the predeclared four aliases. Cross-check all six selected training bindings against the immutable lineage. Equal aliases retain their15 labels and incur zero added probes or worlds.

For every nonaliased endpoint, independently match all22 fields per mission in DEVELOPMENT.npz to every EPISODES.jsonl row, using dtype,shape and bytes. Check128 old and128 new disclosed seeds, one actual make/reset/close per row, action-list length, step counts, pickup counts, typed numerical failures and successful-decision versus failed-decision accounting. Compare initial input-row identities and initial task fields across all endpoints for the same mission/seed, without constructing a world.

Verify all101 probe metadata records and every captured array. Successful rows must have finite logits, first-index argmax and finite captured tensors; Torch LayerNorm output must match its separately captured native cache output word for word. Failed parameter-cast controls must have no activation trace. A recorded fc.output failure must have finite preFC, a matching count of nonfinite preLN words and no later LayerNorm/logit trace. These are checks of already stored tensors, not recomputed activations.

The original101 base probe is compared with the original stored37 new plus64 old logits. Numeric parity and word parity are reported separately; any numeric-equal word difference must be signed zero. Recompute decision, forward, failure, module and partial LayerNorm counters from the probe/episode/bridge records and check FINAL_COUNTERS plus the result. Original-engine bridge action lists and environment-operation counts are independently compared to their corresponding base records.

## Evidence limits

The original bridge receipt contains field names and a Boolean gate outcome, but it does not contain a second copy of all seven original-rollout field values. Their historical equality is enforced by the reviewed frozen original_bridge implementation. This audit independently rechecks its actions and lifecycle ledger and does not falsely claim to reconstruct missing second field copies.

Episode actions and rewards are not independently regenerated. The audit checks complete record consistency, source execution identity and the recorded finite/probe contracts. It does not turn development scores into held-out evidence, prove that the implementation has no possible bug, or reprice training or NDU costs. Current installed native files are not substituted for the historical runtime identity; the captured pre/post identity checks and original native receipt remain the stated scope.

The four raw/gauge precision controls retain expected failures as outcomes and are permanently excluded from NI/promotion. A candidate with0 new-task successes can still be implementation-qualified; this does not imply a quality improvement. All10 retention and31 quality hypotheses remain unchanged, and final1024 remains locked.

## Bound

One artifact-only audit, CPU30s/wall120s, outer180s,1GiB memory and2MiB report limit. All input identities are checked before use; final source/seal bytes and primary immutable inputs are checked again. Failures keep an exclusive prefix and no model is retried. Public output contains generic source and safe aggregate counts; per-episode records and parameters stay private.

## Frozen final-counter interface cross-check

Before this audit executes, bind authenticated_records.py from commitf3f6d2ebaa747f9f7c701a2054e934d62d54afa4, SHA2565421f3a2eddeb708b3df09277793aafd7aa0494f5422257bfe9dca76559d2654, as a captured local module with only standard-library top-level imports. Call only validate_episode and validate_counts on the existing disclosed records. No final chunk collector or task/model code is invoked.

The pinned FilmPolicy source599385fa07fb1b323be7c35fa45495d6b1ce8ab3bbb4ebc8dcaf910ec94e39ce calls object,color,state embeddings left-to-right, then word embedding before instr, conv1/film1,conv2/film2,fc,LayerNorm,head. Python argument evaluation orders word_emb before instr and fc before LayerNorm. All12 module entry/return counters are retained.

Deduct101 probe decisions per unique policy using each retained probe's success or parameter_cast/fc.output failure prefix. A cast reject enters no module; an fc.output failure records all pre-FC and FC entry/return/input/output checks, with no LayerNorm/head/cache call. Successful probes traverse all12 modules and one cache call. The base's4 separate original-engine bridge action lists account for their additional finite native decisions. These are exact additive ledger contributions, not guessed101 subtraction from every counter. Keep the original qualification max-preLN scope; maxima cannot be subtracted and are omitted from the derived episode-only ledger. The new validator receives all256 records per unique policy, original immutable load/state seal and the reconstructed episode-only counters. Four aliases get no invented records or extra calls.
