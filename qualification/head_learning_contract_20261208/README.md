# Head contract, artifact owner and guarded native forward

This research caller connects the unchanged `CellHeadV1` numerical format to `HeadLearningContractV1`, the existing signed artifact owner, and the original FinalUse active-effect fence. It builds on PR #8189 (`eda2babe7019265e50fa791810603473240c5070`) and PR #8190 (`a439f85b61888d304ec16da68a7f4cda75236d68`), both rooted at main `494689d10dde0883f9140b9ed6c42f1c97833fac`.

## Actual consumer boundary

The separate trusted input supplies the expected contract. The candidate uses the existing `LearningArtifactManifestV2.compatibility_digest` and an envelope containing the old numeric head digest. `load_contract_head` compares the independent semantic pin, invokes the real `load_pinned_candidate`, and checks cell identity, encoder, generation, shape and original numerical digest. Publication remains Candidate with `DENY_ALL`; it supplies no selection or Evaluation permission.

`prepare` creates a fresh synthetic artifact owner and checks exact publication retry. A different `binding` process cold-loads the actual stored snapshot/payload and reports the exact requested operation without entering the encoder. The FinalUse binding covers the cell, candidate payload, semantic contract, numeric head, current registry head/file/storage identity and complete input batch. A separate issuer process decides whether to sign that binding.

`resume` now requires separate trusted FinalUse configuration and a signed grant. Its only forward path calls the original `claim_final_use`, then `FinalUseAuthority::with_verified_effect`. The original active-effect guard remains alive across registry revalidation, every actual `SharedEncoderOwnerV1`/`CellHeadV1` forward, all logit/value/uncertainty/abstention comparisons and the final registry recheck. Concurrent trusted revocation attempts return `DispatchInProgress` until the callback returns or unwinds. This is the existing owner's ordering rule; the caller does not create another nonce or permission ledger. The old unfenced `resume` invocation fails before any encoder entry.

## Reproduce on Linux

Use a checkout containing all stacked changes and the repository toolchain/dependencies:

```sh
python3 qualification/head_learning_contract_20261208/build_probe.py --workspace . --out /tmp/hepta-head-probe-build
/tmp/hepta-head-probe-build/final_use_forward_tests --nocapture
python3 qualification/head_learning_contract_20261208/run_final_use_qualification.py --build /tmp/hepta-head-probe-build --out /tmp/hepta-head-guard-run
```

The output directory must be new. The issuer is a separate executable, uses fresh random keys in RAM, and writes only public trust and signed grants. The artifact owner's `synthetic-key.bin` remains private in its fresh runtime directory and must never enter Git or evidence archives. No existing user key is read. The checked-in fixture contains synthetic inputs and public declarations. `build_probe.py` links original workspace rlibs with `rustc --extern`; no repository Cargo or Bazel dependencies change.

The Unix JSON reader uses the existing `rustix` descriptor open with `NOFOLLOW | NONBLOCK | CLOEXEC`, then checks regular-file type and size on that descriptor and retains a read-growth limit. It rejects final-component symlinks and nonregular files without blocking on a FIFO writer. Non-Unix input opening fails closed; this is a Linux qualification, not Windows support. Earlier v2 guard results are retained but superseded for this input boundary.

## Measured scope

The original contracts FinalUse suite ran with `just test -p codex-hepta-contracts -E 'test(final_use) | binary(final_use_linearization)'`: 35 passed, 143 filtered out. Four new tests passed: a concurrent revocation attempt during real Cell forward and complete output verification; expiry/revocation/request mismatch with zero consumer entries; panic releasing the fence while consuming the nonce; and owner reopen refusing replay.

The process harness completed 27 invocations. The valid cold-loaded process produced two exact full Cell outputs. Sixteen rejected invocations each reported `encoder_calls=0`: wrong payload/scope/request/subject, expired grant, revoked grant, invalid signature, replay after process restart, absent grant, the old unfenced invocation, three no-writer FIFO inputs (trusted input/trust/grant), a symlink trust file, a directory and an oversized trust file. Each process has a 10-second test deadline; none timed out. Semantic action-order/encoder/generation and corrupted-payload checks also remain active. `final_use_scope.json` records this phase. Historical PR #8190 results and hashes remain in `scope.json`; they describe that earlier executable.

The isolated qualification closure has eight original workspace members and 120 retained lock packages, whose name/version/source/checksum identities all match pinned main. Main's exact curve25519-dalek and getrandom path patches are preserved. Shrinking the workspace, pruning its lock and removing irrelevant nextest selectors are local qualification adaptations, not PR changes. Prior phases independently passed 199 Neuron tests and 166 artifact-owner tests with two original ignored process workers invoked by their passing parent tests. This phase does not reclassify those as newly run. The 64-feature learning-contract bound remains; the earlier 555-state, 2048-feature numerical probe is a separate unchanged-CellHead qualification.

## Remaining authority and product conditions

The reusable fence function accepts an existing host-owned `FinalUseAuthority`; it contains no signer. This CLI deliberately uses the original compatibility constructor with system time and no external anti-rollback frontier. The synthetic issuer and `NOW=20` artifact domain are research facts, not present-day production credentials. Production composition still needs an independently operated issuer, protected time, external durable frontier and current dataset/Evaluation/selection facts. No bootstrap is automatically installed and no default permission changes.

FinalUse here covers candidate arithmetic only. It does not authorize controller dispatch, certify data rights, or replace independent Evaluation. Registry freshness is checked by the original owner before and after forward; it is not claimed to share an atomic lock with every external owner. On uncertain forward failure the consumed nonce is retained; restart does not replay it. Any new grant requires the existing owner's reconciliation policy. Features remain supplied, objective/prior/units remain declared identities, and this qualification demonstrates no new training quality or useful-work result.
