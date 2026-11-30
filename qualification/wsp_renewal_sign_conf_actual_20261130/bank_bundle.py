"""Authenticate the complete historical Bank bundle; never recreate a cache."""
import hashlib
import io
import json
from pathlib import Path
import zipfile
import numpy as np

ARMS = {"KEEP": "original_belief", "FULL": "bank83_all_nodes"}
ALL_ARMS = ("original_belief", "bank83_all_nodes", "bank83_reversed_all_nodes",
            "bank83_one_old_occupied_node")
CAP = 32 << 20


def charge(work, key, count=1):
    work[key] = work.get(key, 0) + count


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_file(root, spec, work):
    relative = Path(spec["path"])
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("fixed relative Bank member required")
    path = Path(root) / relative
    if path.is_symlink() or not path.is_file():
        raise ValueError("original regular Bank file required")
    path.resolve().relative_to(Path(root).resolve())
    charge(work, "bank_file_reads_attempted")
    with path.open("rb") as stream:
        raw = stream.read(CAP + 1)
    charge(work, "bank_bytes_read", len(raw))
    if (len(raw) > CAP or digest(raw) != spec["sha256"]
            or ("bytes" in spec and len(raw) != spec["bytes"])):
        raise ValueError("complete historical Bank file differs")
    charge(work, "bank_files_authenticated")
    return raw


def archive(raw, expected):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = z.infolist()
        if (len(rows) != len(expected) or {r.filename for r in rows} != {x + ".npy" for x in expected}
                or any(r.file_size > CAP or r.flag_bits & 1 for r in rows)
                or sum(r.file_size for r in rows) > 2 * CAP):
            raise ValueError("complete bounded historical array membership differs")
    return np.load(io.BytesIO(raw), allow_pickle=False)


def load(root, pins, source, items, work, budget):
    """The owned caller first authenticates the original RESULT and graph inputs."""
    if (source["status"] != "BANK83_GENERATION_DIAGNOSTIC_COMPLETE"
            or source["scores_archive_sha256"] != pins["scores"]["sha256"]
            or source["actions_occupancy_sha256"] != pins["actions"]["sha256"]):
        raise ValueError("Bank source result/archive linkage differs")
    mapping = {row["world_index"]: row for row in source["source_reconstruction"]}
    wanted = {item["world_index"]: item["graph_pin"]["sha256"] for item in items}
    if (len(mapping) != len(source["source_reconstruction"]) or len(wanted) != len(items)
            or wanted != {i: row["graph_sha256"] for i, row in mapping.items()}):
        raise ValueError("complete original graph family linkage differs")
    blobs = {name: read_file(root, pins[name], work) for name in ("scores", "actions", "reports")}
    reports = json.loads(blobs["reports"])["arms"]
    if set(reports) != set(ALL_ARMS):
        raise ValueError("original four-arm report set differs")
    indexed = {}
    for name in ARMS.values():
        indexed[name] = {row["world_index"]: row for row in reports[name]}
        if len(indexed[name]) != len(reports[name]) or set(indexed[name]) != set(wanted):
            raise ValueError("original paired world reports are incomplete")
    score_names = {str(i) + "/" + a for i in wanted for a in (*ALL_ARMS, "bank")}
    action_names = {str(i) + "/" + a + "/" + k for i in wanted
                    for a in ALL_ARMS for k in ("actions", "occupancy")}
    result = {}
    with archive(blobs["scores"], score_names) as scores, archive(blobs["actions"], action_names) as actions:
        for item in items:
            budget()
            i = item["world_index"]
            pair, saved = {}, {}
            for arm, name in ARMS.items():
                row = indexed[name][i]
                value = scores[str(i) + "/" + name]
                expected = mapping[i]["scores_sha256"][name]
                if (row["graph_sha256"] != wanted[i] or row["score_sha256"] != expected
                        or digest(value.tobytes(order="C")) != expected
                        or value.dtype != np.dtype("<f8") or value.shape != (len(item["H"]), 6)):
                    raise ValueError("original report/graph/score words differ")
                pair[arm] = value
                saved[arm] = dict(report=row["report"], actions=actions[str(i) + "/" + name + "/actions"],
                                  occupancy=actions[str(i) + "/" + name + "/occupancy"])
                charge(work, "original_score_arrays_authenticated")
            result[i] = dict(scores=pair, saved=saved)
    return result
