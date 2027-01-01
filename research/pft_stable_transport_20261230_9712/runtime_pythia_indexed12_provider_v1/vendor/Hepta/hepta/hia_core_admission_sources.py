"""Python source inventory for Core admission in proof receipts.

This explicit inventory covers verify_program, primitive and structured
admission, JSON/hash/selection bridges, and the native-helper lookup checks.
The inventory itself is included so its membership is part of every identity.

Execution-observation and interpreter entry points are separate consumers.
Worker bundle construction is an external custody boundary; its constructor
imports are not part of Core admission. The import-closure regression records
those entry points explicitly. The v4 artifact owner's checks are included;
its construction and independent artifact-store calls remain separate entry
points. Selected native source/image manifests retain
their existing custody checks; these source hashes do not attest loaded memory
or prove checker, solver, producer, or ISA correctness.

This module contains only metadata. Reading it never imports a producer or
activates a native helper.
"""

CORE_ADMISSION_SOURCE_FILES = (
    "hia_arm64_encoding_native.py",
    "hia_arm64_object_container_native.py",
    "hia_arm64_scalar_lowering_native.py",
    "hia_arm64_scalar_packet_native.py",
    "hia_capability_flow.py",
    "hia_capability_renaming_native.py",
    "hia_composite_constructor_errors.py",
    "hia_composite_constructor_native.py",
    "hia_composite_function_tokens.py",
    "hia_composite_functions_errors.py",
    "hia_composite_functions_native.py",
    "hia_composite_origin.py",
    "hia_composite_outer_native.py",
    "hia_composite_types_native.py",
    "hia_core_admission_native.py",
    "hia_core_admission_sources.py",
    "hia_core_json_frontend_native.py",
    "hia_core_json_intake_native.py",
    "hia_core_module_graph_image.py",
    "hia_function_shape_native.py",
    "hia_instruction_policy_native.py",
    "hia_json_canonical_native.py",
    "hia_json_decode.py",
    "hia_json_decode_native.py",
    "hia_json_preflight.py",
    "hia_json_preflight_native.py",
    "hia_loaded_source.py",
    "hia_module_core_json_intake.py",
    "hia_native_admission_io.py",
    "hia_native_helpers.py",
    "hia_opcodes.py",
    "hia_producer_scope_state.py",
    "hia_program.py",
    "hia_program_composite.py",
    "hia_program_shape_native.py",
    "hia_scalar_helper_module_frontend_native.py",
    "hia_scalar_module_object_native.py",
    "hia_schema.py",
    "hia_sha256_native.py",
    "hia_sha256_stream_native.py",
    "hia_task_helpers_native.py",
    "hia_worker_artifact_bundle.py",
    "hia_worker_bundle.py",
    "hia_worker_scheduling_bundle.py",
)
