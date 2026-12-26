"""Fixed PEN byte bridge. Uses the already authenticated byte_inputs / original Owner."""
import hashlib
import json
import math
import struct
from pathlib import Path
import byte_inputs as bio
from pen_pair_data import canonical_bytes, prepare_archive, ARCHIVE_SHA256, MODEL_SHA256

ARCHIVE_PIN = dict(bytes=1668118, sha256=ARCHIVE_SHA256)
ROW_CAP = 16384
ROOT = Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
DATA_ROOT, SCIENCE_ROOT = ROOT / "data_run_v1", ROOT / "science_numpy_v1"
DATA_NAMES = {"INFERENCE.json", "LABELS.json", "DATA_RECEIPT.json", "DATA_RESULT.json", "DATA_MANIFEST.json"}
SCIENCE_NAMES = {"DATA_RECEIPT.json", "critic.bin", "FIT.json", "QUALITY.json",
                 "RESULT.json", "MANIFEST.json", "FAILED.json", "FAILED_STREAM.bin"}
SCIENCE_NAMES |= {f"teacher_{i:02}.jsonl" for i in range(16)}
SCIENCE_NAMES |= {f"test_{i:02}.jsonl" for i in range(8)}

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def read(spec, deadline, cap, *, keep=True):
    bio.require(type(spec) is dict and set(spec) == {"path", "pin"}, "exact_input_spec")
    expected = spec["pin"]
    bio.require(type(expected) is dict and set(expected) == {"bytes", "sha256"} and
                type(expected["bytes"]) is int and 0 <= expected["bytes"] <= cap, "input_cap")
    actual, raw, metadata = bio.read_file(Path(spec["path"]), deadline, cap, keep=keep)
    bio.require(actual == expected, "complete_original_input_pin")
    return raw, dict(path=spec["path"], pin=actual, metadata=metadata)

def new_output_work():
    return dict(attempts=[], reserved_bytes=0, verified_bytes=0)

def save(root, name, raw, cap, deadline, work):
    bio.check_time(deadline)
    names = DATA_NAMES if root == DATA_ROOT else SCIENCE_NAMES if root == SCIENCE_ROOT else set()
    bio.require(name in names and type(raw) is bytes and len(raw) <= cap and
        root.resolve(strict=True) == root and root.is_dir(), "fixed_output_member")
    bio.require(not any(r["name"] == name for r in work["attempts"]) and
        len(work["attempts"]) < 32 and work["reserved_bytes"] + len(raw) <= 48 * 1024**2,
        "create_only_output_count_bytes")
    row = dict(name=name, pin=pin(raw), complete=False)
    work["attempts"].append(row)
    work["reserved_bytes"] += len(raw)
    bio.write_new(root / name, raw)
    actual, returned, metadata = bio.read_file(root/name, deadline, cap, keep=True)
    bio.require(actual == row["pin"] and returned == raw, "whole_output_readback")
    row.update(complete=True, metadata=metadata)
    work["verified_bytes"] += len(raw)
    return row["pin"]

def data_only(archive_spec, output_work, deadline, result):
    """Caller supplies the original source/runtime/AUTH gates and an absent new root."""
    bio.require(DATA_ROOT.resolve(strict=False) == DATA_ROOT and not DATA_ROOT.exists(),
                "create_only_data_root")
    bio.require(archive_spec["pin"] == ARCHIVE_PIN, "one_historical_archive")
    raw, before = read(archive_spec, deadline, 2*1024**2)
    result.update(schema="hepta.pen-pair.data-only-result.v1", passed=False,
        archive_before=before, archive_after=None, work={}, outputs={}, first_error=None)
    parsed = prepare_archive(raw, lambda: bio.check_time(deadline), result["work"])
    after_raw, after = read(archive_spec, deadline, 2*1024**2)
    bio.require(after_raw == raw and after == before, "archive_full_first_last_before_writes")
    result["archive_after"] = after
    DATA_ROOT.mkdir(mode=0o700)
    for name, value, cap in (("INFERENCE.json", parsed["inference"], 262144),
            ("LABELS.json", parsed["scoring"], 16384),
            ("DATA_RECEIPT.json", parsed["receipt"], 1048576)):
        result["outputs"][name] = save(DATA_ROOT,name,canonical_bytes(value),cap,deadline,output_work)
    result["passed"] = result["work"]["complete"] is True
    result["outputs"]["DATA_RESULT.json"] = save(DATA_ROOT,"DATA_RESULT.json",
        canonical_bytes(result),1048576,deadline,output_work)
    manifest = dict(schema="hepta.pen-pair.data-manifest.v1", files=dict(result["outputs"]),
                    archive=ARCHIVE_PIN, model_sha256=MODEL_SHA256)
    return save(DATA_ROOT,"DATA_MANIFEST.json",canonical_bytes(manifest),65536,deadline,output_work)

