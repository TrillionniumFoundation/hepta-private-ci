"""Read-only byte/schema audit of two already completed historical studies.

No NumPy import, array evaluation, model loading, DP, optimization or new sample.
The original files are never modified or extracted over another task's inputs.
"""
import ast
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).parent
EXPECTED = json.loads((ROOT / "EXPECTED_INPUT_PINS.json").read_bytes())
FITS = ("11", "23", "37", "53", "71")
ARMS = ("KEEP", "FULL", "SIGN", "CONF")
DETAIL = ("actions", "values", "occupancy", "raw_gap", "scores")
MAX_ARCHIVE = 128 << 20

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return dict(bytes=len(raw), sha256=sha(raw))

def read_zip(raw, count=None):
    archive = zipfile.ZipFile(io.BytesIO(raw))
    names = archive.namelist()
    if (len(names) != len(set(names)) or count is not None and len(names) != count
            or sum(i.file_size for i in archive.infolist()) > MAX_ARCHIVE
            or any(n.startswith("/") or ".." in Path(n).parts for n in names)
            or archive.testzip() is not None):
        raise ValueError("bounded original ZIP membership/CRC")
    return archive

def complete_inner(outer, expected, count):
    raw = outer.read("actual/owner/RESULTS.zip")
    if pin(raw) != expected:
        raise ValueError("original inner archive whole pin")
    archive = read_zip(raw, count)
    manifest = json.loads(archive.read("ARTIFACT_MEMBERS.json"))
    if set(archive.namelist()) != set(manifest) | {"ARTIFACT_MEMBERS.json"}:
        raise ValueError("complete member manifest")
    for name, wanted in manifest.items():
        if pin(archive.read(name)) != wanted:
            raise ValueError("complete member SHA: " + name)
    return archive

def npy(raw):
    if raw[:6] != b"\x93NUMPY":
        raise ValueError("NPY magic")
    version = tuple(raw[6:8])
    if version == (1, 0):
        header_start, size = 10, struct.unpack_from("<H", raw, 8)[0]
    elif version in ((2, 0), (3, 0)):
        header_start, size = 12, struct.unpack_from("<I", raw, 8)[0]
    else:
        raise ValueError("NPY version")
    if size > 4096:
        raise ValueError("bounded NPY header")
    header = ast.literal_eval(raw[header_start:header_start+size].decode("utf-8"))
    if set(header) != {"descr", "fortran_order", "shape"} or header["fortran_order"]:
        raise ValueError("original C array header")
    dtype = header["descr"]
    itemsizes = {"<f8": 8, "<i8": 8, "|i1": 1}
    if dtype not in itemsizes or not isinstance(header["shape"], tuple):
        raise ValueError("fixed nonobject numerical dtype")
    elements = 1
    for value in header["shape"]:
        if type(value) is not int or value < 0 or value > 200000:
            raise ValueError("bounded array shape")
        elements *= value
    payload = raw[header_start+size:]
    if len(payload) != elements * itemsizes[dtype]:
        raise ValueError("complete NPY payload")
    dtype_name = {"<f8": "float64", "<i8": "int64", "|i1": "int8"}[dtype]
    return dict(shape=list(header["shape"]), dtype=dtype_name, sha256=sha(payload))

