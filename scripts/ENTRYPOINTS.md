# Script entrypoint index

This index maps tracked script entries to their recorded workflow, just/make or manual callers. `candidate-archive` means no textual caller was recorded; archive or delete only after an owner confirms dynamic invocation is absent.

| Script | Status | Entry points | Callers |
|---|---|---|---|
| `scripts/asciicheck.py` | `active` | CI | `.github/workflows/blocking-ci.yml`, `.github/workflows/repo-checks.yml` |
| `scripts/build_codex_package.py` | `active` | just/make, indirect | `justfile`, `scripts/codex_package/README.md` |
| `scripts/check-module-bazel-lock.sh` | `active` | CI, just/make | `.github/workflows/bazel.yml`, `.github/workflows/hepta-diagnostic-source-export.yml`, `justfile` |
| `scripts/check_blob_size.py` | `active` | CI | `.github/workflows/blob-size-policy.yml` |
| `scripts/check_artifact_budget.py` | `active` | CI | `.github/workflows/blob-size-policy.yml` |
| `scripts/test_artifact_budget.py` | `active` | CI | `.github/workflows/blob-size-policy.yml` |
| `scripts/check_hepta_rustsec_advisories.py` | `active` | CI | `.github/workflows/cargo-deny.yml` |
| `scripts/codex_package/README.md` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/__init__.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/archive.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/cargo.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/cli.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/codex-zsh` | `active` | indirect | `scripts/codex_package/README.md`, `scripts/codex_package/cli.py` |
| `scripts/codex_package/dotslash.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/layout.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/rg` | `active` | indirect | `scripts/codex_package/README.md`, `scripts/codex_package/cli.py` |
| `scripts/codex_package/ripgrep.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/smoke_tests/conftest.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/smoke_tests/fixtures.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/smoke_tests/pyproject.toml` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/smoke_tests/test_codex_package.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/smoke_tests/uv.lock` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/targets.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/test_archive.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/test_cargo.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/test_cli.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/test_layout.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/test_zsh.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/v8.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/version.py` | `candidate-archive` | manual/indirect | — |
| `scripts/codex_package/zsh.py` | `candidate-archive` | manual/indirect | — |
| `scripts/debug-codex.sh` | `candidate-archive` | manual/indirect | — |
| `scripts/format.py` | `active` | just/make, indirect | `justfile`, `scripts/test_format_rustfmt.py`, `scripts/test_hepta_format_scope.py` |
| `scripts/hepta-algorithm-docs.py` | `active` | CI, indirect | `.github/workflows/hepta-algorithm-docs.yml`, `.github/workflows/hepta-development-docs.yml`, `.github/workflows/hepta-diagnostic-source-export.yml`, `scripts/hepta-docs.py`, `scripts/test_hepta_algorithm_semantics.py`, `scripts/test_hepta_algorithm_workflow.py` |
| `scripts/hepta-cns.py` | `active` | CI, indirect | `.github/workflows/hepta-cns-embodiment.yml`, `.github/workflows/hepta-development-docs.yml`, `scripts/hepta-docs.py` |
| `scripts/hepta-cutover-guard` | `active` | indirect | `scripts/hepta-immutable-release-tree`, `scripts/hepta-launchd-cutover-bridge` |
| `scripts/hepta-docs.py` | `active` | CI, indirect | `.github/workflows/blocking-ci.yml`, `.github/workflows/hepta-contract-gate.yml`, `.github/workflows/hepta-development-docs.yml`, `.github/workflows/hepta-diagnostic-source-export.yml`, `.github/workflows/hepta-kernel-evidence-qualification.yml`, `scripts/hepta-algorithm-docs.py`, `scripts/test_hepta_cleanup_consumers.py`, `scripts/test_hepta_cleanup_history.py`, `scripts/test_hepta_document_inventory.py`, `scripts/test_hepta_verification_profiles.py` |
| `scripts/hepta-gap-closure.py` | `active` | CI, indirect | `.github/workflows/hepta-audit-remediation.yml`, `.github/workflows/hepta-consolidated-source.yml`, `scripts/hepta-docs.py`, `scripts/test_hepta_gap_closure.py`, `scripts/test_hepta_native_feedback.py`, `scripts/test_hepta_verification_profiles.py` |
| `scripts/hepta-generation-pointer` | `active` | indirect | `scripts/hepta-immutable-release-tree`, `scripts/hepta-install-live-gateway`, `scripts/hepta-install-live-watchdog`, `scripts/hepta-launchd-cutover-bridge`, `scripts/hepta-live-soak.sh`, `scripts/hepta-runtime-tests/canary-e2e.sh`, `scripts/hepta-watchdog.sh` |
| `scripts/hepta-hnmf.py` | `active` | CI, indirect | `.github/workflows/hepta-cns-embodiment.yml`, `.github/workflows/hepta-diagnostic-source-export.yml`, `.github/workflows/hnmf-qualification.yml`, `scripts/hepta-cns.py`, `scripts/hepta-docs.py` |
| `scripts/hepta-immutable-release-tree` | `active` | indirect | `scripts/hepta-generation-pointer`, `scripts/hepta-install-live-gateway`, `scripts/hepta-install-live-watchdog`, `scripts/hepta-launchd-cutover-bridge`, `scripts/hepta-live-soak.sh`, `scripts/hepta-runtime-tests/canary-e2e.sh`, `scripts/hepta-watchdog.sh` |
| `scripts/hepta-implementation-dossiers.py` | `active` | CI | `.github/workflows/hepta-contract-gate.yml`, `.github/workflows/hepta-implementation-readiness.yml` |
| `scripts/hepta-implementation-maps.py` | `active` | CI, indirect | `.github/workflows/hepta-gap-agentd-process.yml`, `.github/workflows/hepta-kernel-evidence-qualification.yml`, `.github/workflows/hepta-knowledge-graph-qualification.yml`, `.github/workflows/hepta-lane-d-semantic-conformance.yml`, `.github/workflows/hepta-objective-admission.yml`, `.github/workflows/memory-federation-v2-final-verify.yml`, `scripts/hepta-lane-b-truth.py`, `scripts/hepta-lane-e-closure.py`, `scripts/hepta-module-docs.py`, `scripts/test_hepta_ci_source_identity.py`, `scripts/test_hepta_implementation_identity.py`, `scripts/test_hepta_implementation_maps.py`, `scripts/test_hepta_implementation_source_identity.py`, `scripts/test_hepta_module_source_roots.py`, `scripts/test_hepta_source_observation.py`, `scripts/test_hepta_verification_profiles.py` |
| `scripts/hepta-install-live-gateway` | `active` | indirect | `scripts/hepta-immutable-release-tree`, `scripts/hepta-launchd-cutover-bridge`, `scripts/hepta-runtime-tests/canary-e2e.sh` |
| `scripts/hepta-install-live-watchdog` | `active` | indirect | `scripts/hepta-immutable-release-tree`, `scripts/hepta-launchd-cutover-bridge`, `scripts/hepta-runtime-tests/canary-e2e.sh` |
| `scripts/hepta-lane-b-path-guard.py` | `active` | CI, indirect | `.github/workflows/hepta-lane-b-truth.yml`, `scripts/test_hepta_lane_b_owner_registry.py` |
| `scripts/hepta-lane-b-truth.py` | `active` | CI, indirect | `.github/workflows/hepta-lane-b-truth.yml`, `scripts/test_hepta_ci_source_identity.py`, `scripts/test_hepta_lane_b_truth.py` |
| `scripts/hepta-lane-d-semantic-conformance.py` | `active` | CI, indirect | `.github/workflows/hepta-lane-d-semantic-conformance.yml`, `scripts/test_hepta_lane_d_scope.py` |
| `scripts/hepta-lane-e-closure.py` | `active` | CI, indirect | `.github/workflows/hepta-lane-e-gap-closure.yml`, `scripts/hepta-learning-eval-evidence.py`, `scripts/test_hepta_ci_source_identity.py`, `scripts/test_hepta_lane_e_registry.py` |
| `scripts/hepta-launchd-cutover-bridge` | `active` | indirect | `scripts/hepta-immutable-release-tree`, `scripts/hepta-install-live-gateway`, `scripts/hepta-install-live-watchdog` |
| `scripts/hepta-learning-eval-evidence.py` | `active` | CI, indirect | `.github/workflows/hepta-lane-e-gap-closure.yml`, `scripts/hepta-lane-e-closure.py` |
| `scripts/hepta-live-soak.sh` | `active` | indirect | `scripts/hepta-immutable-release-tree`, `scripts/hepta-launchd-cutover-bridge`, `scripts/hepta-runtime-tests/canary-e2e.sh` |
| `scripts/hepta-module-docs.py` | `active` | CI, indirect | `.github/workflows/blocking-ci.yml`, `.github/workflows/hepta-architecture-convergence.yml`, `.github/workflows/hepta-development-docs.yml`, `.github/workflows/hepta-diagnostic-source-export.yml`, `.github/workflows/hepta-gap-agentd-process.yml`, `scripts/hepta-docs.py`, `scripts/hepta-gap-closure.py`, `scripts/test_hepta_module_navigation.py`, `scripts/test_hepta_module_projection_membership.py`, `scripts/test_hepta_verification_profiles.py` |
| `scripts/hepta-ndu-source-policy.py` | `active` | CI | `.github/workflows/hepta-ndu-recursion.yml` |
| `scripts/hepta-objective-target-measure.py` | `active` | CI | `.github/workflows/hepta-objective-admission.yml` |
| `scripts/hepta-paper-evidence.py` | `active` | CI, indirect | `.github/workflows/hepta-cns-embodiment.yml`, `scripts/hepta-cns.py`, `scripts/hepta-docs.py`, `scripts/test_hepta_paper_evidence.py` |
| `scripts/hepta-readiness.py` | `active` | CI, indirect | `.github/workflows/hepta-development-docs.yml`, `.github/workflows/hepta-implementation-readiness.yml`, `scripts/hepta-docs.py`, `scripts/test_hepta_readiness_semantics.py` |
| `scripts/hepta-repository-integrity.py` | `active` | CI | `.github/workflows/hepta-diagnostic-source-export.yml`, `.github/workflows/hepta-repository-integrity.yml` |
| `scripts/hepta-runtime-tests/canary-e2e.sh` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta-state-snapshot` | `active` | indirect | `scripts/hepta-immutable-release-tree`, `scripts/hepta-launchd-cutover-bridge`, `scripts/hepta-runtime-tests/canary-e2e.sh` |
| `scripts/hepta-technical-closure.py` | `active` | CI | `.github/workflows/hepta-implementation-readiness.yml`, `.github/workflows/hepta-knowledge-graph-qualification.yml` |
| `scripts/hepta-technical-receipts.py` | `active` | CI | `.github/workflows/hepta-contract-gate.yml` |
| `scripts/hepta-watchdog.sh` | `active` | indirect | `scripts/hepta-immutable-release-tree`, `scripts/hepta-launchd-cutover-bridge`, `scripts/hepta-runtime-tests/canary-e2e.sh` |
| `scripts/hepta_ci_candidate.py` | `active` | CI, indirect | `.github/workflows/hepta-architecture-convergence.yml`, `.github/workflows/hepta-converged-learning.yml`, `.github/workflows/hepta-gap-agentd-process.yml`, `.github/workflows/hepta-inference-maintenance.yml`, `.github/workflows/hepta-lane-f-shadow-qualification.yml`, `.github/workflows/hepta-objective-product-composition.yml`, `scripts/test_hepta_agentd_ci.py` |
| `scripts/hepta_ci_dependencies.py` | `active` | CI, indirect | `.github/workflows/blocking-ci.yml`, `.github/workflows/hepta-consolidated-source.yml`, `scripts/test_hepta_ci_exec.py`, `scripts/test_hepta_ci_module_inputs.py`, `scripts/test_hepta_native_feedback.py`, `scripts/tests/test_hepta_ci_dependencies.py` |
| `scripts/hepta_ci_exec.py` | `active` | CI, indirect | `.github/workflows/blocking-ci.yml`, `.github/workflows/hepta-architecture-convergence.yml`, `.github/workflows/hepta-consolidated-source.yml`, `.github/workflows/hepta-inference-maintenance.yml`, `.github/workflows/hepta-kernel-evidence-qualification.yml`, `scripts/hepta_ci_dependencies.py`, `scripts/hepta_ci_runtime_binaries.py`, `scripts/test_hepta_ci_exec.py`, `scripts/test_hepta_ci_exec_output.py`, `scripts/test_hepta_native_feedback.py`, `scripts/tests/test_hepta_ci_dependencies.py` |
| `scripts/hepta_ci_history.py` | `active` | CI | `.github/workflows/blocking-ci.yml`, `.github/workflows/hepta-architecture-convergence.yml`, `.github/workflows/rust-ci.yml` |
| `scripts/hepta_ci_runtime_binaries.py` | `active` | indirect | `scripts/hepta_ci_dependencies.py`, `scripts/test_hepta_ci_exec.py`, `scripts/test_hepta_native_feedback.py`, `scripts/tests/test_hepta_ci_dependencies.py` |
| `scripts/hepta_ci_scope.py` | `active` | CI, indirect | `.github/workflows/blocking-ci.yml`, `.github/workflows/hepta-architecture-convergence.yml`, `scripts/test_hepta_ci_scope_roots.py`, `scripts/test_hepta_native_feedback.py`, `scripts/tests/test_hepta_ci_dependencies.py` |
| `scripts/hepta_ci_v8.py` | `active` | CI, indirect | `.github/workflows/blocking-ci.yml`, `.github/workflows/hepta-architecture-convergence.yml`, `.github/workflows/hepta-consolidated-source.yml`, `.github/workflows/hepta-gap-agentd-process.yml`, `.github/workflows/hepta-knowledge-graph-qualification.yml`, `scripts/test_hepta_consolidated_scope.py` |
| `scripts/hepta_integration_diagnostics.py` | `active` | CI, indirect | `.github/workflows/hepta-integration-diagnostics.yml`, `scripts/test_hepta_integration_feedback.py` |
| `scripts/hepta_ledger_scale.py` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta_main_protection.py` | `active` | indirect | `scripts/tests/test_hepta_ci_scope.py` |
| `scripts/hepta_metadata.py` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta_module_catalog.py` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta_module_doc_metadata.py` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta_module_registry.py` | `active` | CI | `.github/workflows/hepta-development-docs.yml`, `.github/workflows/hepta-gap-agentd-process.yml` |
| `scripts/hepta_module_source_roots.py` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta_module_views.py` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta_repository_controls.py` | `active` | CI, indirect | `.github/workflows/hepta-self-iteration-activation.yml`, `scripts/tests/test_hepta_ci_scope.py` |
| `scripts/hepta_source_registry_closure.py` | `active` | indirect | `scripts/hepta-docs.py`, `scripts/hepta-gap-closure.py` |
| `scripts/hepta_typed_callers.py` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta_workflow_commands.py` | `candidate-archive` | manual/indirect | — |
| `scripts/hepta_workspace.py` | `active` | CI, indirect | `.github/workflows/hepta-consolidated-source.yml`, `.github/workflows/hepta-development-docs.yml`, `.github/workflows/hepta-gap-agentd-process.yml`, `.github/workflows/hepta-integration-diagnostics.yml`, `.github/workflows/hepta-repository-integrity.yml`, `.github/workflows/rust-ci.yml`, `scripts/test_hepta_native_feedback.py`, `scripts/test_hepta_rust_ci_feedback.py`, `scripts/test_hepta_workspace_inheritance.py` |
| `scripts/install/install.ps1` | `active` | CI | `.github/workflows/rust-release.yml` |
| `scripts/install/install.sh` | `active` | CI | `.github/workflows/rust-release.yml` |
| `scripts/install/test_install_sh.py` | `candidate-archive` | manual/indirect | — |
| `scripts/just-shell.py` | `active` | just/make | `justfile` |
| `scripts/lane_a_foundation_core.py` | `candidate-archive` | manual/indirect | — |
| `scripts/lane_a_foundation_lib.py` | `candidate-archive` | manual/indirect | — |
| `scripts/list-bazel-clippy-targets.sh` | `active` | CI, just/make | `.github/workflows/bazel.yml`, `justfile` |
| `scripts/list-bazel-release-targets.sh` | `active` | CI | `.github/workflows/bazel.yml` |
| `scripts/mcp_conformance/README.md` | `candidate-archive` | manual/indirect | — |
| `scripts/mcp_conformance/codex_conformance_adapter.py` | `candidate-archive` | manual/indirect | — |
| `scripts/mcp_conformance/official_conformance.py` | `candidate-archive` | manual/indirect | — |
| `scripts/mcp_conformance/regression-baseline-v1.json` | `active` | indirect | `scripts/mcp_conformance/README.md` |
| `scripts/mcp_conformance/review-regression-baseline-v1.json` | `active` | indirect | `scripts/mcp_conformance/README.md` |
| `scripts/mcp_conformance/review_regressions.py` | `active` | indirect | `scripts/mcp_conformance/README.md` |
| `scripts/mcp_conformance/run_codex_compliance.py` | `active` | indirect | `scripts/mcp_conformance/README.md` |
| `scripts/mcp_conformance/server.py` | `candidate-archive` | manual/indirect | — |
| `scripts/mcp_conformance/test_codex_compliance.py` | `candidate-archive` | manual/indirect | — |
| `scripts/mcp_conformance/test_official_conformance.py` | `candidate-archive` | manual/indirect | — |
| `scripts/mcp_conformance/test_review_regressions.py` | `candidate-archive` | manual/indirect | — |
| `scripts/mcp_conformance/test_server.py` | `candidate-archive` | manual/indirect | — |
| `scripts/memory_cell_mem1/environment.py` | `candidate-archive` | manual/indirect | — |
| `scripts/memory_cell_mem1/native.py` | `candidate-archive` | manual/indirect | — |
| `scripts/memory_cell_mem1/run.py` | `candidate-archive` | manual/indirect | — |
| `scripts/pyproject.toml` | `active` | indirect | `scripts/test_hepta_format_scope.py` |
| `scripts/readme_toc.py` | `active` | CI | `.github/workflows/blocking-ci.yml`, `.github/workflows/repo-checks.yml` |
| `scripts/run-nextest.py` | `active` | just/make, indirect | `justfile`, `scripts/test_run_nextest.py` |
| `scripts/run_lane_a_native_qualification.sh` | `active` | CI | `.github/workflows/lane-a-foundation.yml` |
| `scripts/run_tui_with_exec_server.sh` | `active` | just/make | `justfile` |
| `scripts/stage_npm_packages.py` | `active` | CI | `.github/workflows/rust-release.yml` |
| `scripts/start-codex-exec.sh` | `candidate-archive` | manual/indirect | — |
| `scripts/test-remote-env.sh` | `active` | CI | `.github/workflows/rust-ci-full-nextest-platform.yml` |
| `scripts/test_format_rustfmt.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_agentd_ci.py` | `active` | CI | `.github/workflows/hepta-gap-agentd-process.yml` |
| `scripts/test_hepta_algorithm_semantics.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_algorithm_workflow.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_branch_policy.py` | `active` | CI | `.github/workflows/hepta-contract-gate.yml` |
| `scripts/test_hepta_candidate_transport_workflow.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_cell_population.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_cargo_entrypoints.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_dependency_scaling.py` | `active` | CI, indirect | `.github/workflows/hepta-repository-integrity.yml`, `scripts/test_hepta_ci_opaque_inputs.py` |
| `scripts/test_hepta_ci_exec.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_exec_deadline.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_exec_output.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_history.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_module_inputs.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_nested_inputs.py` | `active` | CI, indirect | `.github/workflows/hepta-repository-integrity.yml`, `scripts/test_hepta_ci_opaque_inputs.py` |
| `scripts/test_hepta_ci_opaque_inputs.py` | `active` | CI | `.github/workflows/hepta-repository-integrity.yml` |
| `scripts/test_hepta_ci_owner_transitions.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_scope_roots.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_source_identity.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ci_v8.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_cleanup_consumers.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_cleanup_history.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_cognitive_migration_checkout.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_consolidated_scope.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_control_hardening.py` | `active` | CI, indirect | `.github/workflows/hepta-self-iteration-activation.yml`, `scripts/tests/test_hepta_ci_scope.py` |
| `scripts/test_hepta_document_inventory.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_format_scope.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_gap_closure.py` | `active` | indirect | `scripts/hepta-gap-closure.py` |
| `scripts/test_hepta_implementation_git_environment.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_implementation_identity.py` | `active` | CI, indirect | `.github/workflows/hepta-repository-integrity.yml`, `scripts/test_hepta_ci_opaque_inputs.py` |
| `scripts/test_hepta_implementation_maps.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_implementation_source_identity.py` | `active` | CI | `.github/workflows/hepta-repository-integrity.yml` |
| `scripts/test_hepta_integration_feedback.py` | `active` | CI | `.github/workflows/hepta-integration-diagnostics.yml` |
| `scripts/test_hepta_lane_b_owner_registry.py` | `active` | CI | `.github/workflows/hepta-lane-b-truth.yml` |
| `scripts/test_hepta_lane_b_truth.py` | `active` | CI | `.github/workflows/hepta-lane-b-truth.yml` |
| `scripts/test_hepta_lane_d_scope.py` | `active` | indirect | `scripts/hepta-lane-d-semantic-conformance.py` |
| `scripts/test_hepta_lane_e_registry.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_ledger_scale.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_main_protection.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_main_protection_freshness.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_metadata.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_module_catalog.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_module_doc_metadata.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_module_navigation.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_module_projection_membership.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_module_registry.py` | `active` | CI | `.github/workflows/hepta-development-docs.yml` |
| `scripts/test_hepta_module_source_roots.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_module_status_facts.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_native_feedback.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_objective_contracts.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_paper_evidence.py` | `active` | CI | `.github/workflows/hepta-cns-embodiment.yml` |
| `scripts/test_hepta_preflight_logging.py` | `active` | CI | `.github/workflows/hepta-integration-diagnostics.yml` |
| `scripts/test_hepta_readiness_semantics.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_repository_controls.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_rust_ci_feedback.py` | `active` | CI | `.github/workflows/rust-ci.yml` |
| `scripts/test_hepta_source_observation.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_typed_callers.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_verification_profiles.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_workflow_commands.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_workspace.py` | `active` | CI, indirect | `.github/workflows/hepta-repository-integrity.yml`, `.github/workflows/rust-ci.yml`, `scripts/test_hepta_ci_opaque_inputs.py`, `scripts/test_hepta_rust_ci_feedback.py` |
| `scripts/test_hepta_workspace_inheritance.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_hepta_workspace_ownership.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_run_nextest.py` | `candidate-archive` | manual/indirect | — |
| `scripts/test_verify_cargo_lock.py` | `candidate-archive` | manual/indirect | — |
| `scripts/tests/test_hepta_ci_candidate.py` | `candidate-archive` | manual/indirect | — |
| `scripts/tests/test_hepta_ci_dependencies.py` | `candidate-archive` | manual/indirect | — |
| `scripts/tests/test_hepta_ci_scope.py` | `candidate-archive` | manual/indirect | — |
| `scripts/tests/test_hepta_repository_controls.py` | `active` | CI, indirect | `.github/workflows/hepta-self-iteration-activation.yml`, `scripts/test_hepta_ci_scope_roots.py`, `scripts/tests/test_hepta_ci_scope.py` |
| `scripts/tests/test_hepta_rustsec_guard.py` | `candidate-archive` | manual/indirect | — |
| `scripts/uv.lock` | `candidate-archive` | manual/indirect | — |
| `scripts/verify_cargo_lock.py` | `active` | CI, indirect | `.github/workflows/hepta-converged-learning.yml`, `.github/workflows/hepta-lane-d-semantic-conformance.yml`, `.github/workflows/hepta-ndu-recursion.yml`, `.github/workflows/hepta-objective-product-composition.yml`, `scripts/test_verify_cargo_lock.py` |
| `scripts/verify_hepta_callers.py` | `active` | CI | `.github/workflows/repo-checks.yml` |
| `scripts/verify_kernel_authority_map_freshness.py` | `active` | CI | `.github/workflows/lane-a-foundation.yml` |
| `scripts/verify_lane_a_foundation.py` | `active` | CI | `.github/workflows/hepta-kernel-evidence-qualification.yml`, `.github/workflows/lane-a-foundation.yml` |
| `scripts/verify_lane_a_pr_tuple.py` | `active` | CI, indirect | `.github/workflows/lane-a-foundation.yml`, `scripts/test_hepta_ci_source_identity.py` |
| `scripts/verify_openbao_compatibility.py` | `active` | CI, just/make, indirect | `.github/workflows/openbao-compatibility.yml`, `justfile`, `scripts/hepta-docs.py` |
