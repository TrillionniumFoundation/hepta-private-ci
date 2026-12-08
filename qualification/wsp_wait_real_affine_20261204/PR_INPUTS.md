# Immutable prior input and publication verification

The scientific source, seal, proof and execution receipts are unchanged from the original local deliverable MANIFEST.json. PUBLICATION_MANIFEST.json additionally binds this input guide, the independent peer replay and a strict publication wrapper. No new exact solve was run for publication.

The required original archive is available at the immutable first head of [PR8022](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8022):

[q147_evidence.tar.gz at 5c8f6aeda7ae945add73d89f28a269838b2924dc](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c8f6aeda7ae945add73d89f28a269838b2924dc/qualification/wsp_q147_necessary_expression_20261204/q147_evidence.tar.gz)

- Byte length: 672711.
- SHA-256: c05c7610f2a31e0a095d86c66ec5b69250aa78bb3aec58524dff4a0fff47cf32.
- Git blob: ea86b9581cbacd80e934c28b81bffa462953dd5a.

That old commit is an ancestor of PR8022's corrected head 5ad9cad7c9284cb1fb0844bb1859001224e5ac0a. The initial archive packaging failed the repository's 512000-byte per-blob gate; the corrected head uses semantic archives preserving all member bytes. Repacking those members does not necessarily reproduce the original gzip metadata. This new PR references the immutable old bytes and does not introduce another oversized blob. The prior packaging failure is unrelated to the mathematical certificate.

After downloading the archive, run:

    python3 -B verify_published.py --archive /path/to/q147_evidence.tar.gz

The wrapper checks the publication manifest, exact proof identity and both required case statuses, then invokes the unchanged sealed verifier with corruption controls. It performs no exact solve, native/model call or network request. The sealed verifier alone can validly report NO_CERTIFICATE with exit code zero when a case is absent; the publication wrapper requires both trained_b and compiled_b to have explicit PASS results.

PEER_REPLAY.json is the independently executed replay by neuron_code_audit: 0.777694 seconds, both cases PASS, four corruption controls per case, all inputs unchanged, zero model/solver/world calls. Its mathematical review confirms that only the continuation head is interpreted over real coefficients while the hidden and terminal tables remain frozen native values. It does not validate a wholly real-arithmetic original network or unbounded native-F64 editing.

Repository CI remains a separate exact-head qualification. This package changes only research files; no runtime, checkpoint, model pointer, workflow or acceptance gate is modified.
