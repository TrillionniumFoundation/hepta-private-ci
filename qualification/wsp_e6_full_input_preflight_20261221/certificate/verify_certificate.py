"""Independent reader: reconstruct all original H48/actions from the raw group certificate."""
import gzip
import hashlib
import json
import struct
import sys
import time
import zipfile
from collections import defaultdict
from pathlib import Path


def verify(path):
    wall, cpu = time.monotonic(), time.process_time()
    sha = lambda b: hashlib.sha256(b).hexdigest()
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read("MANIFEST.json"))
        assert set(z.namelist()) == set(manifest) | {"MANIFEST.json"}
        data = {n: z.read(n) for n in manifest}
        for name, pin in manifest.items():
            assert len(data[name]) == pin["bytes"] and sha(data[name]) == pin["sha256"]
    keys_raw, ids_raw = data["GROUP_KEYS.raw406"], data["ROW_TO_GROUP.u32le"]
    assert len(keys_raw) == 48139*406 and len(ids_raw) == 76984*4
    keys = [keys_raw[i:i+406] for i in range(0,len(keys_raw),406)]
    assert all(a < b for a,b in zip(keys,keys[1:])), "unique exact sorted keys"
    for key in keys:
        assert all((w & 0x7fffffffffffffff) <= 0x3ff0000000000000 for w in struct.unpack("<48Q",key[:384]))
        assert all(v in (0,1) for v in key[384:390]) and any(key[384:390])
        assert all(w & 0x7ff0000000000000 != 0x7ff0000000000000 for w in struct.unpack("<2Q",key[390:]))
    ids = struct.unpack("<76984I",ids_raw)
    assert set(ids) == set(range(48139)), "every group used; no absent or phantom groups"
    rows = json.loads(gzip.decompress(data["TARGET_ROWS.private.json.gz"]))
    axes = json.loads(data["CASE_AXIS.private.json"])
    assert len(rows) == 76984 and len(axes) == 177
    original_e6 = json.loads(data["ORIGINAL_E6_RESULT.json"])
    original_r3 = json.loads(data["ORIGINAL_R3_RESULT.json"])
    e6pins = {p["path"]:p for p in original_e6["fully_completed_artifacts"]}
    r3pins = {p["path"]:p for p in original_r3["fully_completed_artifacts"]}
    assert sha(data["ORIGINAL_E6_RESULT.json"]) == "3ddf83b54ff62bcfddae809a173723289fc6e123df5846190a84a5795c62e013"
    assert sha(data["ORIGINAL_R3_RESULT.json"]) == "c82f15dcb4d065002d2a0dc8584abbe0915e745b9354c567737336c92511151d"
    groups = defaultdict(list)
    offset = 0
    for ordinal, axis in enumerate(axes):
        assert axis["ordinal"] == ordinal and axis["first_global_row"] == offset
        sub = rows[offset:offset+axis["states"]]
        h, terminal, e6, old = bytearray(), bytearray(), bytearray(), bytearray()
        for state,row in enumerate(sub):
            assert row["ordinal"] == ordinal and row["state"] == state and row["case_id"] == axis["case_id"]
            key = keys[ids[offset+state]]
            assert key[384:390] == bytes(row["legal_mask"])
            h.extend(key[:384]); terminal.extend(key[390:]); e6.append(row["e6_action"]); old.append(row["old_action"])
            assert row["target"] == (row["old_action"] if row["unsafe"] else row["e6_action"])
            assert row["target"] in row["required_allowed"]
            groups[ids[offset+state]].append(row)
        for raw, role, original in ((h,"H48",e6pins),(e6,"actions",e6pins),(old,"reference_actions",r3pins)):
            pin = axis[role]
            assert pin == original[pin["path"]] and len(raw)==pin["bytes"] and sha(raw)==pin["sha256"]
        assert len(terminal)==axis["projected_terminal_bytes"] and sha(terminal)==axis["projected_terminal_sha256"]
        offset += axis["states"]
    assert offset==76984
    unsafe_groups, extra, reversions, collision_old49 = 0,0,0,0
    for members in groups.values():
        assert len({r["old_action"] for r in members})==len({r["e6_action"] for r in members})==1
        assert len({r["target"] for r in members})==1
        if any(r["unsafe"] for r in members):
            unsafe_groups += 1
            for r in members:
                assert r["old_action"] in r["required_allowed"]
                reversions += r["e6_action"] != r["old_action"]
                extra += not r["unsafe"] and r["e6_action"] != r["old_action"]
                collision_old49 += r["original49"]
    assert reversions==227 and extra==collision_old49==0
    assert sum(r["unsafe"] for r in rows)==227
    return dict(status="INDEPENDENT_COMPLETE_RAW_KEY_RECONSTRUCTION_PASSED", groups=len(groups), rows=len(rows),
                reconstructed_original_H48_bytes=76984*384, reconstructed_original_actions=76984*2,
                unsafe_input_groups=unsafe_groups, minimum_binary_reversions=reversions, extra_reversions=extra,
                unsafe_group_original49_members=collision_old49, new_model_or_value_calls=0,
                parameter_feasibility_proved=False, cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True))
