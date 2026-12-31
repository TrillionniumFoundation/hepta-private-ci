"""Literal type layouts for lossless originals, not source authentication."""
SCHEMAS = {
 "affine_observation_floor_v1.contract.CountEndpoint": ("belief", "kernel"),
 "affine_observation_floor_v1.contract.FloorBinding":
  ("innovation_id", "output_semantics_digest", "encoder_generations",
   "generator_generations", "emission_generations", "critic_generations",
   "upstream_source_identity", "upstream_evidence_identity"),
 "affine_observation_floor_v1.contract.FloorRequest":
  ("outcome_ids", "base", "end", "q", "r", "binding"),
 "affine_observation_floor_v1.contract.BranchFloor":
  ("outcome_id", "support", "a", "c", "s", "basic_numerator", "improved_numerator"),
 "affine_observation_floor_v1.contract.FloorResult":
  ("outcome_ids", "branches", "denominator_exponent", "global_basic_numerator",
   "global_improved_numerator", "all_branches_positive", "source_identity",
   "evidence_identity", "source_wire", "evidence_wire", "binding", "work",
   "true_joint_law_floor", "physical_calibration", "full_host_cost",
   "execution_authority", "scope"),
 "affine_observation_floor_v1.bridge.BoundFloorRequest":
  ("request", "work", "original_wire_bytes_verified", "scope"),
 "dyadic_endpoint_v1.contract.SourceBinding":
  ("innovation_id", "output_semantics_digest", "encoder_generations",
   "generator_generations", "emission_generations", "critic_generations",
   "upstream_error_wire"),
 "dyadic_endpoint_v1.contract.EndpointGrid": ("belief", "kernel", "critics"),
 "dyadic_endpoint_v1.contract.EndpointErrors":
  ("belief", "kernel", "critics", "belief_l1", "kernel_row_l1",
   "critic_max_abs", "dropped_belief", "dropped_kernel"),
 "dyadic_endpoint_v1.contract.Ratio": ("numerator", "denominator"),
 "dyadic_endpoint_v1.contract.QuantizationBounds":
  ("belief_endpoint_l1", "kernel_endpoint_row_l1", "belief_secant_l1",
   "kernel_secant_row_l1", "critic_endpoint_max", "critic_secant_max", "scope"),
 "dyadic_endpoint_v1.contract.WireIdentity": ("bytes", "sha256"),
 "dyadic_endpoint_v1.contract.WorkSnapshot":
  ("attempts", "completed", "by_kind", "operation_limit", "elapsed_ns",
   "deadline_ns", "expired", "maximum_integer_bits_observed"),
 "dyadic_endpoint_v1.contract.QuantizedBridge":
  ("backend", "base_grid", "end_grid", "base_errors", "end_errors", "bounds",
   "q", "r", "binding", "source_identity", "evidence_identity", "source_wire",
   "evidence_wire", "work", "execution_authority", "full_host_cost",
   "physical_calibration", "upstream_error_evidence_verified", "scope"),
 "joint_mass_trainable_critic_v1.contract.JointDirection":
  ("outcome_ids", "belief", "kernel", "belief_direction", "kernel_direction",
   "critics", "critic_direction", "feasible_radius"),
}
ENUM_CLASS = "affine_observation_floor_v1.contract.SupportKind"
ENUM_VALUES = ("CLOSED_SEGMENT_POSITIVE", "IDENTICALLY_ZERO", "BIRTH_AT_LEFT",
               "DEATH_AT_RIGHT", "INTERIOR_ONLY")
