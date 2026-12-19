# Exact-only realization of one frozen 64-pair audio residual

## Prepared scope and identity

This is a new scientific model-query core, prepared as text only. It has not been imported, AST-parsed, compiled, executed or dispatched. The predecessor is the 220-line core `88841fdc44faf88454eceadd61cc8fe455728187`. Its eleven-level attenuation and partial-pair result are removed. No pair may be dropped, rescaled, reranked or replaced.

Final core: `24d78de93ed90d6de1df95518d6c5b1cf6493497`, 232 lines / 11,820 bytes / SHA-256 `807522648f78fbc9a107cb256c11be9396032b88bb2de0c26eb0041558d36339`. The four helpers need/f32_from_key/bits_of/same_bin and standard imports retain their original bytes. The exact three-part text delta restores the complete old source in reverse. The earlier 231-line blob `85d51b1446f9c8223b523c87913b9d8af19c0af8` is historical: the final version only additionally preserves exception failure_stage and bounds exception_type to 128 characters. This small change is not numerical.

No workflow, H request, environment installation or ref mutation is included. repo_audit_v2 owns the separate normal one-candidate runner; ROOT reviews and executes it.

## The one requested residual

The current baseline is complete checkpoint SHA-256 `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`, functional identity `c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1`. It uses the original model and codec with text-initial-memory routing. It is not the earlier 95899 weight center.

The entire residual is the actual result of run 50551487672, event `dbc6afd4c4e85ff8fa9b5f51512f8da4f3a73672`. COEFFICIENTS.json has 3,578 bytes, SHA-256 `2016bb28eb63eb5dde0e9604cb38082d9a15b8beeb0762adfd1e8d011869a63c`, Git `470f2fca823b33c6f5a9687668289c68f08a1055`. Its normalized_pairs field, in original order, is the exact 64-entry core input. The d vector uses e_i-minus-e_j orientation; all 64 coefficients are nonzero.

The caller reconstructs the full 16,000-word residual and requires SHA-256 `c3ff4f9a9964497e29b2ef3dd34d66dc13d1202e44eb5f76d3ea06463184d9de` over its 32,000 little-endian signed-int16 bytes, including all zero positions. Complete originals are in inner XZ `ee74d458ac647ccae2ec76be4ea8fa827cd0754a` or outer artifact `600b67424f02cb69ea4faaf2c5dbb264ea6da66c`. Saved-data audit: `f5d84f6c28872ad4004b4ee94322ca84f312f924`.

The 32 original thresholds remain those of checkpoint 95899 / functional identity 6d982, not newly reset to current 677d. The proposed residual intentionally has 19 negative per-occurrence SSE gains. **No old per-pair or per-occurrence-positive-gain method gate may be reused.** Whole-residual realization, full-law CE and the 32 frozen floors are separate requirements. Targets, development data, new seeds and any new search are absent from this core.

## API and mandatory caller admission

`realize_audio_pairs_exact(model, occurrences, baseline_pcm, pairs, *, absolute_deadline, progress)`

occurrences is the fixed 152-row list of (h,sigma). h is the public **pre-innovation** 16-word CPU F32 state actually supplied to the audio head; it is not a private transformed feature to be transformed again. sigma is -1, 0 or +1. The existing model.head(h,2,sigma) performs the original private computation.

baseline_pcm is the 152 by 16,000 int32 CPU matrix from the current 677d complete training tree. Both existing and requested generated PCM must stay in [-32767,32767]. The core retains the old represented-double multiplication and Python round(32767*v) conversion. It does not invoke the codec module.

Before calling the core, the runner must admit all immutable source/runtime/input identities and reproduce all 8 current training trees: 608 payloads, 152 corresponding audio states/private inputs, public h/feedback, policy/count law and the saved interval/quality records. The core's narrower baseline PCM reproduction cannot replace that full admission. A different Python/Torch/backend cannot be declared equivalent from version labels; a complete baseline mismatch stops before inverse queries.

