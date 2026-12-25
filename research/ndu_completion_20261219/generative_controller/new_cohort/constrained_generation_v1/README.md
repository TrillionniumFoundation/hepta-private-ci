# Independent constrained 96-input actor

This candidate keeps the frozen 96 damaged inputs, participant splits, public
Qwen3 revision/weights, prompt template, sampling parameters and seeds. Both
initial and refinement actions use the admitted ASCII mask FSA. Refinement sees
the exact raw initial output. No target, participant identifier, cleaned text or
known-character projection enters the actor or replaces its output.

The plan binds constrained critic commit `4cc7effc228c30db9fc5c4b1a67898d7ba214248`
and seven modules. `python bundle.py` reproduces the single source below the
262,144-byte router cap. PLAN/INPUTS original bytes remain exact. The source
manifest binds five actor files and all modules. Bundling submits no remote work.

Before loading weights, the live task must admit pinned tokenizer files, actual
ByteLevel composition, one-byte coverage, all input masks and the actual CPU
processor/warper chain. The configuration-only upstream merge check verifies
that `use_model_defaults=False` isolates the requested generation settings.
Preflight failure dispatches zero model calls and retains originals. The real
tokenizer, GPU and model gates have not run locally. Successful admission then
permits the 192 paired calls, with at most 63 ordinary tokens plus EOS per call.

Every call retains complete finite post-warper support, including ties, and the
canonical normalized-score observations. Raw7 and uncertainty10 share this score
capture in the batch; equal production observation overhead is not claimed.
Structural validity alone does not establish semantic improvement.

Call wall time starts before prompt tokenization/preparation and ends after score
reduction and whole decoding. It includes intent/synchronization checkpoints and
excludes subsequent compression/persistence. Their durations are also reported.
Persistence time covers compression, record archive refresh and atomic output
index writing; the later metadata checkpoint remains in task wall time. CUDA
event span includes host/device gaps, not just active kernels. Manifest wall time
is sampled at checkpoint entry; final printed wall includes final archive refresh.

The v2 ledger adds a checkpoint before compression: returned token IDs/count,
raw SHA and observation durations are already durable while `output_retained`
remains false. This checkpoint belongs to persistence time. Failure handling
records observed elapsed wall time at the handler and persistence elapsed when
applicable; unknown physical GPU effects remain unknown. Completed-call handles
are cleared before final marker construction so a global finalization error does
not relabel the preceding retained call. The v1 snapshot remains in `history_v1`.

Revision v3 corrects the observed pinned NFC normalizer contract. The prior v2
request stopped before weights and model dispatch; all four call counts were
zero. Its complete source snapshot remains in `history_v2` and its original
failure artifacts remain in the runtime evidence directory. Production admission
now requires exact NFC and actual ASCII fixed-point observations, while keeping
the complete ByteLevel and whole-decode checks. The new CPU gate remains pending
at source freeze. Inputs, prompt, model, seeds and sampling are unchanged.

The exact twelve provider paths are in `PLAN.runtime.provider_artifacts`. Eight
fixed archives, including valid empty archives, avoid undeclared collection globs.
The lossless index and manifests bind every original. Capacity is reserved before
dispatch. Failed calls retain identity and physical completion or uncertainty;
there is no retry, truncation disguised as success, or replacement result.
See `../../ascii_mask_decoder/EVIDENCE_SCHEMA.md`. The frozen free actor remains
unchanged. No new-cohort scoring target was read to select this method.
