"""Floating dual proposals only; importing this module performs no search."""
import base64
import hashlib
import json
import math
import struct
from fractions import Fraction

INPUT_ID = {"bytes": 64865, "sha256": "72f9c02af86a475055e34025f993fbc1145aac04396d433923d771f08cf50e6b"}
CAPSULE_ID = {"bytes": 42008, "sha256": "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8"}
SWEEPS = (0, 8, 32, 128, 512, 2048)
QUANT_BITS = 48
MAX_COEFFICIENT = float(1 << 40)
EXPECTED_SEGMENTS = (
    ("teacher_hidden", 0, 12, 6144),
    ("protect_hidden", 6144, 32, 16384),
    ("original_rows", 22528, 3, 1536),
    ("rows", 24064, 3, 1536),
    ("row_ids", 25600, 1, 24),
    ("parent_new32_hidden", 25624, 32, 16384),
)

def require(ok, message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def quantized_wire(x):
    x = float(x)
    require(math.isfinite(x) and abs(x) <= MAX_COEFFICIENT, "finite bounded dual coefficient")
    value = Fraction(round(math.ldexp(x, QUANT_BITS)), 1 << QUANT_BITS)
    require(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 89,
            "quantized coefficient bit bound")
    return {"n": str(value.numerator), "d": str(value.denominator)}

def parse_original(input_bytes, np):
    require(type(input_bytes) is bytes and len(input_bytes) == INPUT_ID["bytes"], "fixed input byte capacity")
    require(identity(input_bytes) == INPUT_ID, "fixed original input bytes")
    data = json.loads(input_bytes)
    require(data["source_commit"] == "a595a8cf93ef0ee04e141a52bad09b6bea21b979"
            and data["source_stdout_blob"] == "2ad6d9d38c65dedd55ed0a678379b362f840be85", "fixed original source")
    capsule = data["capsule"]
    require(capsule["schema"] == "pft.kl.exact-lift-reuse-capsule.v1", "capsule schema")
    raw = base64.b64decode(capsule["data_base64"], validate=True)
    require(identity(raw) == capsule["data_identity"] == CAPSULE_ID, "original capsule identity")
    require(capsule["row_ids"] == [0, 2502, 4797]
            and capsule["teacher_call_ids"] == list(range(65, 77))
            and capsule["protect_call_ids"] == list(range(77, 109))
            and capsule["parent_new32_call_ids"] == list(range(1, 33)), "fixed original ordered rosters")
    require(len(capsule["segments"]) == 6, "complete segment roster")
    decoded = {}
    words = rows = 0
    for segment, (name, offset, count, size) in zip(capsule["segments"], EXPECTED_SEGMENTS, strict=True):
        require((segment["name"], segment["offset"], segment["bytes"]) == (name, offset, size), "segment extent")
        block = raw[offset:offset + size]
        require(hashlib.sha256(block).hexdigest() == segment["array"]["sha256"], "segment payload identity")
        stride = 24 if name == "row_ids" else 512
        require([hashlib.sha256(block[j * stride:(j + 1) * stride]).hexdigest() for j in range(count)]
                == segment["row_payload_sha256"], "every original row identity")
        rows += count
        if name == "row_ids":
            require(struct.unpack("<3q", block) == (0, 2502, 4797), "physical row IDs")
            require(segment["array"]["dtype"] == "int64" and segment["array"]["shape"] == [3], "row ID shape")
        else:
            require(segment["array"]["dtype"] == "float32"
                    and segment["array"]["shape"] == [count, 128], "original feature shape")
            array = np.frombuffer(block, dtype="<f4").reshape(count, 128).astype(np.float64)
            require(bool(np.isfinite(array).all()), "finite original F32")
            decoded[name] = array
            words += count * 128
    require(words == 10496 and rows == 83, "complete original decode")
    A = decoded["teacher_hidden"].T.copy()
    B = np.concatenate((decoded["protect_hidden"], decoded["parent_new32_hidden"]), axis=0).T.copy()
    reference = decoded["rows"] - decoded["original_rows"]
    binding = {"source_input_identity": INPUT_ID, "capsule_identity": CAPSULE_ID,
               "row_ids": capsule["row_ids"], "teacher_call_ids": capsule["teacher_call_ids"],
               "protect_call_ids": capsule["protect_call_ids"],
               "parent_new32_call_ids": capsule["parent_new32_call_ids"],
               "F32_words_decoded": words, "row_payload_hashes_checked": rows,
               "I64_row_ids": 3, "fresh_holdout": False}
    return A, B, reference, binding

def search_arrays(A, B, reference, np, emit):
    """Fixed six-checkpoint cyclic dual ascent; no adaptive extra iterations."""
    require(A.ndim == B.ndim == reference.ndim == 2, "matrix dimensions")
    d, m = A.shape
    n, r = B.shape[1], reference.shape[0]
    require(1 <= d <= 128 and 1 <= m <= min(d, 12) and 1 <= n <= 64 and 1 <= r <= 3
            and B.shape[0] == d and reference.shape[1] == d, "bounded search dimensions")
    require(all(bool(np.isfinite(x).all()) for x in (A, B, reference)), "finite search matrices")
    require(all(x.dtype == np.dtype("float64") for x in (A, B, reference)), "fixed F64 proposal arithmetic")
    eps = 1.0 / 5000.0
    with np.errstate(all="raise"):
        T_float = reference @ A
        Qa, Ra = np.linalg.qr(A, mode="reduced")
        require(Qa.shape == (d, m) and Ra.shape == (m, m), "QR shape")
        require(bool(np.isfinite(Ra).all()) and bool((np.abs(np.diag(Ra)) > 0).all()),
                "numerically nonzero teacher diagonal; no mathematical rank claim")
        U = np.linalg.solve(Ra.T, T_float.T).T
        Lambda0 = np.linalg.solve(Ra, U.T).T
        projection_coefficients = np.linalg.solve(Ra, Qa.T @ B)
        D0 = U @ Qa.T
        residual_features = B - Qa @ (Qa.T @ B)
        K = residual_features.T @ residual_features
        K = (K + K.T) * 0.5
        C = D0 @ B
        require(all(bool(np.isfinite(x).all()) for x in (Lambda0, projection_coefficients, K, C)),
                "finite computed proposal matrices")
        require(bool((np.diag(K) > 0).all()), "numerically zero protection direction; proposal search unavailable")
        Z = np.zeros((r, n), dtype=np.float64)
        residual = C.copy()
        candidates = []
        sweeps = coordinate_updates = 0
        for checkpoint in SWEEPS:
            while sweeps < checkpoint:
                for j in range(n):
                    partial = residual[:, j] + K[j, j] * Z[:, j]
                    new = np.sign(partial) * np.maximum(np.abs(partial) - eps, 0.0) / K[j, j]
                    change = new - Z[:, j]
                    Z[:, j] = new
                    residual -= change[:, None] * K[j, :][None, :]
                    coordinate_updates += r
                sweeps += 1
            residual = C - Z @ K
            Lambda = Lambda0 + Z @ projection_coefficients.T
            require(all(bool(np.isfinite(x).all()) for x in (Lambda, Z, residual)), "finite checkpoint")
            require(float(np.max(np.abs(Lambda))) <= MAX_COEFFICIENT
                    and float(np.max(np.abs(Z))) <= MAX_COEFFICIENT, "dual magnitude capacity")
            lw = [[quantized_wire(x) for x in row] for row in Lambda]
            zw = [[quantized_wire(x) for x in row] for row in Z]
            float_bytes = Lambda.astype("<f8").tobytes(order="C") + Z.astype("<f8").tobytes(order="C")
            item = {"sweeps": checkpoint, "kind": "DUAL_LOWER", "Lambda": lw, "Z": zw,
                    "quantization_bits": QUANT_BITS, "coordinate_updates": coordinate_updates,
                    "proposal_f64_identity": identity(float_bytes),
                    "proposal_f64_base64": base64.b64encode(float_bytes).decode("ascii"),
                    "proposal_f64_layout": {"Lambda_shape": [r, m], "Z_shape": [r, n], "order": "C", "dtype": "<f8"},
                    "mathematical_conclusion": "NOT_VERIFIED"}
            candidates.append(item)
            emit({"event": "CANDIDATE", "sweeps": checkpoint, "coordinate_updates": coordinate_updates,
                  "proposal_f64_identity": identity(float_bytes)})
        require(len(candidates) == 6 and coordinate_updates == 2048 * r * n, "fixed finite search work")
    return candidates, {"QR_calls": 1, "linear_solve_calls": 3, "coordinate_updates": coordinate_updates,
                        "completed_sweeps": sweeps, "fixed_checkpoints": list(SWEEPS),
                        "operation_count_is_not_CPU_or_instruction_bound": True}

def produce_original(input_bytes, np, emit):
    A, B, reference, binding = parse_original(input_bytes, np)
    candidates, counts = search_arrays(A, B, reference, np, emit)
    return {"schema": "pft.same-target-joint-raw-dual-proposals.v1", "status": "PROPOSED_NOT_VERIFIED",
            "binding": binding, "candidates": candidates, "search_counts": counts,
            "mathematical_conclusion": "NOT_VERIFIED", "new_model_forwards": 0, "native_calls": 0,
            "weights_written": 0, "source_archive_or_NPY_decodes": 0,
            "target_contract": "same existing candidate exact teacher displacement and original total norm budget",
            "numerical_projection_or_rank_is_not_trusted_by_verifier": True}
