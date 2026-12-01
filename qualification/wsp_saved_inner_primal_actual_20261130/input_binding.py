"""Pure whole-byte authentication of five saved objects; no filesystem/NumPy."""
import ast
import hashlib
import io
import json
import math
import zipfile

CAP = 2 << 20


def pin(raw):
    if type(raw) is not bytes:
        raise ValueError("original bytes required")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def npy(raw, expected):
    if len(raw) < 10 or raw[:8] != b"\x93NUMPY\x01\x00":
        raise ValueError("original NPY v1 only")
    length = int.from_bytes(raw[8:10], "little")
    if length > 1024 or len(raw) < 10 + length:
        raise ValueError("bounded complete NPY header")
    header = ast.literal_eval(raw[10:10 + length].decode("latin1"))
    shape = tuple(expected["shape"])
    payload = raw[10 + length:]
    if (header != {"descr": "<f8", "fortran_order": False, "shape": shape}
            or len(payload) != 8 * math.prod(shape)
            or hashlib.sha256(payload).hexdigest() != expected["sha256"]):
        raise ValueError("original F64 payload shape or SHA")
    return payload


def arrays(raw, specs):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        info = archive.infolist()
        names = [item.filename for item in info]
        if (len(names) != len(specs) or
                set(names) != {name + ".npy" for name in specs} or
                sum(item.file_size for item in info) > CAP or
                any(item.file_size > CAP or item.flag_bits & 1 for item in info)):
            raise ValueError("bounded exact original NPZ members")
        # ZipFile.read checks each member CRC; all members, even unused lambda,
        # are authenticated. Original values are not made public.
        return {name: npy(archive.read(name + ".npy"), spec)
                for name, spec in specs.items()}


def authenticate(blobs, protocol):
    """Return unchanged raw A,b,q0,p payloads; does not calculate a primal."""
    expected = protocol["input_files"]
    if (set(blobs) != {"matrix", "vectors", "rhs", "system", "original_result"}
            or set(blobs) != set(expected)):
        raise ValueError("all five complete original objects")
    for name, raw in blobs.items():
        if len(raw) > CAP or pin(raw) != expected[name]:
            raise ValueError("original complete-file pin: " + name)
    matrix = arrays(blobs["matrix"], protocol["matrix_arrays"])
    vectors = arrays(blobs["vectors"], protocol["vector_arrays"])
    rhs = arrays(blobs["rhs"], protocol["rhs_arrays"])
    if (len(matrix["matrix"]) != 657 * 147 * 8 or
            len(matrix["parent_q"]) != 147 * 8 or
            len(vectors["point"]) != 147 * 8 or
            matrix["inner"] != rhs["inner"] or matrix["outer"] != rhs["outer"]):
        raise ValueError("complete 657x147 matrix/parent/point and identical original RHS")
    system, old = json.loads(blobs["system"]), json.loads(blobs["original_result"])
    binding = protocol["binding"]
    if (system["fit"] != 53 or system["rows"] != 657 or system["dimensions"] != 147
            or system["dense_matrix_saved"] is not False
            or system["matrix_sha256"] != protocol["matrix_arrays"]["matrix"]["sha256"]
            or system["inner_rhs_sha256"] != protocol["matrix_arrays"]["inner"]["sha256"]
            or system["outer_rhs_sha256"] != protocol["matrix_arrays"]["outer"]["sha256"]
            or system["method_sha256"] != binding["original_cell_protocol_sha256"]
            or len(system["identities"]) != 657
            or len(system["worlds"]) != 32
            or hashlib.sha256(canonical(system["identities"])).hexdigest()
                != binding["row_identity_sha256"]
            or system["rhs_archive"] != expected["rhs"]):
        raise ValueError("same original full657 system and row identity")
    solve = old["work"]["solvers"]["inner"]
    if (old["status"] != "EXACT_OUTER_CELL_EXCLUDED"
            or old["stage"] != "INNER_NUMERICAL_SOLVE"
            or old["candidate_created"] is not False
            or old["work"]["affine_rows"] != 657
            or solve["returned_vectors_artifact"] != expected["vectors"]):
        raise ValueError("existing original inner-returned delta, not a new solver")
    return {
        "matrix": matrix["matrix"], "inner": matrix["inner"],
        "parent_q": matrix["parent_q"], "point": vectors["point"],
        "rows": 657,
        "original_numeric_solver_metadata_is_not_exact_primal_proof": True,
        "source_numeric_conditions_requalified": False,
    }