def admit_data(manifest_spec, deadline, reads):
    raw, observed = read(manifest_spec,deadline,65536)
    reads.append(observed)
    manifest = json.loads(raw)
    expected = {"INFERENCE.json", "LABELS.json", "DATA_RECEIPT.json", "DATA_RESULT.json"}
    bio.require(manifest["schema"] == "hepta.pen-pair.data-manifest.v1" and
        set(manifest["files"]) == expected and manifest["archive"] == ARCHIVE_PIN and
        manifest["model_sha256"] == MODEL_SHA256 and
        Path(manifest_spec["path"]) == DATA_ROOT/"DATA_MANIFEST.json", "accepted_fixed_data_manifest")
    values, originals = {}, {}
    for name in sorted(expected):
        original, row = read(dict(path=str(DATA_ROOT/name),pin=manifest["files"][name]),
                             deadline,1048576)
        reads.append(row); originals[name]=original; values[name]=json.loads(original)
    receipt = values["DATA_RECEIPT.json"]
    bio.require(values["DATA_RESULT.json"]["passed"] is True and
        receipt["schema"] == "hepta.pen-pair.fixed-data.v1" and
        receipt["archive_sha256"] == ARCHIVE_SHA256 and receipt["model_sha256"] == MODEL_SHA256,
        "data_stage_complete_and_same_dataset")
    for split,n in (("critic_fit",512),("baseline_calibration",128),("exposed_test",256)):
        x,y = values["INFERENCE.json"][split],values["LABELS.json"][split]
        bio.require(type(x) is list and type(y) is list and len(x)==len(y)==n,
                    "fixed_pair_counts")
        source=receipt["selections"][split]
        bio.require(pin(canonical_bytes(x))["sha256"] == source["input_sha256"] and
                    pin(canonical_bytes(y))["sha256"] == source["labels_sha256"],
                    "full_raw_input_and_true_label_join")
    return values,originals

class Shards:
    """Only the original Owner calls feed/finish/close. No process or replay API."""
    def __init__(self, phase, output_work, deadline, request_sha, on_row, *, final_deadline):
        bio.require(phase in ("teacher","test") and callable(on_row),"fixed_stream_phase")
        self.phase,self.work,self.deadline,self.callback=phase,output_work,deadline,on_row
        self.request_sha=request_sha
        self.final_deadline=final_deadline
        self.count=0; self.pending=bytearray(); self.shard=bytearray(); self.files=[]
        self.footer=None; self.footer_raw=None; self.finished=False; self.closed=False
        self.failure=None; self.raw_bytes=0; self.raw_sha=hashlib.sha256()
        self.per_shard=80 if phase=="teacher" else 128
        self.expected=1280 if phase=="teacher" else 1024
        self.limit=self.expected*ROW_CAP+ROW_CAP
    def feed(self, chunk):
        bio.check_time(self.deadline)
        bio.require(not self.closed and type(chunk) is bytes and
                    len(chunk)<=65536 and self.raw_bytes+len(chunk)<=self.limit,"bounded_owner_chunk")
        self.raw_bytes+=len(chunk); self.raw_sha.update(chunk); self.pending.extend(chunk)
        try:
            while b"\n" in self.pending:
                k=self.pending.index(10)+1
                bio.require(k<=ROW_CAP,"bounded_native_line")
                raw=bytes(self.pending[:k])
                row=json.loads(raw)
                bio.require(self.footer is None,"nothing_after_native_footer")
                if row.get("schema")=="hepta.pen-pair.native-complete.v1":
                    bio.require(self.count==self.expected and row["records"]==self.expected and
                        row["phase"]==self.phase and row["request_sha256"]==self.request_sha,
                        "complete_fixed_stream_footer")
                    self.footer,self.footer_raw=row,raw
                    del self.pending[:k]
                    continue
                bio.require(row.get("schema")=="hepta.pen-pair.native-row.v1" and
                    row["phase"]==self.phase and self.count<self.expected,"fixed_native_row")
                bio.require(row["index"]==(self.count if self.phase=="teacher" else self.count//4)
                    and (self.phase=="teacher" or row["arm"]==self.count%4),"fixed_dataset_row_order")
                # Keep raw bytes even if semantic acceptance rejects this actual row.
                self.callback(row)
                self.shard.extend(raw); del self.pending[:k]; self.count+=1
                if self.count%self.per_shard==0:
                    name=f"{self.phase}_{len(self.files):02}.jsonl"
                    p=save(SCIENCE_ROOT,name,bytes(self.shard),self.per_shard*ROW_CAP,
                           self.deadline,self.work)
                    self.files.append(dict(name=name,pin=p)); self.shard.clear()
            bio.require(len(self.pending)<ROW_CAP,"unfinished_native_line_bound")
        except BaseException as exc:
            self.failure=self.failure or dict(type=type(exc).__name__,message=str(exc))
            raise
    def finish(self):
        bio.require(self.footer is not None and not self.pending and not self.shard and
            self.count==self.expected and len(self.files)==self.expected//self.per_shard,
            "whole_native_stream_complete")
        self.finished=True
    def close(self):
        if self.closed: return
        self.closed=True
        if not self.finished and (self.shard or self.pending):
            raw=bytes(self.shard)+bytes(self.pending)
            save(SCIENCE_ROOT,"FAILED_STREAM.bin",raw,3*1024**2,self.final_deadline,self.work)
    def record(self):
        return dict(phase=self.phase,records=self.count,files=self.files,
            footer=self.footer,footer_raw_hex=None if self.footer_raw is None else self.footer_raw.hex(),
            delivered_stdout_pin=dict(bytes=self.raw_bytes,sha256=self.raw_sha.hexdigest()),
            complete=self.finished,first_error=self.failure,
            post_failure_owner_drain_may_not_be_delivered=True)
