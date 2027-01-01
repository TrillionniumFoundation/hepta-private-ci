"""Read-only opaque package identity audit; no scientific decoding or provider calls."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import time
import zipfile

ROOT = Path("/workspace/scratch/0b80cd98f64f")
PREP = ROOT / "fixed_c_305_local_opaque_preparation_v1"
FROZEN = ROOT / "fixed_c_terminal_controller_v3/review_frozen_v3"
MASTER = ROOT / "fixed_c_terminal_protocol/DATA_INTERFACE_PLAN.json"
EXPECTED = {
    "prepared": "aacf0440e6e95f2ac4d2f745961dafa286942dc3f6cbc76f2be4955eb66092a3",
    "master": "5a776c0c1b7f0d168ac1d18f8bc87c324ba07eab2c2cabfca25f8d9be139550c",
    "source": "27b0f4b82aa48d5184543e214231cafe043f37b5596919ff81d1c84eba191add",
    "protocol": "20d0de340d857ee01605ce7120170cf9cc5e812897520d03121707b506b8ac03",
}
START, CPU = time.monotonic(), time.process_time()
reads, opaque = [], 0

def read(path, cap=4 << 20):
    path = Path(path)
    st = path.lstat()
    assert stat.S_ISREG(st.st_mode) and not path.is_symlink()
    assert st.st_size <= cap
    body = path.read_bytes()
    assert len(body) == st.st_size
    reads.append({"path": str(path), "bytes": len(body),
                  "sha256": hashlib.sha256(body).hexdigest()})
    return body

def pin(body):
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}

def ref_equal(body, ref):
    assert pin(body) == {key: ref[key] for key in ("bytes", "sha256")}

def metadata(path, expected=None):
    body = read(path)
    if expected is not None:
        assert pin(body)["sha256"] == expected
    return json.loads(body), body

source, source_raw = metadata(FROZEN / "SOURCE_MANIFEST_FROZEN.json", EXPECTED["source"])
protocol, protocol_raw = metadata(FROZEN / "PROTOCOL_FROZEN.json", EXPECTED["protocol"])
for item in source["files"]:
    ref_equal(read(FROZEN / item["name"]), item)
master, master_raw = metadata(MASTER, EXPECTED["master"])
index, index_raw = metadata(PREP / "construct/PREPARED_INDEX.json", EXPECTED["prepared"])
assert index["schema"] == "fixed-c-prepared-batches-v2"
assert index["event"] == "fixed-c-terminal-305-v2" and index["phase"] == "construct"
assert index["exact_case_count"] == len(master["cases"]) == 305
assert index["account"] == "sunfo" and index["allocation_or_dispatch_performed"] is False
assert index["global_seal"] is None and index["old_unknown_job_untouched"] is True
assert index["master_metadata_sha256"] == EXPECTED["master"]
assert index["source_manifest"] == pin(source_raw)
assert all(index[k] == 0 for k in
           ("Actor", "Bellman_max_DP", "LP", "actual_graph_forwards",
            "inner_gzip_inflations", "scientific_JSON_decodes"))
code = read(PREP / "construct/CODE.zip")
entry = read(PREP / "construct/stage_entry.py")
ref_equal(code, source["code_zip"])
ref_equal(entry, source["entry"])
assert code == read(FROZEN / "CODE.zip") and entry == read(FROZEN / "stage_entry.py")
assert len(index["batches"]) == 20
all_cases, rows = [], []
candidate_roles = {"world", "own_graph", "joint_C_actions", "e6_actions", "r3_actions",
                   "C_own_pmf", "e6_own_pmf", "r3_own_pmf"}
for n, record in enumerate(index["batches"]):
    assert time.monotonic() - START <= 15
    assert record["batch_index"] == n
    assert record["dispatch_attempts"] == 0 and record["account_binding_verified"] is False
    assert record["request_id"] == f"wsp0b80-fixedc-305-v2-c{n:02}"
    directory = PREP / "construct" / f"construct_{n:02}"
    batch, batch_raw = metadata(directory / "BATCH.json")
    declaration, declaration_raw = metadata(directory / "PRIVATE_INPUT_MANIFEST.json")
    ref_equal(batch_raw, record["batch"])
    ref_equal(declaration_raw, record["declaration"])
    assert batch["cases"] == master["cases"][16*n:min(305, 16*(n+1))]
    assert batch["phase"] == "construct" and batch["global_seal"] is None
    assert batch["request_id"] == record["request_id"]
    assert [r["index"] for r in batch["cases"]] == record["cases"]
    all_cases.extend(record["cases"])
    assert declaration["schema"] == "hepta-private-input-manifest-v1"
    assert declaration["owning_task"] == record["request_id"]
    assert declaration["is_private"] is True
    assert declaration["license_name"] == "LicenseRef-Hepta-Private"
    inventory = declaration["files"]
    assert len(inventory) == 3 and [r["name"] for r in inventory] == ["BATCH.json", "CODE.zip", "PAYLOAD.zip"]
    assert [{k: r[k] for k in ("name", "bytes", "sha256")} for r in inventory] == record["private_inventory"]
    total = 0
    for r in inventory:
        p = Path(r["path"])
        expected = PREP / "construct/CODE.zip" if r["name"] == "CODE.zip" else directory / r["name"]
        assert p == expected and p.is_absolute()
        data = read(p)
        ref_equal(data, r)
        st = p.stat()
        assert stat.S_IMODE(st.st_mode) == 0o600 and st.st_uid == os.getuid()
        total += len(data)
    assert total == declaration["total_bytes"] <= 8 << 20
    expected_objects = {}
    for case in batch["cases"]:
        assert set(case["candidate_files"]) == candidate_roles
        for r in case["candidate_files"].values():
            name = r["object"]
            previous = expected_objects.setdefault(name, {k: r[k] for k in ("bytes", "sha256")})
            assert previous == {k: r[k] for k in ("bytes", "sha256")}
    payload = read(directory / "PAYLOAD.zip")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) and set(names) == set(expected_objects)
        for name in names:
            ref_equal(archive.read(name), expected_objects[name])
            opaque += 1
    assert record["private_protocol"]["protocol_sha256"] == "c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae"
    profile = record["private_protocol"]["process_profile"]
    assert (profile["cpu_soft_seconds"], profile["cpu_hard_seconds"], profile["wall_seconds"]) == (45, 46, 60)
    assert profile["address_space_bytes"] == 1 << 30 and profile["file_bytes"] == 4 << 20
    assert profile["nofile"] == 64 and profile["core_bytes"] == 0
    assert profile["nice"] == 15 and profile["affinity_count"] == 1
    rows.append({"batch_index": n, "request_id": record["request_id"],
                 "case_indices": record["cases"], "batch": pin(batch_raw),
                 "declaration": pin(declaration_raw), "payload": pin(payload),
                 "private_total_bytes": total,
                 "private_max_file_bytes": max(r["bytes"] for r in inventory),
                 "candidate_object_count": len(expected_objects), "owner_mode_pass": True,
                 "same_master_metadata": True, "candidate_object_set_exact": True,
                 "provider_plan_or_execute_called": False})
assert all_cases == list(range(305))
assert opaque == index["original_archival_objects_read"] == 2290
out = {"schema": "fixed-c-local-opaque-preparation-identity-audit-v1",
       "scope": "local package identity and declarations only; never decode inner scientific objects",
       "prepared_index": pin(index_raw), "source_manifest": pin(source_raw),
       "source_protocol": pin(protocol_raw), "master_metadata": pin(master_raw),
       "batches": rows, "case_count": 305, "batch_count": 20,
       "opaque_objects_read": opaque, "all_checks_passed": True,
       "max_private_total_bytes": max(r["private_total_bytes"] for r in rows),
       "max_private_file_bytes": max(r["private_max_file_bytes"] for r in rows),
       "construct_physical_bytes": sum(p.stat().st_size for p in (PREP/"construct").rglob("*") if p.is_file()),
       "remote_ready": False, "account_binding_verified": False, "allocation_or_dispatch_performed": False,
       "old_unknown_job_untouched": True,
       "science": {"Actor": 0, "DP": 0, "LP": 0, "scientific_json_decodes": 0,
                   "inner_gzip_inflations": 0, "new_worlds": 0},
       "read_manifest": reads, "cpu_seconds_before_report": time.process_time() - CPU,
       "wall_seconds_before_report": time.monotonic() - START}
target = PREP / "OPAQUE_IDENTITY_AUDIT.json"
with target.open("x") as f:
    json.dump(out, f, sort_keys=True, indent=2)
    f.write("\n")
print(json.dumps({"audit": str(target), **pin(target.read_bytes()),
                  "cases": 305, "batches": 20, "passed": True,
                  "max_private_total_bytes": out["max_private_total_bytes"]}))

