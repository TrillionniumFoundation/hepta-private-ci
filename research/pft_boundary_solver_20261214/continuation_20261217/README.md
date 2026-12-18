# PFT continuation — 2026-12-17

This continues the existing PFT research line and preserves the original ridge objective and kernel.

Latest executed update: [all18 original candidates and independent selection audit](fresh_model/ORIGINAL_FIT_RECOVERY_20261218.zh-CN.md) are complete. [Newton V2 actual target16 qualification, nine converged natural-training candidates and independent nine-candidate audit](fresh_model/newton_supplement/training_v2/README.zh-CN.md) are now complete. The earlier9/18/unknown snapshot below is historical. Physical calibration and final evaluation of the new supplement remain pending.

- [Audit and current scope](AUDIT.zh-CN.md)
- [Inverse-field derivation](INVERSE_FIELD_DERIVATION.zh-CN.md)
- [Independent completeness proof](independent_review/PSD_COMPLETENESS_REVIEW.zh-CN.md)
- [Real-row realizability](real_moment_realizability/REAL_MOMENT_REALIZABILITY.zh-CN.md)
- [Bounded integer rows for n=1 or n=2](bounded_integer_rows_n12/BOUNDED_INTEGER_ROWS_N12.zh-CN.md)
- [Endpoint information and exact ambiguity](endpoint_information/ENDPOINT_INFORMATION_BOUND.zh-CN.md)
- [Closed-form minimum-energy endpoint fields and shared affine controls](endpoint_control/README.zh-CN.md)
- [Exact shared-matrix reachability and 6,561-case qualification](endpoint_control/shared_homogeneous/SHARED_MOMENT_REFERENCE.zh-CN.md)
- [Shared matrix geodesics and global optimum characterization](endpoint_control/SHARED_MATRIX_GEODESIC_PROOF.zh-CN.md)
- [Constructive local contraction with a unique global minimum](endpoint_control/LOCAL_SHARED_CONTROL_CONTRACTION.zh-CN.md)
- [Exact rational a-posteriori bounds for retained matrices](endpoint_control/shared_homogeneous/rational_bound/README.zh-CN.md)
- [Stochastic endpoint feasibility and cost](STOCHASTIC_ENDPOINT_BOUNDARIES.zh-CN.md)
- [Exact structural conditions for decentralized boundary inference](finite_terminal_inverse/DECENTRALIZED_BOUNDARY_CONDITIONS_REVIEW.zh-CN.md)
- [Finite parameter and output boundary inversion](finite_terminal_inverse/README.zh-CN.md)
- [Actual HIA integer single-step execution](endpoint_control/hia_integer/README.zh-CN.md)
- [Newton v2 review and preserved execution provenance](fresh_model/newton_supplement/ROOT_STATIC_REVIEW_V2.zh-CN.md)
- [Recent primary literature and an explicit inverse-BSDE counterexample](audit/RECENT_PRIMARY_LITERATURE_AND_INVERSE_SCOPE.zh-CN.md)
- [Four-repository cached head refresh](audit/CROSS_REPO_CACHED_HEAD_REFRESH.zh-CN.md)
- [Fresh model protocol and actual partial fit readback](fresh_model/PARTIAL_FIT_READBACK.json)
- [Stable numerical V2: 39 actual tests with retained V1 failures](endpoint_control/numeric_v2/NUMERICAL_REPAIR_V2.md)
- [Exact Cell steps and discretization/quantization error proof](endpoint_control/CELL_HIA_DISCRETE_BRIDGE_PROOF.zh-CN.md)
- [Deterministic PSD ingress without transmitted C/D](proofless_psd/PROOFLESS_PSD.zh-CN.md)
- [Complete native tests, 24 inputs and reviewed post-test fix](native_qualification/full_native_gate/README.md)
- [Paired native core costs, including small-case slowdowns](native_qualification/native_pair/README.zh-CN.md)
- [Pinned native fixtures and communication costs](native_qualification/fixtures/COST_REVIEW.zh-CN.md)
- [HIA and cross-repository audit](CROSS_REPO_HIA_AUDIT.zh-CN.md)
- [Actual native core evidence](native_qualification/NATIVE_CORE_EVIDENCE.json)
- [Reference Python receipt](native_qualification/PYTHON_REFERENCE_TEST_RECEIPT.json)
- [Existing CI scope](audit/EXISTING_CI_AUDIT.json)

The automatic_congruence directory contains the exact producer, pinned-archive fixture builder and native receipt runner. Numerical PSD, real-row realizability, bounded integer realizability, source truth, task utility and adoption remain separate properties. No new model forward or training speedup is implied by these arithmetic checks.

## Current executed results

The pinned Mac native qualification passed 372 crate tests and 10 explicit example tests, zero skipped, plus 11 original and 13 new input cases. The sole post-test div_ceil replacement was reviewed as bounded-equivalent; the original helper source-review-required failure remains unchanged. Stable binary64 control V2 separately passed 39 tests. The exact shared-matrix reference separately passed 12 tests including 6,561 endpoint pairs and 72 shard merge decisions. These counts refer to their own sources and scopes.

The characteristic-polynomial route removes the transmitted C/D witness. Its release-core timing improves on the two largest archived cases and is slower on the three smallest; the debug complete-process observation does not show an end-to-end speedup. These arithmetic timings alone do not establish model quality or physical decentralized-training gains.

The shared-control numerical solver passed 12 root tests and 8 independent tests. Its separate exact rational post-verifier passed 8 root and 7 independent tests, and retains both initial failures. Bounds concern the exact continuous field defined by stored rational matrices; floating evaluation and HIA quantization remain separate.

The new frozen Pythia-14M fit has actually processed 2,944 training/calibration prompts and 376,832 scientific input-token visits. The two fully read B candidates failed the original convergence gate; one also exceeded the protection top-1-change threshold. The original remote job is being reconciled after a transport outage. No final-test quality result or complete-grid speed advantage is available. The recovered original stdout contains 9/18 candidate-completion events; five B flags are nonconverged, four D flags are converged, and one D eligibility flag is true. These partial flags are not an independently audited sealed selection. A separate same-objective Newton-PCG v2 reference passed 14 local tests and two independent initialization-failure replays; the required 16-test frozen-Torch target qualification and natural-data supplement remain unexecuted. It cannot replace the original failed candidates or frozen selection. The original goal ledger remains open in [BLOCKERS.json](../BLOCKERS.json).

The new finite terminal adapter passed 11 independent checks and its observable lift three additional exact checks. The separate output API passed 15 first-run tests, preserves the reference distribution within each output class, and binds its own complete inputs. It materializes finite tables with unbounded Fraction costs; it does not supply an efficient generic full-model inverse.

The HIA integer single-step kernel actually ran 301 valid inputs and three expected domain traps in each of two same-artifact arms. The original fractional-coefficient profile was rejected before native evaluation. Complete native_runs were independently read from the original prefix, while full measurements/cost artifact EOF and hashes remain unavailable. Full-model training, independent physical decentralization and deployment are separate open gates.
