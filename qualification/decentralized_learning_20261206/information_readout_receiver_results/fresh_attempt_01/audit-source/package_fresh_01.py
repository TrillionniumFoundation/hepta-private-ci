"""Read-only publication packaging for the uniquely completed receiver fresh.
No simulator, NumPy, fitting, candidate selection, or thresholds are executed here.
"""
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import tarfile
import time
import traceback

ROOT = Path(__file__).resolve().parent
FRESH = ROOT / "fresh-attempt-01"
AUDIT = ROOT / "fresh-audit-01"
OUT = ROOT / "fresh-publication-01"
SEAL = "0a80a7b9e96b66510bebb3f1e255c58a749a13ef522ea3fe02d35bafe3c3d9ba"
FIT = "b977d75a3483ea57641b266db36f11fc7eb02b5c"
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
LAWS = ("wide", "late")
SOURCES = {
    "audit_fresh_01.py": "12ba16f0b8ac5ad48cb9247bfb9c889c76617d747d59b670eb5189c24601ff42",
    "audit_fit_01.py": "8c9feead28d61836c39fc5fcbba56fa7d8f3ba700630d8900e443ea62ba9f498",
    "run_stored_fresh_audit_01.py": "84916e5c4d694a13cd6579972d5e78fd05982d47f37d7c318b1f2a87bdaa1aab",
}
KEYS = ("seed", "family", "law", "policy", "view", "basis")


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": sha_bytes(data),
            "git_blob_sha": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def json_read(path):
    return json.loads(path.read_text())


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def verify_fresh():
    if sha_bytes((FRESH / "CANDIDATES.json").read_bytes()) != SEAL:
        raise ValueError("fresh seal differs")
    closure = json_read(FRESH / "CANDIDATES.json")
    actual = {p.name for p in FRESH.iterdir() if p.is_file() and p.name != "CANDIDATES.json"}
    if actual != set(closure) or len(closure) != 808:
        raise ValueError("fresh closure differs")
    for name, expected in closure.items():
        path = FRESH / name
        if Path(name).name != name or path.is_symlink() or identity(path)["sha256"] != expected:
            raise ValueError("fresh member differs: " + name)
    return closure


