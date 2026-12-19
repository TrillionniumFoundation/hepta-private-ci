# Unapplied natural-quality runner candidates

The formal staged runner is not replaced by files in this directory. Its exact source and any original admission/science identity must first be reconciled on the configured host.

Original runner: Git blob 8e1ab9e0d5a2a62488861e075231de058c6f7af4. Candidate v1: 4bf28d85a34f1124f620c50f67939c86db9b8294, never applied by the recovery agent. Candidate v2, retained here as run_quality_v2.py: d2a7a385eaf417c589adf3a409b2e927ae3f52fa; SHA256 95d20d3bd4fe4cba7f57fdfcf202137037de87b336c7bdbac69eaa7f51faf804.

V2 records a completed CLIP forward immediately after its return and device synchronization, before float conversion and finiteness checking. A completed nonfinite forward remains counted, while quality validation still fails. Its paired-input checks preserve before/after hashes even when a sampler call raises.

The candidate changes no seed, metric, cohort, grid, or model parameter. Source text, Git/SHA256 identity and Python AST were independently checked by the publisher after local execution recovered. No candidate model forward, training, or quality trial was executed.

If the original science already ran, retain and independently audit its exact results. Do not rerun it merely to add these fields. The versioned revision receipt and RECOVERY_CONTRACT.md record the prospective installation conditions.
