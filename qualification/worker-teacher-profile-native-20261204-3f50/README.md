# Worker native source and evidence review branch

This branch preserves 102 exact final source files from the qualified composite Worker input. The complete original `codex-hepta-infer-worker-host` recipe executed 138 tests: 138 passed, 0 failed, 0 skipped. The original scoped fix and final formatter then completed. This is a reviewable source/evidence snapshot, not a claim of complete Core, Agentd, extension-api, Bazel, or whole-workspace qualification.

## Exact parent and source scope

- Genuine repository parent: `e3b801afa2f6d8db3bdef847a99c1c5fa012a3cb`; tree `96a8c5870e42eff5ab861d4f06c46d8952382743`.
- The 10,270 recorded source paths contain 102 candidates (47 modifications and 55 additions). Every other 10,168 path has the parent's exact mode and Git blob.
- A prior full `git ls-tree` failed on an absent local Neuron subtree. That failure is retained. Seven canonical subtree preimages reconstructed from the 123 relevant entries hash exactly to the parent-linked Neuron tree; the complete scoped mapping is now closed.
- Preparation HEAD `0a35b18f06d8e99b93ffc6c8861a2309182eb926` / tree `da3f39baef03ff0eb267038418c6cb4d8985760c` is a derived metadata layout, not this publication's upstream parent.
- Parent paths outside the recorded 10,270 inputs remain untouched in the Git overlay. They were not newly materialized or tested by this qualification. A branch HEAD containing them is not itself the tested filesystem.

## Test versus final bytes

The 138 tests bind source digest `b6e52b4ae9309504937a93665798189be1158411a9185a540dea456a99496253`. Final source digest is `88eaba839ca8119bf6816b55aa5bc92c3c86f479a535f40f1efcbd1e8d38af35`. `TESTED_TO_FINAL.patch` and the two independent reviews preserve the complete two-path difference: an equivalent method reference replaces a test closure; `!is_some_and(eq)` becomes `is_none_or(ne)`, with final layout of that chain. There was no test after fix/final-format. Do not assign the old test result to a byte-identical final tree.

The current six actual recipe times include graph 3.117633 s, initial format 3.016362 s, Worker test 117.634906 s, first fix timeout 600.052114 s, successful second fix 231.488744 s and final format 2.742136 s. Their exact receipt sum is 958.0518960740883 s and recorded cgroup CPU sum is 859.077374 s. The first fix remains a failure; it changed no source. The two original ELF artifacts were built earlier and are dependency inputs, not a newly executed build qualification for this final branch.

## Earlier failures and cost accounting

`COST_LEDGER.json` separately records the three earlier 600 s build failures, the fourth build's original controller failure despite Cargo exit 0, the earlier 600 s Worker command timeout, the StableId compilation failure, and the 137/138 teacher-fixture failure. The StableId repairs were two production API calls in `native_passive_output.rs` and `native_teacher_capture.rs`; the subsequent teacher-profile correction was test-only. None of those failures is reclassified. The fourth build's exact command/cgroup cost is unknown; the rounded Cargo banner is not used as a replacement. Bazel/whole-workspace and unaggregated preparation/readback costs stay explicitly outside the partial known subtotal. Unknown never means zero.

## Source capabilities and remaining qualification

The snapshot includes the optional ordinary input/provider/tool capture source, explicit Replay control, Memory historical readback/material components, and finite teacher/lexical/numerical-input Worker plumbing. Source presence and successful dependency compilation do not establish that all their package tests ran. Default writer bootstrap, production ModelUpdate issuance, complete autonomous-policy learning, and D/Q3 follow-up qualifications are not established by this package. The 138-test suite contains real local transport fixtures; it is not external model training or evidence of deployed user-trajectory collection.

The full source snapshot spans prior independently reviewed layers. No source is compressed, moved, or rewritten to satisfy line-count guidance. Its breadth requires separate review of coherent landing stages before merge; this offline bundle is not a merge authorization. Dependency changes retain the original failed Bazel gate and unresolved broader qualification instead of claiming compliance from Cargo alone.

## Evidence encoding

Every changed blob is strict UTF-8 and at most 512,000 bytes. Compressed evidence uses explicit base64 text; no binary payload bypasses the original publisher. For the full mapping, base64-decode each `parent/PER_PATH_MAPPING.json.xz.b64.partNN` separately, concatenate decoded bytes in NN order, then XZ-decompress. Decode the other `.xz.b64` or `.gz.b64` file once, then decompress with its named codec. `parent/PROOF_INDEX.json`, each inventory origin and `PUBLICATION_FILES.json` record all sizes and SHA-256 values. The largest candidate source is Cargo.lock (421,173 bytes); encoding is counted in the actual evidence-blob limit.

Original receipts, failure records, raw test output and JUnit are evidence. Their historical unresolved-parent wording is preserved; the new parent mapping supplies the separately verified publication relationship. No remote branch, PR, review, merge, workflow or native command is created by this offline preparation.
