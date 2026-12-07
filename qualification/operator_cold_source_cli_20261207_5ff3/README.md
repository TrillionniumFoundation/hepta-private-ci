# Actual cold source-owner CLI restoration

## What changed

The operator now accepts **--verify-current-source ABS_PRIVATE_RESTORE_JSON**.
The request pins the original run root, exact original config SHA-256, exact
candidate SHA-256, and a new isolated private output root. Decoding these fields
is descriptive routing only.

The implementation opens the original private config and custody scope, exact
clock/registry/Memory current-cut owners, and the original training journal with
its retained witness. It reconstructs the source target from authenticated
journal inputs, verifies the original source profile and ordered action binding,
then reads each original policy ID from the actual Memory owner. The final
bounded with_replay / require_training_use callback compares the full original
source grants, frozen frontiers and strict rows. It preserves callback and
Memory postcheck separately before returning.

Missing owner files, relocated roots, wrong content pins, changed exact purpose,
expired or revoked policies cannot fall back to new owners or JSON grants.
No grant creation/renewal, ModelUpdate, provider request or training occurs in
this restoration command. It verifies source currentness only at that callback.
It does **not** verify Artifact CURRENT or grant transferable parent use.

Example private request (all paths must be actual canonical private locations):

    {
      "schema": "hepta.operator.current-source-restore.v1",
      "original_run_root": "/absolute/original-run",
      "output_root": "/absolute/new-restore-receipt",
      "expected_original_config_sha256": "<64 lowercase hex>",
      "expected_candidate_sha256": "<64 lowercase hex>"
    }

## Actual qualification

The original operator binary first performed six native AppServer calls to a
local synthetic SSE provider, producing actual private captures and one formal
same-user ModelUpdate fit. After that original process exited:

- Three independent CLI subprocesses reopened the original owners successfully.
- Wrong config/candidate pins refused.
- Withholding the original external Memory CURRENT file refused without
  recreating it. Withholding the original registry JSON refused without
  initializing an empty registry.
- The actual Memory owner revoked one original policy. The owner API returned
  the original typed AccessDenied("shared use unavailable"); the next CLI
  returned exactly "cognitive scope denied: shared use unavailable".
- Original registry JSON, training journal and witness remained byte-for-byte
  unchanged. Restore made no provider calls and issued no new lease or grant.

Command:

    just test --locked --offline -p codex-hepta-infer-worker-host \
      --test native_operator_source_restore --test-threads 1 --retries 0

Nextest **2a13238d-ac1e-4bc6-be69-4e9ce331d545**, **1/1 PASS**, 10.306 seconds.
Build plus test process wall was 19,173,178,625 ns. Native codex and operator
executables were built from this stack in a separate prior offline build;
exact build and test source/binary identities are retained in this directory.

The first test run reached the real revocation denial but failed because its
assertion expected a "revoked" substring. The original API intentionally uses
a uniform permission diagnostic. This was corrected with a typed negative
assertion and the exact CLI diagnostic; the failed run and raw log hashes are
retained. Across both explicit runs there were **12 native calls and 2 fits**,
not one hidden retry-free experiment.

## Timing and provenance

The three successful CLI internal wall observations were 557,495,917 ns,
673,668,625 ns and 674,651,916 ns. They include original file reads, owner
reopening, strict journal validation, source admission/checks and boundary
receipt, and exclude the final result write. They are three observations from
one tiny fixture, not a throughput benchmark or a signature-only attribution.

The tested codex-rs tree was 942f0fb31141fa35ee98c1d59ee35c8c54d6c7a5.
After successful just fix for the two affected crates and just fmt, the code
tree was 97fba65d245f9f23278a07dc14d2a615e706f9bc. Tests were not rerun after style,
per repository instructions. Two unrelated old formatter changes were restored.
No dependency was added. Bazel's integration source inputs were updated; Bazel
was not run. The Mac checkout is a calibrated projection with a codex-rs baseline
exactly matching native 19abea1ce8eada2716361c87f8113f1af3b7c227, not a claimed
full upstream checkout qualification.

## Remaining boundaries

The original Memory rows and policies still expire after 300 seconds; the
original Memory owner lease is one hour. This work neither extends nor
reinterprets either contract. Long-term continuation requires a separately
issued real current ParentUse contract, not replacement of historical grants.

This command does not publish a candidate to Artifact CURRENT, perform a
generation-three CLI fit, authorize another user's data, produce an independent
utility judgment, adopt a candidate or settle PoUW. Those remain separate work.
At the end of this test the source policy has actually been revoked; all retained
receipts and candidate bytes are historical evidence.