progress must be a new empty caller-owned dict. After read-only validation it stores attempted and normally returned head calls, started and completed query batches, quantized words, completed search rows and pair evidence. The runner saves it even if an exception escapes. Pre-mutation validation errors may leave it empty and are separately recorded as admission failures.

## One bounded exact-only search

1. Clone every original head2_b word. Reproduce all saved baseline PCM.
2. Query +4 at all 128 fixed coordinates and form the existing all-152 threshold predicates.
3. Perform at most 32 ordered-F32-key iterations. Each probe resets all biases to the original before installing active keys. This is one original-amplitude level; there is no shrinkage, retry or pair selection.
4. Install all 128 resulting words together. Every requested coordinate must equal its original desired PCM value on all 152 occurrences.
5. If any one of the 64 pairs fails, return UNKNOWN_EXACT_MENU_NOT_REALIZED and restore every bias. A passing subset is only diagnostic and never becomes the candidate.
6. If all pairs pass, evaluate every full audio head and count mismatches across all **2,432,000** words, without short-circuiting that count. Every word must equal original plus the single whole residual.
7. Verify all 15 integer feedback sums, bitwise unchanged zero-residual audio-bias words, all finite/boxed final bias and the final clock. Only then leave the proposal in place with EXACT_FULL_RESIDUAL_REALIZED and applied=true.

Actual backend predicate monotonicity is not proved. A failure is UNKNOWN for this finite method, not proof of infeasibility. A success rests on the final complete actual F32-to-PCM equality, not on monotonicity.

## Failure and full acceptance boundary

The finally block restores all head2_b words on normal nonrealization or any exception and verifies exact F32-word equality. Exceptions propagate after recording bounded type/message and failure_stage. Head attempts count entry; head_returns count normal return. No incomplete call or batch is relabeled complete.

applied=true means only a fully realized weight proposal, never scientific COMMIT or adoption. The core does not claim a parameter R8 bound: it enforces only the original [-4,4] box. Total parameter displacement must be recorded by the runner.

The runner must check every parameter outside head2_b, save the complete candidate checkpoint, build fresh candidate training trees, verify the requested PCM/feedback/state/law invariants, and apply the unchanged strict CE gate with all 32 original conditional-quality floors using that same actual candidate law. Fresh baseline and candidate classes/sources must be explicitly bound. A failed core leaves the original baseline; a failed outer gate rolls back the entire functional identity. Only after the training decision may the runner observe retained development outputs. Old inverse failures and new UNKNOWNs remain preserved.

## Derived work and output bounds

At most (1 baseline + 1 upper + 32 key probes + 1 selected-coordinate check + 1 full final) × 152 = **5,472 head attempts**. The initial ordered-key span is 2,164,260,866 < 2^32, so 32 integer halvings suffice for the interval-width condition. This says nothing about backend monotonicity.

Full head outputs total at most 87,552,000 cumulative F32 words (350,208,000 cumulative bytes); PCM conversions at most 5,525,504. The final exact equality count covers 2,432,000 words. These are work counts, not simultaneously retained memory. The baseline int32 tensor is 9,728,000 bytes, the cloned bias 64,000 bytes and a 128-coordinate int64 index 1,024 bytes. Python lists, Torch/BLAS and tree/output storage remain additional; no peak RSS guarantee follows.

A conservative compact-JSON union of every progress key, both success and failure fields, 32 maximal trace rows, all 16,000 maximal residual values, and 12-byte maximum escaping of bounded exception characters is **219,100 bytes including LF**. A 262,144-byte progress cap leaves 43,044 bytes. The mutually exclusive union is deliberately not a possible scientific result. The runner must use the declared compact encoding or derive its own bound.

If the separate runner performs 8 baseline + 8 candidate + 8 postdecision retained-development trees, these add 1,824 head calls, making a total upper bound of 7,296. This module does not execute that lifecycle. The existing proposed 600-second / 1-GiB / one-CPU outer budget requires supported controls and actual observations in the chosen environment. The cooperative core deadline is at most 576 seconds after entry, checked before each head and before success. No wall-time, RSS or successful realization is predicted.

