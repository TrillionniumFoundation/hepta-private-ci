"""Fixed first qualification scope; no data-dependent substitutions."""
CORE_SOURCE_SHA = "d87276f48fa1cc375f5e641e1945a5219967d4f5ac4bcf20617722a80105d58a"
DATA_SOURCE_SHA = "248ef289ae44395f31eb1bc013a990169437b67501fc3d6d164bc37d113edc1d"
REQUESTS = ("davis:train:bear:w0000", "davis:validation:blackswan:w0000",
    "davis:test:bmx-trees:w0000", "davis:test:scooter-black:w0000")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
FULL_LIMITS = (2506240,10,476,52288)
EXPECTED_FULL_PATHS = 11
MAX_NATIVE_ATTEMPTS = 16
MAX_SUCCESSFUL_NATIVE = 15
MAX_MODEL_ROOTS = 101
MAX_MODEL_MACS = 26733568
MAX_MODEL_EVENTS = 5352
MAX_LOGICAL_OUTPUT_BYTES = 572032
MAX_DECIMAL_ROOTS = 2538
DECIMAL_PER_NDU_PATH = 468
INTERNAL_SECONDS = 540
TREE_SECONDS = 600
OUTER_SECONDS = 900
SOURCE_CREATION_IS_EXECUTION = False
FIXED_KEYS = ("direct_copy_and_video", "functional_learned_and_video", "functional_absent_and_video")
