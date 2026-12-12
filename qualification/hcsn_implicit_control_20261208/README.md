# HCSN continuous-boundary research checkpoint

This is an isolated research checkpoint based on main commit
`494689d10dde0883f9140b9ed6c42f1c97833fac`. It contains the audit, derivations,
reference implementations, original failures, and actual cloud qualifications
from the current investigation. It does not activate a production model or
claim that every blocker, general no-BP learning, or a large-model advantage
has been established.

## Read the evidence in this order

1. `repo_audit/REPOSITORY_AUDIT.zh-CN.md`: full-tree inventory and focused
   semantic audit, with its exact coverage and limitations.
2. `math_work/new_free_boundary/README.md`: the newly derived Brownian
   reset/refractory QVI, its two admissible boundary regimes and verification.
3. `weight_work/smooth_risk/README.md` and
   `math_work/smooth_risk_family/README.zh-CN.md`: the explicit running-risk
   source needed for a smooth regenerative risk channel. This channel is
   not relabelled as a pure default probability.
4. `math_work/qvi_temporal_network/`: the 166-parameter boundary-only
   two-layer network, full active/age/escape law and independent dense oracle.
5. `math_work/feedback_wellposedness/`, `math_work/scheme_convergence/`, and
   `math_work/continuous_sensitivity/`: continuous well-posedness, the
   actual forward scheme's convergence, and the restricted first-window
   continuum sensitivity theorem. Their exclusions remain explicit.
6. `math_work/temporal_trajectory_compiler/README.md`: construction of all
   166 parameters from realizable boundary paths and absolute output logits.
   Useful hidden paths are supplied, not discovered free of cost from labels.
7. `weight_work/noisy_boundary_compiler/README.zh-CN.md`: retained-context
   editing, conditioning, 160 noisy fits, and the high-noise failures.
8. `repo_audit/training_failure/` and `cloud_results/anchored_validation/`:
   actual old-classifier failures, the common-mode drift diagnosis and a
   five-epoch, one-seed, validation-only coordinate repair.
9. `cloud_results/qvi_cpu_qualification/`,
   `cloud_results/qvi_gradient_refinement/`, and
   `cloud_results/fast_age_qualification/`: collected CPU/T4 executions,
   task-specific hardware evidence, finite differences, native FP32,
   derivative refinement and the exact FIFO optimization profile.
10. `repo_audit/kaggle_reconciliation/`: the original unknown submissions.
    They have not been replayed under new request identities. Missing remote
    acknowledgement/version evidence remains a real execution blocker.

The original classifier sources at this directory's top level are retained
unchanged so its failed execution and continuation can be reproduced. They
are distinct from the new reset-QVI network.

## Restore the raw evidence

Human-readable source, proofs, protocols and small receipts are committed
directly. Larger numeric records, arrays, figures and original cloud archives
are stored in five compressed evidence bundles. Their exact original paths,
sizes and SHA256 hashes are listed in `CHECKPOINT_MANIFEST.json`.

From this directory, run:

```bash
python restore_checkpoint_evidence.py
```

The restorer validates every bundle and member before writing, refuses path
traversal, and never overwrites a different existing file. It then verifies
every checkpoint file against the frozen manifest. This operation performs
no training, network access, cloud allocation or test-set evaluation.

Proof and model qualification files each declare their own dependencies and
scope. NumPy/SciPy are sufficient for the small analytic checks. The actual
Torch qualifications were executed through HeptaRuntime on Colab, with
immutable launch sources and collected receipts. Generated scripts alone
are not treated as successful executions.

## Conclusions supported at this checkpoint

- A reset-aware free-boundary model and continuous dual-channel network are
  implementable; directly transplanting the finance default payoff is not
  a valid derivation for a resetting neuron.
- Fixed-grid BP and limited native FP32 operation are verified. Full-horizon
  continuum hidden adjoint convergence is a separate unfinished problem.
- Full-network conditional compilation is real, but useful latent-target
  discovery and competitive task learning have not been eliminated.
- The old classifier failed badly. Anchored coordinates repaired its first
  updates and reached about 60% validation accuracy in the short diagnostic,
  still well below the small MLP benchmark.
- The exact FIFO optimization preserves the complete delay state and
  derivatives. A paired T4 synthetic run measured about 1.38x faster eager
  forward/backward at batch 256, 80 ticks. This is not a task-quality or
  end-to-end training-speed superiority result.

New derivations and experiments continue in subsequent checkpoints. An
elapsed-time target is not used as a substitute for proof or experiment.
