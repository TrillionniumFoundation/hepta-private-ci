# Original operator owner restore, Stage 3A

This small production API layer precedes the explicit cold CLI in Stage 3B.
It does not initialize a replacement owner, renew a lease, issue ModelUpdate,
restore a native capture from JSON, or authorize Artifact publication/adoption.

- HostCurrentCutMemoryV1::read_current_replay_uses reads at most 16 distinct
  existing policy IDs from the actual current owner. It checks the original
  consumer, workspace, exact Replay purpose, external current cut and actual
  registry/clock around each Memory read. Returned records are observations:
  a consumer must reenter with_replay and require_training_use against the
  original journal before using them.
- OperatorLearningOwnersV1::open_existing opens the original private Memory,
  registry and independently retained current cut. The registry's original
  state AND lock files must already exist. It reads the original actual Memory
  owner lease and uses its actual revision; there is no initialization or
  renewal fallback. The original clock frontier is reopened with its original
  owner and policy.
- The scope remains one authenticated agent/workspace and same-user host
  custody. This is not cross-user consent, an evaluation purpose or FinalUse.

## Qualification boundary

These APIs were exercised with the complete Stage 3B native executable and
integration regression, not by a standalone test of this partial stack:

- Tested codex-rs tree: 942f0fb31141fa35ee98c1d59ee35c8c54d6c7a5.
- just test --locked --offline -p codex-hepta-infer-worker-host
  --test native_operator_source_restore --test-threads 1 --retries 0.
- Nextest 2a13238d-ac1e-4bc6-be69-4e9ce331d545: 1/1 PASS, 10.306 seconds.
- Actual native capture with local synthetic provider, one authorized fit,
  three independent cold CLI readbacks, wrong pins, missing actual owner files,
  actual source-owner revocation and no replacement/renewed grant.
- The first run failed only because the test incorrectly expected the word
  "revoked" in Memory's deliberately uniform AccessDenied diagnostic.
  The actual revocation refusal was preserved. The corrected test matches
  the typed Memory AccessDenied and exact CLI diagnostic.
- Source grants are still the original 300-second policies. This does not
  solve long-term ParentUse reauthorization.
- just fix and just fmt succeeded afterwards; no tests were rerun after style.
  The combined CLI stage carries complete receipts and tested/formatted hashes.
- Mac source is a calibrated projection whose upstream codex-rs baseline
  exactly matched native 19abea1ce8eada2716361c87f8113f1af3b7c227.
  It is not claimed to be a full-tree upstream checkout qualification.
