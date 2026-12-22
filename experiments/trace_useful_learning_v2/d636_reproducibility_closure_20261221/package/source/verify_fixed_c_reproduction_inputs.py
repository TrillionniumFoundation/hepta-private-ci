"""Verify saved Fixed-C reproduction input/output closure, without scientific imports."""
from collections import Counter
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import zipfile
import zlib

MANIFEST_SHA = "19ab9364d21f23f05646c310ece8e290ef4e446087fd195903e9d2d4b16b6522"
ENTRY_SHA = "ba16e0312973729b9922a543e7c0d06a62a296dd08004181c721398a52b09714"
CODE_SHA = "730c288b5d987aedac336ad52348e78652f134c9ddc3816cd68ba6153c2288cd"
MASTER_SHA = "5a776c0c1b7f0d168ac1d18f8bc87c324ba07eab2c2cabfca25f8d9be139550c"
SEAL_SHA = "86940341af9542823878b35fbce80941e3dbd4ad83f6e67ea8de79c7ebe969a7"
CANDIDATE_ROLES = {"world", "own_graph", "joint_C_actions", "e6_actions", "r3_actions",
                   "C_own_pmf", "e6_own_pmf", "r3_own_pmf"}
EVALUATION_ROLES = {"world_with_evaluation_laws", "prior_C_graph_identity", "prior_C_maximum_witness",
                   "e6_learned_pmf", "e6_independent_pmf", "r3_learned_pmf", "r3_independent_pmf",
                   "joint_C_learned_pmf", "joint_C_independent_pmf"}


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(body):
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def loads(body):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "duplicate metadata key")
            out[key] = value
        return out
    return json.loads(body, object_pairs_hook=pairs,
        parse_constant=lambda _: need(False, "nonfinite metadata constant"))


def archive(body, cap):
    need(len(body) <= cap, "archive byte cap")
    z = zipfile.ZipFile(io.BytesIO(body))
    infos = z.infolist()
    need(0 < len(infos) <= 512 and len(infos) == len(set(z.namelist())) and not z.comment,
         "unique bounded archive namespace")
    need(all(i.compress_type == zipfile.ZIP_STORED and not i.flag_bits & 1 and not i.is_dir()
             and stat.S_ISREG(i.external_attr >> 16) and i.file_size == i.compress_size <= cap
             for i in infos), "stored regular bounded archive members")
    return z


def inflate(body, maximum):
    dec = zlib.decompressobj(31)
    expanded = dec.decompress(body, maximum + 1)
    need(len(expanded) <= maximum and dec.eof and not dec.unconsumed_tail and not dec.unused_data,
         "single complete bounded case gzip")
    return expanded


def write(path, value):
    body = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with Path(path).open("xb") as f:
        f.write(body); f.flush(); os.fsync(f.fileno())
    return pin(body)


