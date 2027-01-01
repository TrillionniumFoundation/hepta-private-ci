"""Shared source membership for cold identity and the current module selector.

The generated support contract is additionally pinned by the selector. It is
excluded here because a generated contract cannot contain its own digest.
"""

DIRECTORIES = ("hepta", "tools", "experiments/hia_compiler_modules_v4",
    "experiments/hia_compiler_modules_v5", "experiments/hia_compiler_modules_v5_workspace",
    "experiments/hia_compiler_modules_v5_install", "experiments/hia_compiler_modules_v5_worker",
    "experiments/hia_compiler_owners_modular",
    "experiments/hia_word64_consumers", "experiments/hia_compiler_modules_v9_worker",
    "experiments/hia_compiler_modules_v9_generations")

EXTRA = (
    "hepta/hia_binary64_gemm2x128_reference.hepta",
    "hepta/hia_binary64_r50_reference.hepta",
    "examples/hia_bootstrap/selfhost.hepta",
    "examples/hia_bootstrap/core_admission.hepta",
    "examples/hia_bootstrap/json_decode.hepta",
    "examples/hia_bootstrap/json_canonical.hepta",
    "examples/hia_bootstrap/core_json_frontend.hepta",
    "examples/hia_bootstrap/core_json_cli_packer.hepta",
    "examples/hia_bootstrap/core_module_graph.hepta",
    "examples/hia_bootstrap/bytesum.hepta",
    "experiments/hia_compiler_owners_modular/frontend_bool_ops.hepta",
    "experiments/hia_compiler_owners_modular/frontend_bool_ops.json",
    "experiments/hia_compiler_owners_modular/frontend_bool_word64_ops.hepta",
    "experiments/hia_compiler_owners_modular/frontend_bool_word64_ops.json",
    "experiments/hia_word64_consumers/word64_sources/object_precise_word64.hepta",
    "experiments/hia_word64_consumers/word64_sources/object_precise_word64.json",
    "experiments/hia_word64_consumers/word64_sources/object_recursive_bool_word64.hepta",
    "experiments/hia_word64_consumers/word64_sources/object_recursive_bool_word64.json",
    "experiments/hia_compiler_modules_v5/sources/compiler_module_v5_linker.hepta",
    "experiments/hia_compiler_modules_v5_install/bridge_packer.hepta",
    "experiments/hia_compiler_modules_v9_worker/README.md",
    "experiments/hia_compiler_modules_v9_generations/README.md",
    "tests/test_hia_module_compiler_v9_generations.py",
    "tests/test_hia_module_compiler_v9_generation_installation.py",
    "tests/test_hia_module_mcp_generational.py",
    "tests/hia_borrowed_cfg_owned_adapter.py",
    "tests/test_hia_module_compiler_v9_producer.py",
    "tests/test_hia_module_compiler_v9_core_producer.py",
    "tests/test_hia_module_compiler_v9_generation_core.py",
    "docs/HIA_M3_NATIVE_CORE_COMPOSITION.md",
    "tests/test_hia_module_compiler_v9_generation_json.py",
    "tests/test_hia_agent_runner_storage.py",
    "docs/HIA_M3_NATIVE_JSON_CORE_COMPOSITION.md",
)