def summary(report, evaluation, execution, outer, audit_outer):
    if (report["status"] != "complete" or evaluation["complete"] is not True
            or execution["status"] != "complete" or outer["exit_code"] != 0
            or audit_outer["child_exit_code"] != 0 or audit_outer["source_postcheck_error"] is not None
            or report["fresh_seal"] != SEAL or report["fit_commit"] != FIT
            or len(report["checks"]) != 576 or len(report["groups"]) != 96
            or len(report["descriptive_pairs"]) != 504):
        raise ValueError("incomplete or differently bound audit")
    checks = report["checks"]
    for row in checks:
        if not all(row[name] for name in ("bitwise_prediction", "frozen_selection_equal",
                                          "metrics_equal", "zero_reference_equal")):
            raise ValueError("stored audit check failed")
    for name in ("new_fits", "new_svds", "network_forwards"):
        if report[name] != 0:
            raise ValueError("audit crossed fixed read-only boundary")
    rows = evaluation["rows"]
    keyset = {tuple(row[k] for k in KEYS) for row in rows}
    if len(rows) != 576 or len(keyset) != 576:
        raise ValueError("fresh row set differs")
    cases = {}
    unique_zero = {}
    for row in rows:
        key = tuple(row[k] for k in KEYS[:4])
        current = {k: row[k] for k in ("packets_mean", "packets_max")}
        if key in cases and cases[key] != current:
            raise ValueError("shared packet accounting differs")
        cases[key] = current
        task_key = (row["seed"], row["law"])
        if task_key in unique_zero and unique_zero[task_key] != row["zero_reference"]:
            raise ValueError("shared zero target reference differs")
        unique_zero[task_key] = row["zero_reference"]
    if len(cases) != 72 or len(unique_zero) != 12:
        raise ValueError("shared episode accounting differs")
    packet_groups = []
    for family in ("frozen", "program16_11"):
        for law in LAWS:
            for policy in ("dense", "periodic8", "rise1"):
                values = [cases[s, family, law, policy] for s in SEEDS]
                packet_groups.append({"family": family, "law": law, "policy": policy,
                    "mean_packet_count": sum(v["packets_mean"] for v in values) / 6,
                    "max_packet_count": max(v["packets_max"] for v in values),
                    "payload_bytes_per_packet": 12,
                    "mean_payload_bytes": 12 * sum(v["packets_mean"] for v in values) / 6,
                    "excludes_headers_timestamps_transport_overhead": True})
    return {
        "schema": "hepta.receiver-fresh-publication-summary.v1",
        "descriptive_only_no_new_selection": True,
        "source_commit": "35d9496f8ac5bf6a92db458d7eed7f0263a19159",
        "fit_commit": FIT, "fresh_seal": SEAL,
        "fresh_job_id": "1a24c614424-e37d-147f0",
        "audit_job_id": "1a24c684d21-e37d-1483f",
        "fresh_execution": execution, "fresh_outer": outer, "audit_outer": audit_outer,
        "audit_summary": {k: v for k, v in report.items()
                          if k not in ("checks", "groups", "descriptive_pairs")},
        "all_96_predeclared_groups": report["groups"],
        "quality_groups_passed": sum(g["absolute_quality_all_six"] for g in report["groups"]),
        "quality_groups_total": 96,
        "packet_groups": packet_groups,
        "all_12_unique_task_zero_references": [
            {"seed": s, "law": law, "metrics": unique_zero[s, law]} for s in SEEDS for law in LAWS],
        "zero_reference_by_law": {
            law: {k: sum(unique_zero[s, law][k] for s in SEEDS) / 6
                  for k in ("mse", "a_mse", "b_mse")} for law in LAWS},
        "scope": [
            "Fresh samples never used to fit, normalize, select lambda, alter parents, or revise gates.",
            "All 96 group gates and all 504 fixed paired contrasts remain in the full audit.",
            "Shared unique task episodes are 12,288; actual instrumented episodes are 73,728.",
            "A failed fitted decoder does not prove an information-theoretic lower bound.",
            "A successful selected decoder establishes only this finite, fixed synthetic task and sample evidence.",
            "Replay exactness is pinned-runtime evidence, not cross-platform FP32 or general-model proof.",
            "Payload accounting excludes receipt/timing/port/headers and transport overhead.",
            "Host wall time may include overlap with independent jobs; it is not an equal-compute benchmark.",
        ],
    }


