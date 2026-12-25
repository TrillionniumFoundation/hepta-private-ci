"""Controller byte/receipt helpers; no scientific solver or forward imports."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import zipfile
import zlib

EVENT = "fixed-c-terminal-305-v2"
MASTER_SHA = "5a776c0c1b7f0d168ac1d18f8bc87c324ba07eab2c2cabfca25f8d9be139550c"
OLD_TASK = "wsp0b80-risk-support-preflight-305-tomas-v1"
OLD_JOB = "952a45d1-418c-466a-a8ae-fbf79072039e"
CANDIDATE_ROLES = {"world", "own_graph", "joint_C_actions", "e6_actions", "r3_actions",
                   "C_own_pmf", "e6_own_pmf", "r3_own_pmf"}
EVALUATION_ROLES = {
    "world_with_evaluation_laws", "prior_C_graph_identity", "prior_C_maximum_witness",
    "e6_learned_pmf", "e6_independent_pmf", "r3_learned_pmf", "r3_independent_pmf",
    "joint_C_learned_pmf", "joint_C_independent_pmf"}
CODE_NAMES = {"terminal_box.py", "fixed_path.py", "path_reference.py",
              "stage_format.py", "stage_science.py", "colab_private_protocol.py"}
OUTPUT_CAP = 7 << 19
CASE_CAP = 8 << 20
OFFICIAL_SHA = "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae"
ARCHIVES = {
    "fixed241": {"bytes": 60317117, "sha256":
        "6187668bfe2542863ececf386aaa4d7326e8300d863e0a71af0cabb593335466"},
    "confirmation64": {"bytes": 21623124, "sha256":
        "360598408e5a1cdff01e97eb2cb732018da15f0035178656a32ed8c1a3a77382"}}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def unique(raw):
    def pairs(rows):
        out = {}
        for k, v in rows:
            need(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: need(False, "nonfinite JSON"))


def read(path, cap, expected=None):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "absolute declared source")
    for part in (path, *path.parents):
        need(not part.is_symlink(), "no symlink source")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap,
             "bounded regular source")
        raw = f.read(cap + 1)
        b = os.fstat(f.fileno())
    c = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
    need(len(raw) == a.st_size and all(getattr(a, k) == getattr(b, k) == getattr(c, k)
                                     for k in fields), "stable complete read")
    if expected:
        need(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "source pin")
    return raw


def create(path, raw):
    path = Path(path)
    need(path.is_absolute() and path.parent.stat().st_uid == os.geteuid() and
         not path.parent.stat().st_mode & 0o077, "owned private output parent")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(raw)


def inflate(raw, cap):
    d = zlib.decompressobj(31)
    body = d.decompress(raw, cap + 1)
    need(len(body) <= cap and not d.unconsumed_tail, "inner gzip expansion cap")
    body += d.flush(cap + 1 - len(body))
    need(len(body) <= cap and d.eof and not d.unused_data, "single complete gzip member")
    return body


def open_zip(raw, cap, names=None):
    need(len(raw) <= cap, "stored zip cap")
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(0 < len(infos) <= 512 and len(infos) == len(set(z.namelist())) and not z.comment,
         "unique stored member axis")
    if names is not None:
        need(set(z.namelist()) == set(names), "exact stored archive namespace")
    need(all(i.compress_type == zipfile.ZIP_STORED and not i.flag_bits & 1 and
             not i.is_dir() and stat.S_ISREG(i.external_attr >> 16) and
             i.file_size == i.compress_size <= cap for i in infos), "stored regular members")
    return z


def archive_bytes(rows, maximum):
    need(len(rows) == len({name for name, _ in rows}), "unique output members")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for name, body in sorted(rows):
            need(name.isascii() and ".." not in name.split("/"), "safe member name")
            i = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            i.create_system = 3
            i.external_attr = (stat.S_IFREG | 0o600) << 16
            z.writestr(i, body)
    body = out.getvalue()
    need(len(body) <= maximum, "complete archive output cap")
    return body


def load_master(path):
    raw = read(path, 4 << 20)
    need(pin(raw)["sha256"] == MASTER_SHA, "frozen metadata identity")
    metadata = unique(raw)
    cases = metadata["cases"]
    need(len(cases) == 305 and [c["index"] for c in cases] == list(range(305)),
         "original complete 305 metadata axis")
    for case in cases:
        need(set(case["candidate_files"]) == CANDIDATE_ROLES and
             set(case["evaluation_files"]) == EVALUATION_ROLES, "original role partition")
        for ref in (*case["candidate_files"].values(), *case["evaluation_files"].values()):
            need(ref["object"] == "objects/" + ref["sha256"] and
                 re.fullmatch("[a-f0-9]{64}", ref["sha256"]) and
                 type(ref["bytes"]) is int and 0 < ref["bytes"] <= 4 << 20,
                 "original content-addressed member identity")
    return metadata, cases


def task_id(phase, index):
    need(phase in ("construct", "audit") and type(index) is int and 0 <= index < 20,
         "fixed phase/batch request axis")
    return "wsp0b80-fixedc-305-v2-" + ("c" if phase == "construct" else "a") + f"{index:02d}"


def read_case_archive(raw, batch_index, cases):
    z = open_zip(raw, OUTPUT_CAP)
    report_raw = z.read("BATCH_RESULT.json")
    need(len(report_raw) <= 5 << 18, "batch report reserve")
    report = unique(report_raw)
    rows = report["cases"]
    need(report["schema"] == "fixed-c-batch-result-v2" and report["event"] == EVENT and
         report["master_metadata_sha256"] == MASTER_SHA and
         report["batch_index"] == batch_index and report["all_declared_cases_recorded"] is True,
         "exact child batch report")
    need([r["index"] for r in rows] == [c["index"] for c in cases] and
         set(z.namelist()) == {"BATCH_RESULT.json", *(r["member"] for r in rows)},
         "complete reported case axis")
    decoded = []
    for record, case in zip(rows, cases):
        need(record["case_id"] == case["case_id"] and
             record["member"] == f"cases/{case['index']:03d}.json.gz",
             "case member axis")
        body = z.read(record["member"])
        need(pin(body) == record["compressed"], "complete compressed case identity")
        expanded = inflate(body, CASE_CAP)
        need(len(expanded) == record["raw_json_bytes"], "exact expanded case size")
        value = unique(expanded)
        need(value["index"] == case["index"] and value["case_id"] == case["case_id"] and
             value["outcome"] == record["outcome"], "case payload/record binding")
        decoded.append((record, value, pin(expanded)))
    return report, decoded