def main():
    cpu, wall = time.process_time(), time.monotonic()
    record = dict(schema="hepta-b49-existing-byte-schema-readback-v1", status="FAILED",
        fits={}, source_work=dict(model_loads=0, hidden_calls=0, head_calls=0, DP_calls=0,
            solver_calls=0, new_samples=0, numpy_imports=0), completed_array_payloads=0)
    try:
        files = ROOT / "materialized"
        braw = (files / "Hepta_Renewal_B49_Fixed_Class_Actual_20261130.zip").read_bytes()
        fraw = (files / "Hepta_Renewal_Posterior_Factorial_Actual_20261130.zip").read_bytes()
        if pin(braw) != dict(bytes=1405497, sha256="9171e8c9ccff3f0a63a2aca7b6861a07ad86336308bfd03ce8868a627a75678e"):
            raise ValueError("old B49 public outer pin")
        record["outer_archives"] = {"B49": pin(braw), "posterior": pin(fraw)}
        with read_zip(braw, 26) as outer_b, read_zip(fraw, 41) as outer_f:
            with complete_inner(outer_b, EXPECTED["b49_inner"], 25) as b, complete_inner(outer_f, EXPECTED["factorial_inner"], 326) as f:
                bresult = json.loads(b.read("RESULT.json"))
                fresult = json.loads(f.read("RESULT.json"))
                if pin(b.read("RESULT.json")) != dict(bytes=55486, sha256="4530802390c5715bd34bf148f896214060b8649f5cef8eab8f89a1b82b8c649b"):
                    raise ValueError("old complete scientific result")
                if pin(f.read("RESULT.json")) != dict(bytes=1250256, sha256="429fb9cc56fef40d0a7d0e5be89c6b7b58f0f670f977474e08faae36f44aba14"):
                    raise ValueError("old complete factorial result")
                if bresult["status"] != "COMPLETE" or fresult["status"] != "COMPLETE":
                    raise ValueError("historical scientific completion")
                for fit in FITS:
                    wanted = EXPECTED["fits"][fit]
                    system = json.loads(b.read(fit + "/SYSTEM.json"))
                    result = json.loads(b.read(fit + "/RESULT.json"))
                    if result != bresult["fits"][fit] or result["status"] != "SOLVER_ABSTAINED":
                        raise ValueError("parent result identity")
                    if (system["matrix_sha256"] != wanted["matrix_sha256"]
                            or system["rhs_sha256"] != wanted["rhs_sha256"]
                            or system["rows"] != wanted["constraint_rows"]
                            or system["columns"] != 49
                            or len(system["identities"]) != system["rows"]):
                        raise ValueError("retained full system identity")
                    kinds = {}
                    for item in system["identities"]:
                        ordinal, node, sign = item["ordinal"], item["node"], item["sign"]
                        if type(ordinal) is not int or not 0 <= ordinal < 32 or sign not in (-1, 1):
                            raise ValueError("original constraint identity")
                        graph = wanted["graphs"][ordinal]
                        if type(node) is not int or not 0 <= node < graph["row_end"] - graph["row_start"]:
                            raise ValueError("original graph row")
                        kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
                    with read_zip(b.read(fit + "/VECTORS.npz")) as vectors:
                        names = vectors.namelist()
                        if names != ["rhs.npy"]:
                            raise ValueError("abstained solver unexpectedly retained other vectors")
                        rhs = npy(vectors.read("rhs.npy"))
                        if rhs != dict(shape=[system["rows"]], dtype="float64", sha256=system["rhs_sha256"]):
                            raise ValueError("complete RHS bytes")
                    array_count = 0
                    for ordinal, graph in enumerate(wanted["graphs"]):
                        world = json.loads(f.read(fit + "_" + str(ordinal) + "/WORLD.json"))
                        if world["result"] != fresult["fits"][fit][ordinal]:
                            raise ValueError("world result identity")
                        old = world["result"]
                        if (old["world_index"] != graph["world_index"]
                                or old["graph_sha256"] != graph["graph"]["sha256"]
                                or old["model_sha256"] != wanted["model"]["sha256"]):
                            raise ValueError("original world/model/graph identity")
                        expected_keys = {"belief", "logits", "posterior"} | {a + "/" + k for a in ARMS for k in DETAIL}
                        if set(world["arrays"]) != expected_keys:
                            raise ValueError("original23 cached array keys")
                        with read_zip(f.read(fit + "_" + str(ordinal) + "/ARRAYS.npz"), 23) as arrays:
                            if set(arrays.namelist()) != {k + ".npy" for k in expected_keys}:
                                raise ValueError("complete NPZ array membership")
                            for key in sorted(expected_keys):
                                got = npy(arrays.read(key + ".npy"))
                                if got != world["arrays"][key]:
                                    raise ValueError("original array dtype/shape/payload SHA")
                                array_count += 1
                                record["completed_array_payloads"] += 1
                    work = result["work"]["solver_work"]
                    record["fits"][fit] = dict(rows=system["rows"], constraint_kind_counts=kinds,
                        rhs=rhs, only_rhs_retained=True, active_set_indices_retained=False,
                        multipliers_retained=False, candidate_retained=False,
                        matrix_stored=False, matrix_reconstructable_from_original_H_and_identities=True,
                        matrix_sha256=system["matrix_sha256"],
                        failure=result["error"], last_active=work["active_solver_trace"][-1]["active"],
                        exact_dependency_attempts=work.get("exact_dependency_attempts", 0),
                        cached_worlds=32, cached_arrays=array_count)
                record.update(status="PASS", inner_B49_members=25, inner_factorial_members=326,
                    full_member_CRC_SHA=True, input_H_current_bytes_checked=False,
                    no_certificate_inferred_from_scalar_trace=True,
                    arrays_checked_as_bytes_and_headers_only=True)
    except BaseException:
        record["error"] = traceback.format_exc()
    finally:
        record.update(cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall,
            cost_scope="This read-only local byte/schema pass only; imports, download and receipt-write/exit tail are not all included.")
        raw = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        with (ROOT / "BYTE_SCHEMA_READBACK.json").open("xb") as out:
            out.write(raw)
        print(raw.decode(), end="")
    return 0 if record["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