def verify(args):
    root = Path(args.logical_root)
    manifest_raw = Path(args.manifest).read_bytes()
    need(pin(manifest_raw) == {"bytes": 302254, "sha256": MANIFEST_SHA}, "fixed outer manifest")
    outer = loads(manifest_raw)
    by_path = {x["logical_path"]: x for x in outer["files"]}
    need(len(by_path) == 861, "outer logical namespace")
    consumed = {}
    def read(relative):
        need(relative in by_path, "file in original logical manifest")
        path = root / relative
        need(not path.is_symlink(), "no input symlink")
        with path.open("rb") as f:
            a = os.fstat(f.fileno())
            expected = by_path[relative]
            need(stat.S_ISREG(a.st_mode) and a.st_size == expected["bytes"] <= 16 << 20, "bounded logical input")
            body = f.read(expected["bytes"] + 1)
            b = os.fstat(f.fileno())
        fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(fields(a) == fields(b), "logical input unchanged")
        need(pin(body) == {k: expected[k] for k in ("bytes", "sha256")}, "original logical file hash")
        consumed[relative] = {k: expected[k] for k in ("bytes", "sha256", "object")}
        return body
    science = loads(read("v6/original_source/SOURCE_MANIFEST_FROZEN.json"))
    entry = read("v6/original_source/stage_entry.py")
    need(pin(entry)["sha256"] == ENTRY_SHA, "fixed scientific entry")
    modules = science["modules"]
    groups = Counter()
    all_cases = {}
    batch_records = []
    case_records = []
    object_refs = 0
    payload_objects_checked = 0
    for phase in ("construct", "audit"):
        for batch_index in range(20):
            expected_axis = list(range(batch_index * 16, min(305, (batch_index + 1) * 16)))
            if phase == "construct":
                base = "construct/%02d/inputs/" % batch_index
                result_path = "formal_receipts/construct/%02d/result" % batch_index
            elif batch_index == 0:
                base = "audit_a00/00/inputs/"
                result_path = "formal_receipts/audit/00/result"
            else:
                base = "v6/jobs/audit_%02d/inputs/" % batch_index
                result_path = "v6/jobs/audit_%02d/work/FIXED_C_RESULT.zip" % batch_index
            names = {"BATCH.json", "CODE.zip", "PAYLOAD.zip"}
            if phase == "audit":
                names |= {"GLOBAL_SEAL.json", "CANDIDATES.zip"}
            need({p.name for p in (root / base).iterdir()} == names, "exact batch file namespace")
            raws = {name: read(base + name) for name in sorted(names)}
            batch = loads(raws["BATCH.json"])
            need(batch["schema"] == "fixed-c-batch-v2" and batch["event"] == "fixed-c-terminal-305-v2"
                 and batch["phase"] == phase and batch["batch_index"] == batch_index
                 and batch["master_metadata_sha256"] == MASTER_SHA, "fixed batch scope")
            need(batch["entry_sha256"] == ENTRY_SHA and batch["code_zip_sha256"] == CODE_SHA
                 and pin(raws["CODE.zip"])["sha256"] == CODE_SHA, "entry and modules bundle binding")
            cases = batch["cases"]
            need([c["index"] for c in cases] == expected_axis, "complete batch case axis")
            for c in cases:
                need(set(c["candidate_files"]) == CANDIDATE_ROLES
                     and set(c["evaluation_files"]) == EVALUATION_ROLES, "fixed roles")
                identity = {k: c[k] for k in ("index", "case_id", "group", "split")}
                if phase == "construct":
                    need(c["index"] not in all_cases, "unique construction case")
                    all_cases[c["index"]] = identity
                    groups[c["group"]] += 1
                else:
                    need(all_cases[c["index"]] == identity, "same audit world roster")
            code = archive(raws["CODE.zip"], 1 << 20)
            need(set(code.namelist()) == {n + ".py" for n in modules}, "complete six module namespace")
            for name, expected in modules.items():
                need(pin(code.read(name + ".py")) == expected, "module source full bytes")
            code.close()
            payload = archive(raws["PAYLOAD.zip"], 4 << 20)
            refs = [ref for c in cases for ref in c["candidate_files" if phase == "construct" else "evaluation_files"].values()]
            need(set(payload.namelist()) == {r["object"] for r in refs}, "exact payload namespace")
            unique = {}
            for ref in refs:
                need(ref["object"] == "objects/" + ref["sha256"] and 0 < ref["bytes"] <= 4 << 20, "payload CAS ref")
                expected = {k: ref[k] for k in ("bytes", "sha256")}
                need(ref["object"] not in unique or unique[ref["object"]] == expected, "duplicate CAS consistent")
                unique[ref["object"]] = expected
            for name, expected in unique.items():
                need(payload.getinfo(name).file_size == expected["bytes"]
                     and pin(payload.read(name)) == expected, "complete referenced payload bytes")
            object_refs += len(refs)
            payload_objects_checked += len(unique)
            payload.close()
            if phase == "audit":
                need(pin(raws["GLOBAL_SEAL.json"])["sha256"] == SEAL_SHA
                     and batch["global_seal"] == pin(raws["GLOBAL_SEAL.json"]), "fixed prereleased global seal")
                seal = loads(raws["GLOBAL_SEAL.json"])
                need(seal["all_305_cases_sealed"] is True and seal["unknown_jobs"] == []
                     and [x["index"] for x in seal["cases"]] == list(range(305)), "complete seal roster")
                original_candidate = read("formal_receipts/construct/%02d/result" % batch_index)
                need(raws["CANDIDATES.zip"] == original_candidate
                     and pin(original_candidate) == seal["batches"][batch_index]["artifact"], "actual sealed candidate original")
            result_raw = read(result_path)
            result_zip = archive(result_raw, 7 << 19)
            report_raw = result_zip.read("BATCH_RESULT.json")
            need(len(report_raw) <= 5 << 18, "bounded result report")
            report = loads(report_raw)
            need(report["schema"] == "fixed-c-batch-result-v2" and report["phase"] == phase
                 and report["batch_index"] == batch_index and report["all_declared_cases_recorded"] is True
                 and report["event"] == "fixed-c-terminal-305-v2"
                 and report["master_metadata_sha256"] == MASTER_SHA
                 and report["batch_input"] == pin(raws["BATCH.json"])
                 and report["payload_input"] == pin(raws["PAYLOAD.zip"])
                 and report["entry_sha256"] == ENTRY_SHA and report["modules"] == modules, "saved output input/source binding")
            rows = report["cases"]
            need([r["index"] for r in rows] == expected_axis
                 and set(result_zip.namelist()) == {"BATCH_RESULT.json", *(r["member"] for r in rows)},
                 "complete result case namespace")
            for row, c in zip(rows, cases):
                need(row["case_id"] == c["case_id"] and row["member"] == "cases/%03d.json.gz" % c["index"],
                     "saved case member identity")
                compressed = result_zip.read(row["member"])
                need(pin(compressed) == row["compressed"], "case compressed bytes")
                expanded = inflate(compressed, 8 << 20)
                need(len(expanded) == row["raw_json_bytes"], "case expanded size")
                case_records.append({"phase": phase, "batch_index": batch_index, "index": c["index"],
                    "case_id": c["case_id"], "archive_logical_path": result_path,
                    "member": row["member"], "compressed": pin(compressed), "expanded": pin(expanded),
                    "saved_outcome": row["outcome"], "scientific_result_json_decoded": False})
            result_zip.close()
            batch_records.append({"phase": phase, "batch_index": batch_index,
                "case_indices": expected_axis, "input_directory": base,
                "input_files": {name: {"logical_path": base + name, **pin(body)} for name, body in raws.items()},
                "result_logical_path": result_path, "result": pin(result_raw),
                "payload_reference_count": len(refs), "payload_unique_objects": len(unique),
                "scientific_entry_logical_path": "v6/original_source/stage_entry.py", "entry_sha256": ENTRY_SHA})
    need(list(sorted(all_cases)) == list(range(305)) and len(batch_records) == 40 and len(case_records) == 610,
         "complete construction and audit namespace")
    need(groups == {"development177": 177, "previous_validation64": 64, "new_confirmation64": 64}, "original fixed groups")
    return {"completed": True, "status": "PASS", "scope": "saved input/output byte closure and entry mapping",
        "batches": batch_records, "case_outputs": case_records,
        "source_files_read": consumed, "case_count_per_phase": 305, "groups": dict(groups),
        "batch_count": 40, "input_file_roles": 160, "payload_references_verified": object_refs,
        "payload_objects_verified_per_batch_sum": payload_objects_checked,
        "case_gzip_members_verified": 610, "scientific_entry_sha256": ENTRY_SHA,
        "module_bundle_sha256": CODE_SHA, "global_seal_sha256": SEAL_SHA,
        "scientific_imports": 0, "graph_decodes": 0, "scientific_result_json_decodes": 0,
        "optimizer_calls": 0, "model_calls": 0, "original_scientific_events_repeated": 0,
        "limits": "Presence and identity checks; original numerical conclusions are not independently recomputed.",
        "scientific_replay_contract": "Use a new execution identity, owned input/work layout and actual resource receipt. Historical once-only launchers and receipts are not a new execution authority."}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--logical-root", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    os.nice(15)
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    out = Path(args.output)
    out.mkdir(mode=0o700)
    start, cpu = time.monotonic(), time.process_time()
    write(out / "START.json", {"source": pin(Path(__file__).read_bytes()), "args": vars(args),
          "python": sys.version, "scientific_events": 0, "CPU_soft_hard": [45, 50],
          "address_space_limit": "not set on macOS; all input sizes are fixed by original manifest"})
    try:
        result = verify(args)
    except BaseException as error:
        result = {"completed": False, "status": "FAILED", "error_type": type(error).__name__, "error": str(error)}
    result["cpu_seconds_before_result"] = time.process_time() - cpu
    result["wall_seconds_before_result"] = time.monotonic() - start
    pp = write(out / "RESULT.json", result)
    print(json.dumps({"completed": result["completed"], "result": pp,
        "cpu_seconds_post_fsync": time.process_time() - cpu,
        "wall_seconds_post_fsync": time.monotonic() - start}, sort_keys=True), flush=True)
    raise SystemExit(0 if result["completed"] else 1)


if __name__ == "__main__":
    main()
