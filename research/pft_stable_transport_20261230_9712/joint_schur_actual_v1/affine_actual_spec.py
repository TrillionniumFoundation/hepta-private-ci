"""Frozen metadata for one existing-data affine audit; no science at import."""
VERSION = "pft.exact-affine-existing-data.v1"
CORE_COMMIT = "784855b72a901ec361b1f5ffed3a4e91faa24383"
RESULTS_COMMIT = "cd22ed74ebb6943f146a3e62225a9d8e825d9a96"
AUDIT_TREE = "7dc9951ff3ffccf70923da1a2d5b660c6e709683"
AUDIT_SOURCE_SHA = "594f0957cc8b2e4769f95df80bf48ba3005b83248161576e48e50866d55d30c3"
CORE_PINS = {
    "affine_contract.py": {"bytes": 9383, "sha256": "dd5a40cff35c586a1c3b6a4f882fa310b3196c41cbf8fa6af4ac9d35fa65b060"},
    "affine_linear.py": {"bytes": 5686, "sha256": "6d66bd12659b6181f531ea0286e2b66e59f7cfffc2d083dd3796ad3d3a4dc1c2"},
    "affine_lift.py": {"bytes": 8116, "sha256": "9fc99cd72ce7923e35a8c8da1a020bfd196b9728f930888b726688a037366c20"},
    "wire_process_cleanup_v2.py": {"bytes": 5292, "sha256": "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"},
}
SOURCE_FILES = tuple(CORE_PINS) + (
    "affine_actual_spec.py", "affine_actual_inputs.py", "affine_actual_run.py")
DATA_FILES = ("AFFINE_INPUT_V1.json",)
INPUT_TREE = "9267f7e60450650bb3a4e84a39106d5bb7b65d3f"
INPUT_BLOB = "2452d4ad33131196a4ec07ad93d9fdbd38faf1fa"
INPUT_PIN = {"bytes": 86463, "sha256": "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"}
CAPSULE_PIN = {"bytes": 42008, "sha256": "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8"}
AUDIT_STDOUT_PIN = {"bytes": 75459, "sha256": "4dd01acec9930f1cd35fcee45ee21eb2e106fb024d9c3ba221bd4bb0d1a59f46"}
RESULTS_PIN = {"bytes": 509760, "sha256": "6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e"}
ARCHIVE_PIN = {"bytes": 31448929, "sha256": "5ccc579ee8c3f1600025108fe8cd1739d1971b5d7203a48047c1420b42f6ed2b"}
SCIENCE_FREEZE_SHA = "641a4ae2712e0d3ee15cebd33ea4c63a2ee7dfa8c9a97a741444b8ae5203cbf1"
CHECKPOINT_SHA = "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"
PARENT_HEAD_SHA = "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6"
ROW_IDS = [0, 2502, 4797]
BLOCKS = [[0, 32], [32, 64], [64, 96], [96, 128]]
CORE_CAPS = {"max_d": 128, "max_m": 44, "max_k": 3, "max_blocks": 16,
             "input_bits": 2048, "bit_cap": 32768, "work_cap": 1500000,
             "input_hash_byte_cap": 8388608}
LIMITS = {"cpu_soft_seconds": 450, "cpu_hard_seconds": 460,
          "address_space_bytes": 536870912, "cpus": 1, "nice_min": 15,
          "child_wall_seconds": 480, "cleanup_seconds": 5,
          "witness_bytes": 13631488, "trace_bytes": 262144,
          "summary_bytes": 524288, "intent_bytes": 32768,
          "each_log_bytes": 65536, "operator_bytes": 262144,
          "exported_artifacts_bytes": 16777216,
          "source_file_bytes": 65536, "bundle_unpacked_bytes": 1048576,
          "source_bytes": 262144, "input_file_bytes": 131072}
