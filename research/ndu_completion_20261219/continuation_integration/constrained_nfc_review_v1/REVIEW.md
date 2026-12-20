# Constrained actor v3: independent NFC delta review

## Decision

Source review passes for the immutable actor manifest `37d7faac31f34be6b602dd0756ac8f4c31fd4db1f823838773573526178eec76` and cloud bundle SHA-256 `2b80fc457c12f76ef8c655d1221c2c2d25829d46ba64b8ca716813f51926955b` (114,627 bytes). No additional source blocker was found. This is permission to enter the separately authorized live admission gate, not a successful tokenizer/backend/model run.

The v1 provider request failed before any model dispatch. All eight original archives have now been recovered with their complete provider SHA identities; archives 002 through 007 are the original empty tar files. The old failed result is preserved. A new request identity is required for corrected execution.

## Exact correction and retained boundaries

The actual pinned tokenizer JSON uses exactly `{"type":"NFC"}`. The previous no-normalizer guard was factually inconsistent with those original bytes. Production now requires exact NFC in both the pinned original and live backend. The generic data-only helper still permits None for existing synthetic fixtures; this does not create a production fallback. Other normalizers, decoder chains and extra NFC keys remain rejected. Normalizer configuration is still included in the contract digest rebound at each completed output.

Unicode UAX #15 revision 58, sections 1.3 and 1.4, explicitly supports the restricted ASCII fixed-point argument while ruling out unrestricted Unicode concatenation closure. I independently retrieved the primary reference at https://www.unicode.org/reports/tr15/tr15-58.html and checked both passages. An all-ASCII concatenation remains all ASCII, so the theorem covers every admitted raw prefix and complete output. This does not turn normalization into an output repair step.

The actual backend must additionally execute empty-string, 128 singleton, 16,384 ordered pair and four bounded-sequence observations. The 128-character maximum is an observed test boundary, not an arbitrary-Unicode theorem. Existing exact file hashes, Qwen2 fast implementation and library pins, 94-byte coverage, complete admitted-token singleton decoding, bounded concatenation batches, all one-byte pairs, EOS removal and whole-output byte equality remain in force.

All 48 files matched the immutable v3 snapshot and current repository byte for byte. The 10 NFC delta files matched their own immutable manifest. The remotely published bundle fetched at ref `05ddb140` has Git blob `8c9a0d658e7a42722b13c86ee3cd22b74461e171`; its complete bytes match the local frozen bundle. Read-only AST extraction independently binds all seven module literals, exact PLAN and INPUTS, runner text and runner SHA. Runner and inputs are byte-identical to v2. The PLAN delta changes revision and NFC admission evidence only; fixed seeds, sampling, 12 provider artifacts, eight archive slots and the reviewed failure/cost ledger remain unchanged. No target-bearing input was introduced.

## Actual-original JSON evidence and remaining live gate

The independent probe was executed once against the recovered, fully SHA-verified original archive 001. Its retained command, source identity, exit status, stdout and stderr are in `continuation_runtime/generative_constrained_cohort_v1/NFC_PROBE_SUBMISSION_MANIFEST.json` (SHA `d1c3e0314e288d082e7aa624993a63af070d71f042d5208d9ea6d1ae7ffffce1`). It exited 0 in 17.700799169 seconds and reconstructed 85,170 eligible ASCII tokens, with 94 single-byte coverage and canonical table SHA `b100c65cab8cf8c33ec80ae33e9841a617f77083813384602933cde22ff239be`. The table exactly equals the old helper applied to an explicitly labeled identity-normalizer counterfactual; the old real-file guard rejects. Nine unapproved normalizer forms, 128 singletons and 16,384 pairs were checked.

That probe uses actual original tokenizer data and the local Python Unicode implementation. It is not execution of the pinned Rust backend or the actual Torch/Transformers processor chain. Both live gates must pass before weight loading or any model.generate dispatch. At review time those gates remain pending. No model call, actual quality scoring or sealed target read was performed by this review. Existing synthetic regression tests were inspected, not rerun. Full-support capture, one-use decode, EOS/budget and source-bound timing/storage findings from the v2 independent review continue to apply because those executable modules and runner bytes are unchanged.