def make_archive(path, members):
    expected = {}
    with path.open("xb") as raw:
        with tarfile.open(fileobj=raw, mode="w:xz", preset=6, format=tarfile.PAX_FORMAT) as archive:
            for relative, source in sorted(members.items()):
                data = source.read_bytes()
                info = tarfile.TarInfo(relative)
                info.size, info.mode, info.mtime = len(data), 0o644, 0
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                archive.addfile(info, io.BytesIO(data))
                expected[relative] = {"bytes": len(data), "sha256": sha_bytes(data)}
        raw.flush()
        os.fsync(raw.fileno())
    actual = {}
    with tarfile.open(path, mode="r:xz") as archive:
        for item in archive:
            if not item.isfile() or item.name in actual or item.name not in expected:
                raise ValueError("archive member type/set differs")
            stream = archive.extractfile(item)
            data = stream.read()
            actual[item.name] = {"bytes": len(data), "sha256": sha_bytes(data)}
    if actual != expected:
        raise ValueError("archive roundtrip differs")
    return {"name": path.name, **identity(path), "member_count": len(expected),
            "uncompressed_member_bytes": sum(v["bytes"] for v in expected.values()),
            "members": expected}


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    OUT.mkdir(exist_ok=False)
    sync_directory(ROOT)
    status, error = "failed", None
    try:
        original_closure = verify_fresh()
        for name, digest in SOURCES.items():
            if identity(ROOT / name)["sha256"] != digest:
                raise ValueError("audit source differs: " + name)
        report = json_read(AUDIT / "AUDIT.json")
        evaluation = json_read(FRESH / "EVALUATION.json")
        execution = json_read(FRESH / "EXECUTION.json")
        outer = json_read(ROOT / "fresh-attempt-01-outer/OUTER_EXECUTION.json")
        audit_outer = json_read(ROOT / "fresh-audit-01-outer/OUTER_EXECUTION.json")
        result = summary(report, evaluation, execution, outer, audit_outer)
        write_json(OUT / "SUMMARY.json", result)
        groups = {f"{s}-{law}": {} for s in SEEDS for law in LAWS}
        groups["shared"] = {}
        all_fresh = {}
        for path in sorted(FRESH.iterdir()):
            if not path.is_file() or path.is_symlink():
                raise ValueError("unexpected fresh directory entry")
            relative = "fresh-attempt-01/" + path.name
            matches = [f"{s}-{law}" for s in SEEDS for law in LAWS
                       if path.name == f"{s}_{law}_fresh_task.npz"
                       or path.name.startswith(f"{s}_frozen_{law}_")
                       or path.name.startswith(f"{s}_program16_11_{law}_")]
            if len(matches) > 1:
                raise ValueError("ambiguous archive partition")
            group = matches[0] if matches else "shared"
            groups[group][relative] = path
            all_fresh[relative] = identity(path)
        if len(all_fresh) != 809 or len(groups["shared"]) != 5:
            raise ValueError("fresh member count differs")
        if any(len(groups[f"{s}-{law}"]) != 67 for s in SEEDS for law in LAWS):
            raise ValueError("seed/law group count differs")
        extra_roots = ("fresh-audit-01", "fresh-attempt-01-outer", "fresh-audit-01-outer")
        for directory in extra_roots:
            for path in sorted((ROOT / directory).iterdir()):
                if not path.is_file() or path.is_symlink():
                    raise ValueError("unexpected audit/outer directory entry")
                groups["shared"][directory + "/" + path.name] = path
        for name in (*SOURCES, Path(__file__).name):
            groups["shared"]["audit-source/" + name] = ROOT / name
        groups["shared"]["fresh-publication-01/SUMMARY.json"] = OUT / "SUMMARY.json"
        write_json(OUT / "RAW_MEMBERS.json", all_fresh)
        groups["shared"]["fresh-publication-01/RAW_MEMBERS.json"] = OUT / "RAW_MEMBERS.json"
        all_names = [name for group in groups.values() for name in group]
        if len(all_names) != len(set(all_names)):
            raise ValueError("duplicate archive input")
        archives = []
        for key, members in groups.items():
            item = make_archive(OUT / f"receiver-fresh-{key}.tar.xz", members)
            archives.append(item)
            print(json.dumps({k: v for k, v in item.items() if k != "members"}), flush=True)
        if verify_fresh() != original_closure:
            raise ValueError("fresh closure changed during packaging")
        for item in archives:
            for name, expected in item["members"].items():
                group = next(g for g in groups.values() if name in g)
                actual = identity(group[name])
                if {k: actual[k] for k in ("bytes", "sha256")} != expected:
                    raise ValueError("input changed during packaging: " + name)
        index = {"schema": "hepta.receiver-fresh-archive-index.v1", "fit_commit": FIT,
                 "fresh_seal": SEAL, "raw_fresh_files": 809, "raw_fresh_bytes": sum(v["bytes"] for v in all_fresh.values()),
                 "archive_count": 13, "archive_bytes": sum(v["bytes"] for v in archives),
                 "complete_partition_roundtrip_verified": True, "published": False,
                 "archives": archives}
        write_json(OUT / "ARCHIVES.json", index)
        status = "complete"
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        cost = {"status": status, "error": error, "ended_utc": datetime.now(timezone.utc).isoformat(),
                "wall_seconds_after_imports": time.perf_counter() - wall,
                "cpu_seconds_after_imports": time.process_time() - cpu,
                "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "new_fits": 0, "new_network_forwards": 0, "new_predictions": 0,
                "scope": "read-only existing-byte summary, lossless compression, hash and decompression verification"}
        write_json(OUT / "PACKAGING_EXECUTION.json", cost)
        sync_directory(OUT)
        print(json.dumps(cost), flush=True)


if __name__ == "__main__":
    main()
