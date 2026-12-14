# Native retention qualification, 2026-11-30

## Source and actual execution

The four implementation/test/module files first published at `34b51ed2ffc3bed04dc03c52c9259c1f27640ab9` were carried unchanged into research commit `4f353d9d302b610d67b583f51f14a0971937a899`. The research job checked out that exact commit in the original workspace, ran the repository's `just test --locked -p codex-hepta-neuron --retries 0`, and actually passed **239/239 tests, zero skipped**.

- [Run 46531793726, job 142247338661](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46531793726/job/142247338661)
- [Original artifact 15433360674](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46531793726/artifacts/15433360674)
- ZIP: 602,017 bytes; SHA-256 `f7e3b4c315494d1b601f3be1421254055df4550f9430198d9f8ffc82d5bc6c39`.
- Internal manifest SHA-256: `f46df34aa5258b097e70b7194d86921fa8210b01a37d388e68b7aa3ef71d9326`.
- Independent readback checked the ZIP identity and all **317 manifest entries / 318 archive members**. Durable job `1a22eb46bd0-4d5a-208` ended successfully, exit 0; no execution was replayed during this readback.

The native test phase passed. Three release examples compiled and both fixed research experiments executed. The overall research job failed its later formatting check. This is not an all-green-workflow claim. Full evidence, including the failure, is preserved by PR #7707 under `qualification/dense-retention-20261130/EXECUTION_RUN_46531793726.zip`.

## Fix/format provenance

The separately reviewed anchored-owner extension at `a8e9eebbdf37ce9c2d6f0edd4b23f7f536f395b9` inherited the identical original core tests. Its dedicated [diagnostic run 46533419788](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46533419788) actually passed 244/244 tests, zero skipped, before running scoped `just fix` and `just fmt`.

That real tool output supplied the complete replacement `cell_head_retention_tests.rs`, Git blob `192545a1c6b2efce0362644a7b68429097713e96`, 8,627 bytes, SHA-256 `77be0f7eaad16f6b8df39340bc53e014cd161c2fef2ac53cff4689a0758be367`. Besides rustfmt layout, clippy removed one redundant last-use `.clone()`: `let mut duplicate = old;`. The independently reconstructed full file produced the same Git blob before publication. No fitter or objective code changed in this update.

The tests above ran **before** this tool-generated fix/format, as the repository instructions require. The 244 result belongs to the owner-extension source epoch; this core PR itself contains 239 tests. It is not claimed to contain or newly execute 244.

## Scientific outcome and limits

The fixed seven-candidate anchor experiment admitted no candidate at its unchanged old-correct/no-regression and new-task accuracy >= 0.8 development gate. The fixed 16-candidate row-edit program also admitted none. New independent-source UCI final evaluation remained unscored. PR #7707 preserves every candidate, input/source identities, logs, timing, and the negative results.

This closes native bounded fitting, cold codec checks, source/plan/holdout separation, and focused execution for this code. It does not establish an Agentd consumer, real-user trajectory authorization, durable adoption, independent useful-work valuation, authenticated reward settlement, or a general foundation model. Anchors remain optimization data, not independent evaluation.
