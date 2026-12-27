# Public V15 evidence bundle

This package freezes local validation of Chain metadata child 1abac952215f75b797f7310232481ec464a22efd and its source checkpoint 5d012b7f031e842dae9b8aab8b69414db271b92c. The parent adds publication confirmation and later remote CI observations separately.

The independent V15 review is copied as exactly 22,356 original bytes with SHA256 14b7faa49769e2ab9023d90e2186afcd1c4f78fbb54ed174416572dc41a6790d. Its fourteen review checks were already performed; this packaging operation runs no tests and changes no Git worktree.

## Original logs and public projections

The 18/59/23/43 test terminal logs, final structure/staged/push logs and source-only refusal logs retain their original content bytes. Large log streams use deterministic gzip; decompression was checked against the exact original bytes. The manifest records stored and decompressed identities separately.

Three auxiliary inputs required public projections: the V15 final publication report and structural-command receipt each replace one local worktree path with <CHAIN_WORKTREE>; the source-integrity stdout view replaces six local temporary paths with <LOCAL_TEST_TEMP_PATH>. Their original hashes and public hashes are both recorded. These public copies do not reproduce the original raw hashes. The original files remain outside this public bundle.

Receipts remain original where safe. In particular, the source-integrity receipt binds the original stdout digest; only its path-redacted stdout view is public here. Its actual 43-test stderr is preserved byte-for-byte, with a verified gzip roundtrip.

V15_ARTIFACT_INDEX.json is the retained historical audit index. It names a wider set of retained local artifacts, some intentionally absent here. MANIFEST.json inventories this public package. Its own identity and the archive identity are supplied by the external handoff inventory to avoid a self-hash cycle.

## Remote CI scope

OLD_REMOTE_CI_FAILURES.json is a small derived summary of the retained real GitHub readback at old head 3a0fdcfcd6db255b7673aa4eede3fbf05effde34, using the exact snapshot digest d498fa7300079c94775d04a28c4e18b3b663bbcc92b6c249706bad0815dcecbc. It describes three historical failures: one zero-byte README constraint failure and two completion-fixture digest failures. Local reproductions are not relabeled as remote runs. This summary does not establish the remote status of C.

## Qualification scope

The local final structure result remains PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO. Qualification, production activation, authenticated owner approval, full private-original validation and full physical-worktree verification remain false. No original private native logs, large restored corpus objects, source patches or private-path-bearing helper programs are packaged.
