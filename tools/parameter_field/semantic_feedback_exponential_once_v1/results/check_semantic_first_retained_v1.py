"""Check retained first-run identities and metadata only; never rerun science."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import traceback
import types
import zipfile

CHECKER_SHA = "4f854fa48b7b64323b522dd28a7a882b6bf87dbf9794495926551b4656ad4dcc"
EXECUTION_FREEZE = "2ec311cf21616eb3929e33a3858b340bafa46c8a4f9c7f264aa9f20a21a91a64"
SCIENCE_FREEZE = "564b9e5f4dc1c709b9b062225e8833db0d2b02cdc083170e4b9cdd09ed872740"
MAX_TOTAL = 128*1024**2


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_read(path, limit):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit+1)
    if len(raw) > limit:
        raise ValueError("retained file exceeds declared budget")
    return raw


def need(value, message):
    if not value:
        raise ValueError(message)


def run(root):
    started, cpu = time.perf_counter(), time.process_time()
    out = {"schema": "pft.semantic-first.retained-metadata.v1",
           "metadata_valid": False, "scientific_module_imports": 0,
           "scientific_reexecution": False, "test_reruns": 0,
           "metadata_helper_invocations": 0, "independent_scientific_verifier": False,
           "native_adoption": False, "additional_consensus_credit": 0,
           "checks": []}
    try:
        result_path = root/"PFT_SEMANTIC_EXPONENTIAL_FIRST_TASK_RESULT_V1.json"
        receipt_raw = checked_read(result_path, 2*1024**2)
        result = json.loads(receipt_raw)
        archive_path = root/"PFT_SEMANTIC_EXPONENTIAL_FIRST_EVIDENCE_V1.zip"
        raw = checked_read(archive_path, 4*1024**2)
        need(len(raw) == result["archive"]["bytes"] and sha(raw) == result["archive"]["sha256"],
             "outer original archive differs")
        entries = {r["path"]: r for r in result["archive"]["files"]}
        need(len(entries) == len(result["archive"]["files"]) <= 512, "outer source roster")
        extracted = root/"retained"
        extracted.mkdir(exist_ok=False)
        total = 0
        with zipfile.ZipFile(archive_path) as archive:
            need(sorted(archive.namelist()) == sorted(entries), "outer complete member roster")
            for name, record in entries.items():
                path = Path(name)
                need(not path.is_absolute() and ".." not in path.parts, "archive relative path")
                info = archive.getinfo(name)
                need(info.file_size == record["bytes"] and info.file_size <= MAX_TOTAL,
                     "member byte bounds")
                total += info.file_size
                need(total <= MAX_TOTAL, "outer total byte bounds")
                data = archive.read(name)
                need(sha(data) == record["sha256"], "outer member identity: "+name)
                target = extracted/path
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    need(stream.write(data) == len(data), "short retained write")
        out["checks"].append("all 54 outer archive members and original byte identities")
        for name, embedded in (("RUN_RESULT.json", "controller"), ("WORKER_RESULT.json", "worker"),
                               ("METADATA_CHECK.json", "metadata_check"),
                               ("DELIVERY_RECEIPT.json", "delivery")):
            data = checked_read(extracted/"output"/name, 2*1024**2)
            need(sha(data) == result[embedded+"_file_sha256"]
                 and json.loads(data) == result[embedded], "embedded receipt differs")
        delivery = result["delivery"]
        inner_raw = checked_read(extracted/"output/EVIDENCE.zip", 4*1024**2)
        need(len(inner_raw) == delivery["evidence_zip"]["bytes"]
             and sha(inner_raw) == delivery["evidence_zip"]["sha256"], "inner original archive differs")
        inner_rows = {r["path"]: r for r in delivery["archive_members"]}
        need(len(inner_rows) == len(delivery["archive_members"]), "inner duplicate member")
        with zipfile.ZipFile(extracted/"output/EVIDENCE.zip") as archive:
            need(sorted(archive.namelist()) == sorted(inner_rows), "inner complete member roster")
            for name, record in inner_rows.items():
                data = archive.read(name)
                need(len(data) == record["bytes"] and sha(data) == record["sha256"],
                     "inner original member differs")
                need(data == checked_read(extracted/"output"/name, MAX_TOTAL),
                     "outer/inner original bytes differ")
        out["checks"].append("both original archive layers and all embedded receipts")
        original_output = extracted/"output"
        checker_path = original_output/"source/once/check_semantic_once_metadata.py"
        code = checked_read(checker_path, 65536)
        need(sha(code) == CHECKER_SHA, "metadata helper source differs")
        module = types.ModuleType("_pft_semantic_retained_metadata")
        module.__file__ = str(checker_path)
        exec(compile(code, str(checker_path), "exec"), module.__dict__)
        out["metadata_helper_invocations"] = 1
        checked = module.check_metadata(original_output, EXECUTION_FREEZE, SCIENCE_FREEZE)
        out["frozen_metadata_result"] = checked
        need(checked["metadata_valid"], "original metadata graph did not validate")
        need(result["qualified"] is True and result["scientific_launches"] == 1
             and result["automatic_retry"] is False, "first-run envelope differs")
        out.update(metadata_valid=True, original_result_sha256=sha(receipt_raw),
                   original_archive_sha256=sha(raw), original_archive_bytes=len(raw),
                   original_archive_members=len(entries), inner_archive_members=len(inner_rows),
                   original_api_calls=checked["total_original_invocations"])
        out["checks"].append("frozen metadata helper, without field/gradient/exponential/test calls")
    except BaseException as error:
        out["failure"] = {"type": type(error).__name__, "message": str(error),
                          "traceback": traceback.format_exc()}
    out["metadata_wall_seconds"] = time.perf_counter()-started
    out["metadata_cpu_seconds"] = time.process_time()-cpu
    destination = root/"SEMANTIC_EXPONENTIAL_FIRST_RETAINED_METADATA_CHECK.json"
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(out, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(out, sort_keys=True))
    return 0 if out["metadata_valid"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    raise SystemExit(run(Path(parser.parse_args().root).resolve()))
