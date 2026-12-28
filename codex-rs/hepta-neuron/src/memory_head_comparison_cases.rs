//! Exact frozen CASES_V1.json bytes; witness fields are never optimizer inputs.
pub(super) const JSON: &str = r##"{
  "schema": "hepta.memory-head-fixed-feature-comparison.cases.v1",
  "status": "frozen prospective data; no numerical case executed",
  "base": "23d4fa4a5917475272c445976a004580cb9823a5",
  "units": {
    "first_layer_words": "i16 Q12",
    "second_layer_words": "i16 Q12",
    "raw_inputs": "i16 Q12",
    "targets": "i64 Q24",
    "q12": 4096,
    "q24": 16777216,
    "matrix_order": "C row-major; bias last row"
  },
  "identities": {
    "encoder_domain": "hepta.memory-head-comparison.synthetic-encoder.v1",
    "objective_domain": "hepta.memory-head-comparison.synthetic-objective.v1",
    "objective_suffix": "exact case_id ASCII",
    "source_authority": "none; declarations only"
  },
  "common": {
    "maximum_delta_l2": 0.015625,
    "maximum_delta_l2_exact": "1/64",
    "maximum_constraint_residual_q24": 0,
    "gradient_step": 1,
    "gradient_maximum_updates": 4096,
    "float_residual_limit": 1e-10,
    "row_normalization": "actual augmented hidden row / sequential hypot norm",
    "repeat_count": 6,
    "candidate_materializations_per_arm_max": 1,
    "consistent_duplicate_merge": "disabled symmetrically; full original row multiplicity retained",
    "cross_arm_feature_cache": "none; each complete invocation pays its own actual preparation"
  },
  "cases": [
    {
      "id": "C01",
      "name": "bias_replacement",
      "dimensions": [1, 1, 1],
      "first_layer": [
        [4096],
        [0]
      ],
      "source_head": [
        [0],
        [-1]
      ],
      "constraints": [
        {
          "input": [0],
          "goal": {
            "ReplaceLogitsQ24": [4096]
          }
        }
      ],
      "maximum_raw_logit_delta_q24": 16384,
      "analytic_class": "integer_feasible",
      "witness_head_for_review_only": [
        [0],
        [1]
      ]
    },
    {
      "id": "C02",
      "name": "retain_and_change",
      "dimensions": [1, 1, 1],
      "first_layer": [
        [4096],
        [0]
      ],
      "source_head": [
        [0],
        [-1]
      ],
      "constraints": [
        {
          "input": [-4096],
          "goal": "PreserveLogits"
        },
        {
          "input": [4096],
          "goal": {
            "ReplaceLogitsQ24": [12288]
          }
        }
      ],
      "maximum_raw_logit_delta_q24": 16384,
      "analytic_class": "integer_feasible",
      "witness_head_for_review_only": [
        [2],
        [1]
      ]
    },
    {
      "id": "C03",
      "name": "taller_multi_output",
      "dimensions": [8, 8, 4],
      "first_layer": [
        [4096, 0, 0, 0, 0, 0, 0, 0],
        [0, 4096, 0, 0, 0, 0, 0, 0],
        [0, 0, 4096, 0, 0, 0, 0, 0],
        [0, 0, 0, 4096, 0, 0, 0, 0],
        [0, 0, 0, 0, 4096, 0, 0, 0],
        [0, 0, 0, 0, 0, 4096, 0, 0],
        [0, 0, 0, 0, 0, 0, 4096, 0],
        [0, 0, 0, 0, 0, 0, 0, 4096],
        [0, 0, 0, 0, 0, 0, 0, 0]
      ],
      "source_head": [
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [-8, -8, -8, -8]
      ],
      "constraints": [
        {
          "input": [0, 0, 0, 0, 0, 0, 0, 0],
          "goal": "PreserveLogits"
        },
        {
          "input": [4096, 0, 0, 0, 0, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [0, -32768, -32768, -32768]
          }
        },
        {
          "input": [-4096, 0, 0, 0, 0, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-65536, -32768, -32768, -32768]
          }
        },
        {
          "input": [0, 4096, 0, 0, 0, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, 0, -32768, -32768]
          }
        },
        {
          "input": [0, -4096, 0, 0, 0, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -65536, -32768, -32768]
          }
        },
        {
          "input": [0, 0, 4096, 0, 0, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, 0, -32768]
          }
        },
        {
          "input": [0, 0, -4096, 0, 0, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -65536, -32768]
          }
        },
        {
          "input": [0, 0, 0, 4096, 0, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, 0]
          }
        },
        {
          "input": [0, 0, 0, -4096, 0, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -65536]
          }
        },
        {
          "input": [0, 0, 0, 0, 4096, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -32768]
          }
        },
        {
          "input": [0, 0, 0, 0, -4096, 0, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -32768]
          }
        },
        {
          "input": [0, 0, 0, 0, 0, 4096, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -32768]
          }
        },
        {
          "input": [0, 0, 0, 0, 0, -4096, 0, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -32768]
          }
        },
        {
          "input": [0, 0, 0, 0, 0, 0, 4096, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -32768]
          }
        },
        {
          "input": [0, 0, 0, 0, 0, 0, -4096, 0],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -32768]
          }
        },
        {
          "input": [0, 0, 0, 0, 0, 0, 0, 4096],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -32768]
          }
        },
        {
          "input": [0, 0, 0, 0, 0, 0, 0, -4096],
          "goal": {
            "ReplaceLogitsQ24": [-32768, -32768, -32768, -32768]
          }
        }
      ],
      "maximum_raw_logit_delta_q24": 32768,
      "analytic_class": "integer_feasible",
      "witness_head_for_review_only": [
        [8, 0, 0, 0],
        [0, 8, 0, 0],
        [0, 0, 8, 0],
        [0, 0, 0, 8],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [-8, -8, -8, -8]
      ]
    },
    {
      "id": "C04",
      "name": "nearly_dependent_features",
      "dimensions": [2, 2, 1],
      "first_layer": [
        [4096, 0],
        [0, 4096],
        [0, 0]
      ],
      "source_head": [
        [0],
        [0],
        [-1]
      ],
      "constraints": [
        {
          "input": [4096, 0],
          "goal": "PreserveLogits"
        },
        {
          "input": [4096, 1],
          "goal": {
            "ReplaceLogitsQ24": [-4080]
          }
        }
      ],
      "maximum_raw_logit_delta_q24": 65536,
      "analytic_class": "integer_feasible",
      "witness_head_for_review_only": [
        [0],
        [16],
        [-1]
      ]
    },
    {
      "id": "C05",
      "name": "hidden_alias_conflict",
      "dimensions": [1, 1, 1],
      "first_layer": [
        [8192],
        [0]
      ],
      "source_head": [
        [0],
        [-1]
      ],
      "constraints": [
        {
          "input": [2048],
          "goal": "PreserveLogits"
        },
        {
          "input": [4096],
          "goal": {
            "ReplaceLogitsQ24": [4096]
          }
        }
      ],
      "maximum_raw_logit_delta_q24": 16384,
      "analytic_class": "inconsistent_equal_hidden_rows",
      "witness_head_for_review_only": null
    },
    {
      "id": "C06",
      "name": "affine_representation_conflict",
      "dimensions": [1, 1, 1],
      "first_layer": [
        [4096],
        [0]
      ],
      "source_head": [
        [0],
        [-1]
      ],
      "constraints": [
        {
          "input": [-4096],
          "goal": "PreserveLogits"
        },
        {
          "input": [0],
          "goal": {
            "ReplaceLogitsQ24": [4096]
          }
        },
        {
          "input": [4096],
          "goal": "PreserveLogits"
        }
      ],
      "maximum_raw_logit_delta_q24": 16384,
      "analytic_class": "inconsistent_distinct_hidden_rows",
      "witness_head_for_review_only": null
    },
    {
      "id": "C07",
      "name": "integer_lattice_conflict",
      "dimensions": [1, 1, 1],
      "first_layer": [
        [4096],
        [0]
      ],
      "source_head": [
        [0],
        [-1]
      ],
      "constraints": [
        {
          "input": [0],
          "goal": {
            "ReplaceLogitsQ24": [1]
          }
        }
      ],
      "maximum_raw_logit_delta_q24": 8192,
      "analytic_class": "real_feasible_integer_infeasible",
      "witness_head_for_review_only": null
    },
    {
      "id": "C08",
      "name": "whole_head_budget_conflict",
      "dimensions": [1, 1, 1],
      "first_layer": [
        [4096],
        [0]
      ],
      "source_head": [
        [0],
        [-1]
      ],
      "constraints": [
        {
          "input": [-4096],
          "goal": "PreserveLogits"
        },
        {
          "input": [4096],
          "goal": {
            "ReplaceLogitsQ24": [12288]
          }
        }
      ],
      "maximum_raw_logit_delta_q24": 12288,
      "analytic_class": "integer_targets_require_excess_drift",
      "witness_head_for_review_only": [
        [2],
        [1]
      ],
      "witness_is_admissible": false
    }
  ]
}
"##;
