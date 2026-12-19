# ROOT review: original-coordinate NDU engineering gate

The complete 356-line helper, 114-line workflow and 82-line protocol were read. ROOT replayed all 17 helper and 7 workflow literal substitutions in both directions and all 8 RUN top-level substitutions against their exact preimages. All 87 pure text/data checks passed. This review did not execute the helper, parse a candidate AST, compile Rust or run tests.

The fixed product source is 428e2a64f20735bbf05ddaa560ee40251677462e, its tree is 03dcc28c9ed65df522990ad613663e0672bbdc25 and its parent/format base is 7ff9f589df37f749516012f453e64ed727470555. The complete codex-hepta-ndu crate runs, with four required individual leaves and no total-case assumption. Existing budgets and the exact two-file fix/format allowlist remain unchanged. The evaluator_tests formatting already present at the source is an input pin only.

ROOT's first checker incorrectly assumed each replacement occurred once. Replacement 13 explicitly declares two occurrences. This observer error is retained below; the checker was corrected to use the declared count, and the candidate did not change. Independent peer 177cf5e719b63463c387f85117692980e0effa0f was read in full and has no blocker in this static scope. The original 645 engineering event is separate and does not cover the Z fix.

A future engineering outcome must be read from its own original run and complete artifacts. This text is not a test success claim.

```json
{
  "observer_error": {
    "scope": "pure source text checker, no candidate execution",
    "error": "helper_unique_13",
    "cause": "ROOT initially required exactly one occurrence, but this reviewed replacement explicitly declares occurrences=2.",
    "source_changed": false
  },
  "checks": [
    {
      "name": "prepared_identity_helper",
      "pass": true
    },
    {
      "name": "prepared_identity_workflow",
      "pass": true
    },
    {
      "name": "prepared_identity_run",
      "pass": true
    },
    {
      "name": "prepared_identity_protocol",
      "pass": true
    },
    {
      "name": "prepared_identity_delta",
      "pass": true
    },
    {
      "name": "prepared_identity_binding",
      "pass": true
    },
    {
      "name": "helper_occurrences_0",
      "pass": true
    },
    {
      "name": "helper_occurrences_1",
      "pass": true
    },
    {
      "name": "helper_occurrences_2",
      "pass": true
    },
    {
      "name": "helper_occurrences_3",
      "pass": true
    },
    {
      "name": "helper_occurrences_4",
      "pass": true
    },
    {
      "name": "helper_occurrences_5",
      "pass": true
    },
    {
      "name": "helper_occurrences_6",
      "pass": true
    },
    {
      "name": "helper_occurrences_7",
      "pass": true
    },
    {
      "name": "helper_occurrences_8",
      "pass": true
    },
    {
      "name": "helper_occurrences_9",
      "pass": true
    },
    {
      "name": "helper_occurrences_10",
      "pass": true
    },
    {
      "name": "helper_occurrences_11",
      "pass": true
    },
    {
      "name": "helper_occurrences_12",
      "pass": true
    },
    {
      "name": "helper_occurrences_13",
      "pass": true
    },
    {
      "name": "helper_occurrences_14",
      "pass": true
    },
    {
      "name": "helper_occurrences_15",
      "pass": true
    },
    {
      "name": "helper_occurrences_16",
      "pass": true
    },
    {
      "name": "helper_forward_exact",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_0",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_1",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_2",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_3",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_4",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_5",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_6",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_7",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_8",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_9",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_10",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_11",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_12",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_13",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_14",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_15",
      "pass": true
    },
    {
      "name": "helper_reverse_occurrences_16",
      "pass": true
    },
    {
      "name": "helper_reverse_exact",
      "pass": true
    },
    {
      "name": "workflow_occurrences_0",
      "pass": true
    },
    {
      "name": "workflow_occurrences_1",
      "pass": true
    },
    {
      "name": "workflow_occurrences_2",
      "pass": true
    },
    {
      "name": "workflow_occurrences_3",
      "pass": true
    },
    {
      "name": "workflow_occurrences_4",
      "pass": true
    },
    {
      "name": "workflow_occurrences_5",
      "pass": true
    },
    {
      "name": "workflow_occurrences_6",
      "pass": true
    },
    {
      "name": "workflow_forward_exact",
      "pass": true
    },
    {
      "name": "workflow_reverse_occurrences_0",
      "pass": true
    },
    {
      "name": "workflow_reverse_occurrences_1",
      "pass": true
    },
    {
      "name": "workflow_reverse_occurrences_2",
      "pass": true
    },
    {
      "name": "workflow_reverse_occurrences_3",
      "pass": true
    },
    {
      "name": "workflow_reverse_occurrences_4",
      "pass": true
    },
    {
      "name": "workflow_reverse_occurrences_5",
      "pass": true
    },
    {
      "name": "workflow_reverse_occurrences_6",
      "pass": true
    },
    {
      "name": "workflow_reverse_exact",
      "pass": true
    },
    {
      "name": "fixed_source",
      "pass": true
    },
    {
      "name": "70_pins",
      "pass": true
    },
    {
      "name": "whole_package",
      "pass": true
    },
    {
      "name": "two_changed_rust",
      "pass": true
    },
    {
      "name": "new_pin_codex-rs/hepta-ndu/src/coefficient_profile.rs",
      "pass": true
    },
    {
      "name": "new_pin_codex-rs/hepta-ndu/src/coefficient_profile_tests.rs",
      "pass": true
    },
    {
      "name": "run_old_schema",
      "pass": true
    },
    {
      "name": "run_old_source_commit",
      "pass": true
    },
    {
      "name": "run_old_source_tree",
      "pass": true
    },
    {
      "name": "run_old_base_commit",
      "pass": true
    },
    {
      "name": "run_old_pins",
      "pass": true
    },
    {
      "name": "run_old_changed_rust",
      "pass": true
    },
    {
      "name": "run_old_required_tests",
      "pass": true
    },
    {
      "name": "run_old_engineering_sources",
      "pass": true
    },
    {
      "name": "run_forward_original",
      "pass": true
    },
    {
      "name": "run_reverse_field_engineering_sources",
      "pass": true
    },
    {
      "name": "run_reverse_field_required_tests",
      "pass": true
    },
    {
      "name": "run_reverse_field_changed_rust",
      "pass": true
    },
    {
      "name": "run_reverse_field_pins",
      "pass": true
    },
    {
      "name": "run_reverse_field_base_commit",
      "pass": true
    },
    {
      "name": "run_reverse_field_source_tree",
      "pass": true
    },
    {
      "name": "run_reverse_field_source_commit",
      "pass": true
    },
    {
      "name": "run_reverse_field_schema",
      "pass": true
    },
    {
      "name": "run_reverse_original",
      "pass": true
    },
    {
      "name": "source_bindings_equal",
      "pass": true
    },
    {
      "name": "fixed_parent_and_tree",
      "pass": true
    },
    {
      "name": "single_commit_distance",
      "pass": true
    },
    {
      "name": "engineer_pin_experiments/multimodal_output_portfolio/control/continuation_20261217/ndu_original_coordinate_actions_v1/run_ndu_original_coordinate_ci.py",
      "pass": true
    },
    {
      "name": "engineer_pin_.github/workflows/ndu-original-coordinate-engineering-v1.yml",
      "pass": true
    }
  ]
}
```