NORMAL_PROFILE = "public-ml-600s-work1g-art32m-v1"
NORMAL_CONTRACT_SHA = "ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc"
TASK_DIRECTORY = "pft971240_exact_affine_real_v1"
REQUEST_ID = "pft971240-exact-affine-real-v1"
PROBLEM = {
    "d": 128, "m": 44, "k": 3, "protected_count": 32, "target_count": 12,
    "head_row_ids": ROW_IDS, "physical_blocks": BLOCKS,
    "coordinate_metric": "euclidean_mu1", "dual": None,
    "core_calls_authorized": 1, "physical_workers": 1,
    "block_execution": "four predeclared physical-coordinate blocks, one process serial",
    "target_role": "fixed exact dyadics from wanted_delta_f64; not softmax reoptimization",
    "capsule_numeric_segments": 5, "capsule_numeric_f32_words": 6400,
    "capsule_numeric_i64_words": 3, "target_f64_dyadics": 36,
    "unused_development_hidden_numeric_words": 0,
    "model_calls": 0, "npz_decodes": 0, "checkpoint_reads": 0, "new_f32_casts": 0,
    "automatic_retry": False,
}
# name, offset, bytes, shape, dtype, producer NPZ, NPY member, raw payload SHA.
SEGMENTS = (
    ("teacher_hidden", 0, 6144, [12, 128], "float32", "KL_TEACHER.npz", "hidden.npy",
     "5c4183279a4df4f13f449d1e202399f5cbff43d64f18139329504d93ebacb4b0"),
    ("protect_hidden", 6144, 16384, [32, 128], "float32", "KL_PROTECT.npz", "hidden.npy",
     "669d88a76032fd23471b7ea5ed0054ca3cb741ec128b9808a25c91acb9916f5b"),
    ("original_rows", 22528, 1536, [3, 128], "float32", "KL_PATCH.npz", "original_rows.npy",
     "c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab"),
    ("rows", 24064, 1536, [3, 128], "float32", "KL_PATCH.npz", "rows.npy",
     "ec4d3bcfa142c962a25308b1be9b8300083116e91c099b88a556a1d6aeba978e"),
    ("row_ids", 25600, 24, [3], "int64", "KL_PATCH.npz", "row_ids.npy",
     "63590eff9d42e916dfa709c74533bffac52436044056dafcb230a98096266da4"),
    ("parent_new32_hidden", 25624, 16384, [32, 128], "float32", "PARENT_NEW32.npz", "hidden.npy",
     "24f1ffcdce6daf99d3c94b57573291faffe6754e0b139f2f74e17e0838ed85a9"),
)
WANTED_HEX = [["0x1.00d9c14a2d7a0p-1","0x1.15af050fb18e8p+3","0x1.00d9fa20674a0p-1"],["0x1.01c5d45af2740p-2","0x1.01c644c3da540p-2","0x1.92fd20e51ebd4p+2"],["0x1.059b3e328d5abp+3","-0x1.9b51c6fe792d0p-1","-0x1.d210f84474f50p-1"],["0x1.a9bee9ba60880p-4","0x1.a9beadade6b80p-4","0x1.ddbeec008ae6ap+2"],["0x1.ef7c8f1a91ec0p-3","0x1.7ef5985ec337ep+2","0x1.ef7c977c84260p-3"],["0x1.7b076ceaf2c68p+2","-0x1.2bdb56b326a80p+0","-0x1.951c19fe6d080p-2"],["0x1.a7f5534ecccb0p-1","0x1.6ae384c79864bp+3","0x1.a7f514992c0b0p-1"],["0x1.c322e7e6b3a60p-2","0x1.152807abf6917p+3","0x1.c322e72e9fe60p-2"],["0x1.a4a203cc6b32ep+2","-0x1.475bc1c7feca8p+0","-0x1.dac586691e280p-4"],["0x1.81fdfc9b092b0p-1","0x1.81fe19f12a2b0p-1","0x1.3d84ae0359e5fp+3"],["0x1.e9b6e13c0ad40p-2","0x1.e9b753f151840p-2","0x1.af94b46ea685cp+2"],["0x1.20325e89ca3aap+3","-0x1.ab48b7ac429e0p-1","-0x1.c36027952da60p-1"]]

EXPECTED_CONSTRUCTION = {
    "K": "columns=protect hidden32 followed by teacher hidden12; d by m",
    "P": "exact values of original_rows F32; k by d",
    "Y": "exact values of rows F32; k by d",
    "B": "exact P K plus zero protected increments and transpose(wanted_delta_f64) target increments",
    "stored_f32": "unmodified rows segment; absolute weights, not rounded subtraction",
    "dual": None, "physical_blocks": BLOCKS,
    "physical_execution": "single process serial blocks; no network-speed claim",
}
