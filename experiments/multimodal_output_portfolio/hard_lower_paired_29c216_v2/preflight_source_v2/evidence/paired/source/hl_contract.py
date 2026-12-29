"""Fixed development comparison. Constants are a new, unexecuted profile."""
PROFILE = "ndu.mm4.hard-lower.paired-once.v2"
LOWER_SOURCE = "2c784c958b1f1d49d9ac53aaf5a70fa1fe83d541862767818d9d432ab13ef479"
BASE_SOURCE = "128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0"
PUBLIC_SOURCE = "170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d"
SOURCE_BYTES_CAP = 8 << 20
FILE_CAP = 32 << 20
METADATA_CAP = 32 << 20
RAW_UNIQUE_CAP = 8 << 30
EVIDENCE_DISK_CAP = 2 << 30
ARM_ARCHIVE_CAP = 9 << 28
MAX_ENTRIES = 24000
MAX_ARCHIVE_MEMBERS = 100000
MATH_WALL = 1100
MATH_CPU = (1150, 1200)
READBACK_WALL = 700
READBACK_CPU = (600, 650)
CHILD_AS = 2 << 30
OUTER_WALL = 3700
NORMAL_WALL = 3800
NORMAL_MEMORY = 3 << 30
OUTER_CPU_SOFT = 90
OUTER_INHERITED_CPU_HARD = 1250
OUTER_FINAL_CPU_HARD = 120
OUTER_AS = 512 << 20
FREE_DISK = 12 << 30
CHILD_LOG_CAP = 1 << 20
SOURCE_INSTALL_WALL = 60
SOURCE_INSTALL_CPU = (40, 45)
SOURCE_INSTALL_AS = 256 << 20
ARMS = ("joint", "direct")
RELEASE_PHASES = {"joint": ("joint_before_hard", "joint_after_hard"),
                  "direct": ("direct_before_hard", "direct_after_hard")}
EXPECTED_RECORDER_CALLS = {"inputs": 65, "checkpoint": 61,
    "joint_before_hard": 1491, "joint_after_hard": 1491,
    "direct_before_hard": 749, "direct_after_hard": 749}
EXPECTED_NATIVE = {"joint": {"HELLO": 1, "LINEARIZE": 32, "VJP": 8, "QUIT": 1},
                   "direct": {"HELLO": 0, "LINEARIZE": 0, "VJP": 0, "QUIT": 0}}
EXPECTED_TERMINALS = {"joint": 36, "direct": 4}
EXPECTED_PAYLOADS = {"joint": 384, "direct": 256}
EXPECTED_LOWER_CALLS = {"joint": 180, "direct": 20}
ROG_ROOT = "/home/qian-qi/work/ndu-hard-lower-paired-29c21622-20261227-v2"
NORMAL_KEY = "ndu-hard-lower-paired-first-29c21622-20261227-v2"


def limits():
    return {"math_per_arm": {"wall_seconds": MATH_WALL, "cpu_soft_hard": list(MATH_CPU),
            "address_space_bytes": CHILD_AS, "logical_unique_raw_bytes": RAW_UNIQUE_CAP,
            "evidence_disk_bytes": EVIDENCE_DISK_CAP, "metadata_bytes": METADATA_CAP},
        "readback_per_arm": {"wall_seconds": READBACK_WALL, "cpu_soft_hard": list(READBACK_CPU),
            "address_space_bytes": CHILD_AS, "archive_bytes": ARM_ARCHIVE_CAP},
        "outer": {"wall_seconds": OUTER_WALL, "normal_timeout_seconds": NORMAL_WALL,
            "normal_cgroup_memory_max_bytes": NORMAL_MEMORY,
            "cpu_soft": OUTER_CPU_SOFT, "cpu_hard_before_last_fork": OUTER_INHERITED_CPU_HARD,
            "cpu_hard_after_last_fork": OUTER_FINAL_CPU_HARD, "address_space_soft_bytes": OUTER_AS,
            "address_space_hard_before_last_fork": CHILD_AS,
            "address_space_hard_after_last_fork": OUTER_AS,
            "required_free_disk_bytes": FREE_DISK, "child_log_cap_per_stream": CHILD_LOG_CAP},
        "native_separate_process": {"cpu_soft_hard": [20, 25], "address_space_bytes": 128 << 20,
            "command_seconds": 5, "accumulated_IO_seconds": 60},
        "cpu600_art96_cloud_profile_admitted": False,
        "limits_are_caps_not_measured_consumption": True}
