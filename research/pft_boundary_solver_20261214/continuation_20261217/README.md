# PFT continuation — 2026-12-17

This continues the existing PFT research line and preserves the original ridge objective and kernel.

- [Audit and current scope](AUDIT.zh-CN.md)
- [Inverse-field derivation](INVERSE_FIELD_DERIVATION.zh-CN.md)
- [Independent completeness proof](independent_review/PSD_COMPLETENESS_REVIEW.zh-CN.md)
- [Real-row realizability](real_moment_realizability/REAL_MOMENT_REALIZABILITY.zh-CN.md)
- [Bounded integer rows for n=1 or n=2](bounded_integer_rows_n12/BOUNDED_INTEGER_ROWS_N12.zh-CN.md)
- [Endpoint information and exact ambiguity](endpoint_information/ENDPOINT_INFORMATION_BOUND.zh-CN.md)
- [Closed-form minimum-energy endpoint fields and shared affine controls](endpoint_control/README.zh-CN.md)
- [Exact shared-matrix reachability and 6,561-case qualification](endpoint_control/shared_homogeneous/SHARED_MOMENT_REFERENCE.zh-CN.md)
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

The characteristic-polynomial route removes the transmitted C/D witness. Its release-core timing improves on the two largest archived cases and is slower on the three smallest; the debug complete-process observation does not show an end-to-end speedup. No new model forward or quality-preserving physical decentralized-training gain follows from these results. The original goal ledger remains open in [BLOCKERS.json](../BLOCKERS.json).
