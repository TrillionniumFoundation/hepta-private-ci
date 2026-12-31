"""Frozen transport limits only; importing this module performs no science."""
REQUEST = "ndu-f64-residual32-ca8ebade3ce1-v2"
FREEZE_SHA = "74dbdd11328f8da8bc8646a09bb9792c9b58b2e2dcd2688599749e030f08d6b7"
CAPS = {
    "cpu_affinity": 1, "as_bytes": 536870912,
    "science_file_bytes": 4194304, "science_files": 274, "science_bytes": 67108864,
    "actual_files": 288, "actual_bytes": 83886080,
    "static_files": 96, "static_bytes": 2097152, "stage_files": 384,
    "worker_with_archives_bytes": 176160768, "collect_with_platform_logs_bytes": 109051904,
    "archive_file_bytes": 33554432, "archive_count": 4, "archive_total_bytes": 87031808,
    "delivery_bytes": 524288, "host_text_bytes": 131072, "platform_log_reserved_bytes": 16777216,
    "phase_seconds": 180, "supervisor_deadline_seconds": 230, "tree_seconds": 240,
    "driver_seconds": 285, "provider_seconds": 300,
}
PYTHON = {"path": "/usr/bin/python3.12", "bytes": 8020928,
          "sha256": "e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"}
SUPERVISOR = {"bytes": 10622,
              "sha256": "acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048"}
ACTIVE = {"RUN_TASK.py", "transport_driver.py", "transport_binding.py", "transport_limits.py",
          "science_child.py", "result_checks.py", "case_checks.py", "evidence_view.py",
          "archive_io.py", "actions_io.py", "completion_supervisor.py"}
ARCHIVE_NAMES = tuple("F64_RESIDUAL32_EVIDENCE_%02d.zip" % i for i in range(4))
DELIVERY_NAME = "F64_RESIDUAL32_DELIVERY.json"
CASE_IDS = tuple("P%02d" % i for i in range(1, 11)) + tuple("R%02d" % i for i in range(1, 23))
GLOBAL_NAMES = ("RESOURCE_BEFORE.json", "SOURCE_BEFORE.json", "INPUT_SEAL.json",
    "MODULES_BEFORE.json", "CANDIDATE_SOURCE_AFTER.json", "MODULES_AFTER_CANDIDATES.json",
    "CANDIDATE_SEAL.json", "READER_REPORT.json", "MODULES_AFTER_READER.json",
    "QUALIFICATION.json", "SOURCE_AFTER.json", "RESOURCE_AFTER.json", "TERMINAL_GATE.json",
    "ENTRY_RECEIPT.json", "SCIENCE_MANIFEST.json")
FAILURE_NAMES = ("FAILURE.json", "PARTIAL.json", "FAILURE_MANIFEST.json")


def declared_science():
    caps = {name: 262144 for name in GLOBAL_NAMES + FAILURE_NAMES}
    normal = list(GLOBAL_NAMES)
    for cid in CASE_IDS:
        base = "cases/" + cid + "/"
        for name, limit in (("INPUT.json", 16384), ("ENTER.json", 16384), ("CASE.json", 16384),
                            ("ERROR.json", 16384), ("SOURCE.mni", 128),
                            ("RESULT.mne", 3145728), ("OBJECT_FIELDS.mne", 3145728),
                            ("RETENTION_FAILURE.json", 262144)):
            caps[base + name] = limit
        selected = ("INPUT.json", "ENTER.json", "CASE.json", "SOURCE.mni", "RESULT.mne") \
            if cid.startswith("P") else ("INPUT.json", "ENTER.json", "CASE.json", "ERROR.json")
        normal.extend(base + name for name in selected)
    return dict(sorted(caps.items())), sorted(normal)
