"""Post-run read-only audit and complete private evidence archive; zero solvers/forwards."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import io
import json
import math
import os
import stat
import struct
import sys
import time
import zipfile
import numpy as np

START = time.monotonic()
CPU = time.process_time()
GRID = 1 << 256
assert F(9,4*193*3**193) < F(1,GRID)


def check():
    assert time.monotonic()-START < 240 and time.process_time()-CPU < 180


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle,"sha256").hexdigest()


def verify(path,item):
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not path.is_symlink()
    assert "bytes" not in item or info.st_size == item["bytes"]
    assert digest(path) == item["sha256"],str(path)


def write(path,value):
    with path.open("x") as handle:
        json.dump(value,handle,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def fixed_reference(a,b):
    if a == 0:
        return 0,0
    assert 0 <= 3*a <= b
    lower = a*GRID//b
    upper = -(-a*GRID//b)
    square = (lower*lower//GRID,-(-upper*upper//GRID))
    powers = (lower,upper)
    sums = [0,0]
    for n in range(96):
        d = 2*n+1
        sums[0] += 2*powers[0]//d
        sums[1] += -(-2*powers[1]//d)
        powers = (powers[0]*square[0]//GRID,-(-powers[1]*square[1]//GRID))
    return sums[0],sums[1]+1


TWO = fixed_reference(1,3)


def reference(q):
    q = F(q)
    if q == 0:
        return 0,0
    a,b,k = q.denominator+q.numerator,q.denominator-q.numerator,0
    while a >= 2*b:
        b *= 2
        k += 1
    lower,upper = fixed_reference(a-b,a+b)
    return lower+k*TWO[0],upper+k*TWO[1]


def main():
    root,job_directory = map(Path,sys.argv[1:3])
    out = root / "independent_review_v1"
    out.mkdir(mode=0o700,exist_ok=False)
    os.umask(0o077)
    proposal = root / "proposal_v1"
    manifest_path = proposal / "MANIFEST.json"
    assert digest(manifest_path) == "a6c790fbd05a9fe22ebd6d5caf5f4ce7da5bd9142752ab997127d5a899f62470"
    manifest = json.loads(manifest_path.read_bytes())
    for name,item in manifest.items():
        verify(proposal / name,item)
        check()
    result = json.loads((proposal / "RESULT.json").read_bytes())
    assert result["status"] == "NUMERICAL_NO_ENDPOINT_UNPROVEN" and result["solver_calls"] == 1
    assert result["candidate"] is None and result["actual_requests"] == result["model_calls"] == result["owner_calls"] == 0
    assert not any(result[k] for k in ("source_changes","runtime_changes","input_changes"))
    assert result["resource_gate"]["passed"]
    assert not (root / "qualification_v1").exists()
    with np.load(proposal / "SOLVER_RETURNED.private.npz",allow_pickle=False) as z:
        assert z.files == []
    protocol = json.loads((root / "PROTOCOL.json").read_bytes())
    seal = json.loads((root / "SOURCE_SEAL.json").read_bytes())
    for name,item in seal["files"].items():
        verify(root/name,item)
    records = json.loads((proposal / "INPUT_LINEAGE.private.json").read_bytes())
    for path,item in records.items():
        verify(Path(path),item)
        check()
    with np.load(proposal / "BASELINE_ACTION_DATA.private.npz",allow_pickle=False) as z:
        data = {k:z[k].copy() for k in z.files}
    with np.load(proposal / "LP_SUPPLIED.private.npz",allow_pickle=False) as z:
        lp = {k:z[k].copy() for k in z.files}
    assert data["hidden"].shape == (59256,49) and len(lp["rhs"]) == 72503
    assert lp["coefficients"].size == 3548041
    assert np.array_equal(lp["lower"],np.r_[np.full(49,-8.),np.zeros(49)])
    assert np.array_equal(lp["upper"],np.r_[np.full(49,8.),np.full(49,np.inf)])
    assert np.array_equal(lp["objective"],np.r_[np.zeros(49),np.ones(49)])
    checkpoint = json.loads((proposal / "original_checkpoint.json").read_bytes())["network"]
    source_words = [x for row in checkpoint["w1"] for x in row]+checkpoint["b1"]+[x for row in checkpoint["w2"] for x in row]+checkpoint["b2"]
    assert len(source_words) == 4324
    source_belief = np.asarray(source_words[4272:4320]+[source_words[4323]],dtype="<f8")
    assert lp["original_belief"].tobytes() == source_belief.tobytes()
    radius_record = json.loads((proposal / "DECLARED_SOURCE_RADIUS.json").read_bytes())
    radius = struct.unpack("<d",bytes.fromhex(radius_record["radius_word"]))[0]
    square = sum(((8+abs(F(float(v))))**2 for v in source_belief),F(0))
    assert square == F(radius_record["source_only_square_exact"])
    assert F(math.nextafter(radius,-math.inf))**2 < square <= F(radius)**2
    snapshot = json.loads(Path(protocol["input_snapshot_path"]).read_bytes())
    trace_root = Path(snapshot["trace_root"])
    count = 0
    for world in snapshot["worlds"]:
        trace = json.loads((trace_root/world["trace"]["path"]).read_bytes())
        for row in trace["rows"]:
            i = count
            assert data["state_sha256"][i].decode() == row["state_sha256"]
            assert data["public_sha256"][i].decode() == world["public"]["sha256"]
            for array,field in (("hidden","hidden_f64_le_hex"),("heads","base_head_f64_le_hex"),("scores","baseline_scores_f64_le_hex")):
                assert data[array][i].tobytes().hex() == row[field]
            assert data["legal"][i].tolist() == row["legal"]
            assert int(data["old_actions"][i]) == row["baseline_action"]
            assert int(data["targets"][i]) == row["candidate_action"]
            count += 1
        check()
    assert count == 59256
    enclosed = json.loads((proposal / "THRESHOLD_ENCLOSURES.private.json").read_bytes())
    thresholds = enclosed["thresholds"]
    error = F(struct.unpack("<d",bytes.fromhex(enclosed["affine_error_upward_word"]))[0])
    assert error >= F(enclosed["affine_error_exact"])
    margin = F(1,2**30)
    for threshold in thresholds:
        q = struct.unpack("<d",bytes.fromhex(threshold["q_word"]))[0]
        low,high = reference(q)
        assert int(threshold["lower_grid_integer"]) << 64 <= low <= high <= int(threshold["upper_grid_integer"]) << 64
        boundary = -F(int(threshold["upper_grid_integer"]),2**192) if threshold["terminal"] else F(int(threshold["lower_grid_integer"]),2**192)
        rhs = struct.unpack("<d",bytes.fromhex(threshold["inward_rhs_word"]))[0]
        assert F(rhs) <= boundary-error-margin < F(math.nextafter(rhs,math.inf))
    cursor = 0
    for i in range(count):
        old,target = int(data["old_actions"][i]),int(data["targets"][i])
        scores,legal = data["scores"][i],data["legal"][i]
        winner = 0
        for action in range(1,6):
            if legal[action] and scores[action] > scores[winner]:
                winner = action
        assert winner == old
        if old in (1,2,3):
            assert target == old and 0 < scores[old] < 1
            q,directions,is_terminal = float(scores[old]),(1,-1),False
        else:
            assert old in (4,5) and target in (4,5)
            q = max([0.0]+[float(scores[a]) for a in range(1,4) if legal[a]])
            directions,is_terminal = ((-1,) if target == 5 else (1,)),True
        for direction in directions:
            a,b = int(lp["pointers"][cursor]),int(lp["pointers"][cursor+1])
            assert b-a == 49 and np.array_equal(lp["columns"][a:b],np.arange(49))
            expected = data["hidden"][i].view("<u8").copy()
            if direction < 0:
                expected ^= np.uint64(1 << 63)
            assert lp["coefficients"][a:b].view("<u8").tobytes() == expected.tobytes()
            assert int(lp["state_index"][cursor]) == i and int(lp["row_kind"][cursor]) == int(is_terminal)
            assert int(lp["row_sign"][cursor]) == direction
            threshold = thresholds[int(lp["threshold_index"][cursor])]
            assert threshold["q_word"] == struct.pack("<d",q).hex() and threshold["terminal"] == is_terminal
            assert lp["rhs"][cursor].tobytes().hex() == threshold["inward_rhs_word"]
            cursor += 1
        if i % 1024 == 0:
            check()
    assert cursor == 72405
    for j in range(49):
        for direction in (1,-1):
            a,b = map(int,lp["pointers"][cursor:cursor+2])
            assert b-a == 2 and list(lp["columns"][a:b]) == [j,49+j]
            assert list(lp["coefficients"][a:b]) == [direction,-1]
            assert lp["rhs"][cursor] == direction*lp["original_belief"][j]
            cursor += 1
    assert cursor == 72503
    closure = {}
    for name in ("request.json","started.json","child.json","exit.json","exit.witness.json","stdout.log","stderr.log"):
        path = job_directory/name
        raw = path.read_bytes()
        with (out/("JOB_"+name)).open("xb") as handle:
            handle.write(raw)
        closure[name] = {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    terminal = json.loads((job_directory/"exit.json").read_bytes())
    assert terminal["exit_code"] == 0
    diagnostic = json.loads((proposal / "REPRESENTATION_DIAGNOSTIC.private.json").read_bytes())
    saturation = diagnostic["hidden_saturation"]
    audit = {"schema":"hepta.b49.independent-post-run-audit.v1","status":"COMPLETE_NUMERICAL_NEGATIVE_PRESERVED_AS_UNPROVEN",
        "source_commit":seal["git_commit"],"result_sha256":digest(proposal/"RESULT.json"),
        "manifest_sha256":digest(manifest_path),"input_files_verified":len(records),
        "states_rebound_to_original_trace_words_and_actions":count,
        "LP_rows_independently_checked":cursor,"exact_256_bit_threshold_crosschecks":len(thresholds),
        "finite_endpoint_or_dual_marginals_returned":False,"native_or_owner_dispatched":False,
        "original_solver_calls":1,"review_solver_calls":0,"review_model_calls":0,
        "all_hidden_entries":count*48,"exact_saturated_entries":sum(c["minus_one"]+c["plus_one"] for c in saturation),
        "hidden_columns_with_any_exact_saturation":sum(c["minus_one"]+c["plus_one"] > 0 for c in saturation),
        "hidden_columns_constant_f64":sum(c["distinct_F64_words"] == 1 for c in saturation),
        "exact_H_mask_target_conflict_groups":diagnostic["conflicting_target_groups"],
        "scope":"No exact infeasibility certificate and no native impossibility claim.",
        "closure_pins":closure,"cpu_seconds_before_pack":time.process_time()-CPU,
        "wall_seconds_before_pack":time.monotonic()-START}
    write(out/"AUDIT.json",audit)
    items = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_relative_to(root/"evidence_v1"):
            items["study/"+str(path.relative_to(root))] = path
    for ordinal,path in enumerate(sorted(records)):
        items[f"registered_inputs/{ordinal:04d}_{Path(path).name}"] = Path(path)
    runtime = protocol["runtime"]
    extra = [runtime["receipt"],protocol["python_environment"],protocol["solver_environment_source"],protocol["parent_protocol"]]
    extra += list(runtime["binaries"].values())+runtime["libraries"]
    python = json.loads(Path(protocol["python_environment"]["path"]).read_bytes())
    extra += [python[k] for k in ("python_executable","numpy_init","numpy_ufunc_kernel")]
    solver = json.loads(Path(protocol["solver_environment_source"]["path"]).read_bytes())["runtime"]
    extra += [x["file"] for x in solver["modules"].values()]
    for ordinal,item in enumerate(extra):
        path = Path(item["path"])
        verify(path,item)
        items[f"runtime/{ordinal:03d}_{path.name}"] = path
    pack = root/"evidence_v1"
    pack.mkdir(mode=0o700,exist_ok=False)
    package = {}
    for archive,path in items.items():
        package[archive] = {"source":str(path),"bytes":path.stat().st_size,"sha256":digest(path)}
    write(pack/"PACKAGE_MANIFEST.private.json",package)
    archive_path = pack/"original4324_b49_action_map_complete.private.zip"
    with zipfile.ZipFile(archive_path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=4,allowZip64=True) as archive:
        archive.write(pack/"PACKAGE_MANIFEST.private.json","PACKAGE_MANIFEST.private.json")
        for name,path in items.items():
            check()
            archive.write(path,name,compress_type=zipfile.ZIP_STORED if path.suffix in (".npz",".zip") else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.testzip() is None
        for name,item in package.items():
            raw = archive.read(name)
            assert len(raw) == item["bytes"] and hashlib.sha256(raw).hexdigest() == item["sha256"]
    complete = {"status":"COMPLETE_PRIVATE_EVIDENCE_VERIFIED","archive":archive_path.name,
        "bytes":archive_path.stat().st_size,"sha256":digest(archive_path),"files":len(package)+1,
        "source_result_sha256":audit["result_sha256"],"audit_sha256":digest(out/"AUDIT.json"),
        "cpu_seconds":time.process_time()-CPU,"wall_seconds":time.monotonic()-START,
        "new_solver_calls":0,"new_model_calls":0}
    write(pack/"COMPLETE.json",complete)
    print(json.dumps({"audit":audit,"evidence":complete}))


if __name__ == "__main__":
    main()
