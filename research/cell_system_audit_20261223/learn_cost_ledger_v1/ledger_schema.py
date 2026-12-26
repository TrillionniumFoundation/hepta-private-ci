"""Strict offline scientific-cost schema; no runtime authority."""
import re

ARMS = ("frozen", "hia_local", "reverse_mode", "box_lsq", "two_sided",
        "last_row", "shuffled_credit")
SEEDS = tuple(range(20261223101, 20261223109))
UNITS = tuple(f"{arm}:{seed}" for arm in ARMS for seed in SEEDS)
ACTIVE_LIMIT_NS, RSS_LIMIT_BYTES, OUTPUT_LIMIT_BYTES = 1200 * 10**9, 2 * 1024**3, 128 * 1024**2
READER_TRAIN_LIMIT, MAX_RECORDS, MAX_INTEGER = 1024, 20000, (1 << 63) - 1
UNIT_STAGES = ("initial_load", "train", "validation_parent", "validation_candidate",
               "publication", "next_use", "E_theta0", "E_adopted1", "E_adopted2", "retention")
SHARED_STAGES = ("build", "prepare_data", "prepare_schedule")
ENGINEERING_STAGES = ("qualification", "engineering_build", "evidence_publication")
TERMINAL, UNRESOLVED = ("COMPLETE", "FAILED", "CANCELLED"), ("RUNNING", "UNKNOWN")
CPU_BASES = ("COMPLETE_PROCESS_TREE", "WORKER_ONLY", "UNKNOWN")
RSS_BASES = ("SIMULTANEOUS_TREE_PEAK", "SIMULTANEOUS_TREE_SAMPLED",
             "SINGLE_PROCESS_PEAK", "MAX_OF_PROCESS_PEAKS", "TREE_PEAK_UPPER_BOUND", "UNKNOWN")
SCALAR_COUNTS = ("reader_completed_records", "native_returned", "host_refusals",
                 "head_decodes", "source_rows", "attention_pairs", "publications", "journal_frames")
INTERVAL_COUNTS = ("reader_calls", "native_calls")
PHASE_FIELDS = {
    "phase_id", "unit", "category", "learning_generation", "stage", "clock_id",
    "started_ns", "finished_ns", "observed_through_ns", "status", "cpu_ns",
    "cpu_coverage", "rss_bytes", "rss_basis", "cgroup_memory_peak_bytes",
    "bytes_written", "retained_unit_output_bytes", "counts", "receipt_sha256",
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def integer(value, name, nullable=False):
    if value is None and nullable:
        return None
    require(type(value) is int and 0 <= value <= MAX_INTEGER, name)
    return value

def short_text(value, name):
    require(type(value) is str and 0 < len(value) <= 256 and
            all(ord(c) >= 32 for c in value), name)
    return value

def digest(value, name):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None, name)
    return value

def interval(value, name):
    require(type(value) is dict and set(value) == {"reserved", "lower", "upper", "exact"},
            name + " schema")
    for key in ("reserved", "lower", "upper"):
        integer(value[key], name + "." + key)
    exact = integer(value["exact"], name + ".exact", nullable=True)
    require(value["lower"] <= value["upper"] <= value["reserved"], name + " bounds")
    if exact is not None:
        require(value["lower"] == value["upper"] == exact, name + " exact bounds")
    return value

def validate_phase(record):
    require(type(record) is dict and set(record) == PHASE_FIELDS, "phase schema")
    short_text(record["phase_id"], "phase_id")
    short_text(record["clock_id"], "clock_id")
    digest(record["receipt_sha256"], "receipt_sha256")
    category, stage, generation = (record[k] for k in ("category", "stage", "learning_generation"))
    if category == "unit_science":
        require(record["unit"] in UNITS, "fixed arm/seed unit")
        integer(generation, "learning_generation")
        require(generation in (0, 1, 2), "learning generation domain")
        require(stage in UNIT_STAGES, "unit scientific stage")
        if stage in ("train", "validation_parent", "validation_candidate", "next_use"):
            require(generation in (1, 2), "learning stage generation")
        if stage.startswith("E_"):
            require(generation == ("E_theta0", "E_adopted1", "E_adopted2").index(stage),
                    "E slot generation")
        if stage == "initial_load":
            require(generation == 0, "initial generation")
    elif category in ("shared_science", "engineering"):
        require(record["unit"] is None and generation is None, "shared identity")
        allowed = SHARED_STAGES if category == "shared_science" else ENGINEERING_STAGES
        require(stage in allowed, "no scientific training hidden as engineering")
        require(record["retained_unit_output_bytes"] is None, "no shared unit output")
    else:
        raise ValueError("category")
    start = integer(record["started_ns"], "started_ns")
    end = integer(record["finished_ns"], "finished_ns", nullable=True)
    observed = integer(record["observed_through_ns"], "observed_through_ns")
    require(observed >= start, "observation before start")
    if record["status"] in TERMINAL:
        require(end is not None and end == observed, "terminal exact finish")
    else:
        require(record["status"] in UNRESOLVED and end is None, "unresolved finish")
    if end is not None:
        require(end >= start, "finish before start")
    for key in ("cpu_ns", "rss_bytes", "cgroup_memory_peak_bytes",
                "bytes_written", "retained_unit_output_bytes"):
        integer(record[key], key, nullable=True)
    require(record["cpu_coverage"] in CPU_BASES, "CPU coverage")
    require(record["rss_basis"] in RSS_BASES, "RSS basis")
    if record["cpu_ns"] is None:
        require(record["cpu_coverage"] == "UNKNOWN", "missing CPU coverage")
    else:
        require(record["cpu_coverage"] != "UNKNOWN", "unidentified CPU")
    if record["rss_bytes"] is None:
        require(record["rss_basis"] == "UNKNOWN", "missing RSS basis")
    else:
        require(record["rss_basis"] != "UNKNOWN", "unidentified RSS")
    counts = record["counts"]
    require(type(counts) is dict and set(counts) == set(SCALAR_COUNTS + INTERVAL_COUNTS),
            "counts schema")
    for key in SCALAR_COUNTS:
        integer(counts[key], key)
    for key in INTERVAL_COUNTS:
        interval(counts[key], key)
    require(counts["reader_completed_records"] <= counts["reader_calls"]["lower"],
            "Reader completed records exceed known calls")
    require(counts["native_returned"] <= counts["native_calls"]["lower"],
            "native returned exceeds known calls")
    if record["status"] == "COMPLETE":
        require(counts["reader_calls"]["exact"] is not None and
                counts["native_calls"]["exact"] is not None, "complete unknown calls")
        require(counts["reader_completed_records"] == counts["reader_calls"]["exact"],
                "complete missing Reader records")
        require(counts["native_returned"] == counts["native_calls"]["exact"],
                "complete missing native returns")
    return record
