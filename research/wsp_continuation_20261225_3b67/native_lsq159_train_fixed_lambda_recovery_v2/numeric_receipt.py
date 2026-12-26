"""Read-only exact LS159 proposal receipts. No solver, provider or adoption API.

The caller supplies administrator-bound immutable records from a trusted loader.
This module checks their content relations; it does not authenticate a service,
create an owner, invoke a kernel, fit parameters, read TEST, or grant an inverse.
"""
from fractions import Fraction as F
import hashlib
import json
import re

DIM, BLOCKS, COUNT = 53, 3, 159
G_BYTES, B_BYTES, INPUT_BYTES, WORK_BYTES, OUTPUT_BYTES = 67416, 1272, 68696, 13144, 1272
MAX_BITS, MAX_JSON_BYTES = 16384, 4 << 20
LOWER = F(1, 131072)
RADIUS = F(708199901541993, 1125899906842624)
RESERVATION = F(1099511627775, 1099511627776)
RIDGE = F(1, 65536)
CONTRACT_SCHEMA = "hepta.lsq159.numeric-receipt-contract.v2"
RESULT_SCHEMA = "hepta.lsq159.numeric-receipt.v2"
FUNCTION = "ldl159_rne"


class ReceiptError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def need(condition, code):
    if not condition:
        raise ReceiptError(code)


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, OverflowError) as exc:
        raise ReceiptError("JSON_DOMAIN") from exc


def identity(raw):
    need(type(raw) is bytes, "IMMUTABLE_BYTES_REQUIRED")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def same(a, b):
    return canonical(a) == canonical(b)


def fields(value, expected, code):
    need(type(value) is dict and set(value) == set(expected), code)


def checksum(value):
    need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None,
         "SHA256_DOMAIN")


def canonical_generation(value):
    """Positive canonical-u64 string used by this numeric role; no conversion of records."""
    return (type(value) is str
            and re.fullmatch("[1-9][0-9]{0,19}", value) is not None
            and int(value) < (1 << 64))


def check_pin(raw, expected, code):
    fields(expected, ("bytes", "sha256"), "PIN_FIELDS")
    need(type(expected["bytes"]) is int and expected["bytes"] >= 0, "PIN_SIZE")
    checksum(expected["sha256"])
    need(same(identity(raw), expected), code)


def loads(raw):
    need(type(raw) is bytes and len(raw) <= MAX_JSON_BYTES, "JSON_EXTENT")
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "DUPLICATE_JSON_FIELD")
            out[key] = value
        return out
    def bad(value):
        raise ReceiptError("NONFINITE_JSON")
    try:
        value = json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)
        canonical(value)  # Also refuses decimal overflow to an infinite float.
        return value
    except ReceiptError:
        raise
    except (ValueError, UnicodeError, TypeError, OverflowError) as exc:
        raise ReceiptError("INVALID_JSON") from exc


def bounded(value):
    need(abs(value.numerator).bit_length() <= MAX_BITS
         and value.denominator.bit_length() <= MAX_BITS, "FRACTION_BIT_CAP")
    return value


def f64_values(raw, size):
    need(type(raw) is bytes and len(raw) == size and size % 8 == 0, "F64_EXTENT")
    values = []
    for offset in range(0, size, 8):
        word = int.from_bytes(raw[offset:offset+8], "little")
        exponent, mantissa = (word >> 52) & 2047, word & ((1 << 52)-1)
        need(exponent != 2047, "NONFINITE_F64")
        if exponent:
            mantissa |= 1 << 52
            power = exponent - 1075
        else:
            power = -1074
        value = F(mantissa << power) if power >= 0 else F(mantissa, 1 << -power)
        values.append(bounded(-value if word >> 63 else value))
    return values


def _hex_bytes(value, size):
    need(type(value) is str and len(value) == 2*size
         and re.fullmatch("[0-9a-f]*", value) is not None, "HEX_EXTENT")
    return bytes.fromhex(value)


def _artifact(value):
    fields(value, ("id", "sha256", "uri"), "ARTIFACT_FIELDS")
    checksum(value["sha256"])
    need(type(value["id"]) is str and value["id"]
         and type(value["uri"]) is str and value["uri"], "ARTIFACT_IDENTITY")


def _copy(value):
    return loads(canonical(value))


def _admit_contract(contract, gram_raw, c_raw):
    expected = {"schema", "origin", "fit_constraints", "gram_manifest", "c",
                "packet", "lambda_hex", "intent", "done", "lease", "kernel", "role"}
    fields(contract, expected, "CONTRACT_FIELDS")
    need(contract["schema"] == CONTRACT_SCHEMA
         and contract["origin"] in ("synthetic_fixture", "recorded_owned_receipt"),
         "CONTRACT_SCHEMA")
    need(type(contract["role"]) is str and re.fullmatch("[A-Za-z0-9_.-]{1,128}", contract["role"]) is not None, "ROLE_DOMAIN")
    constraints = contract["fit_constraints"]
    need(type(constraints) is dict
         and constraints.get("radius") == str(RADIUS)
         and constraints.get("matrix_lower_bound") == str(LOWER)
         and constraints.get("reservation") == str(RESERVATION), "ORIGINAL_CONSTRAINTS")
    check_pin(gram_raw, contract["gram_manifest"], "GRAM_MANIFEST_PIN")
    check_pin(c_raw, contract["c"], "CONSTANT_PIN")
    manifest = loads(gram_raw)
    need(type(manifest) is dict
         and manifest.get("schema") == "hepta.learned-lsq159.shared-quadratic.v1"
         and same(manifest.get("shape"), [3, 53])
         and same(manifest.get("G_shape"), [3, 53, 53])
         and manifest.get("ridge") == str(RIDGE), "GRAM_SCHEMA")
    need(type(manifest.get("binding")) is dict
         and same(manifest["binding"].get("fit_constraints"), constraints),
         "COMPLETE_FIT_CONSTRAINTS")
    fields(manifest.get("files"), ("G.f64le", "b.f64le", "c.f64le"), "GRAM_FILES")
    need(same(manifest["files"]["c.f64le"], contract["c"]), "GRAM_CONSTANT")
    lease = contract["lease"]
    need(type(lease) is dict and {"id", "slot", "generation", "artifact"} <= set(lease),
         "LEASE_FIELDS")
    need(type(lease["id"]) is str and lease["id"]
         and type(lease["slot"]) is str and lease["slot"]
         and canonical_generation(lease["generation"]), "LEASE_DOMAIN")
    _artifact(lease["artifact"])
    kernel = contract["kernel"]
    fields(kernel, ("function", "source_sha256", "image", "metadata_sha256"), "KERNEL_FIELDS")
    need(kernel["function"] == FUNCTION, "KERNEL_FUNCTION")
    checksum(kernel["source_sha256"])
    checksum(kernel["metadata_sha256"])
    fields(kernel["image"], ("bytes", "sha256"), "KERNEL_IMAGE_PIN")
    return manifest


def _problem(packet, c_raw, manifest, contract):
    check_pin(packet, contract["packet"], "PACKET_PIN")
    need(len(packet) == INPUT_BYTES, "PACKET_EXTENT")
    g_raw, b_raw, lambda_raw = packet[:G_BYTES], packet[G_BYTES:G_BYTES+B_BYTES], packet[-8:]
    check_pin(g_raw, manifest["files"]["G.f64le"], "GRAM_MATRIX_PIN")
    check_pin(b_raw, manifest["files"]["b.f64le"], "GRAM_RHS_PIN")
    need(lambda_raw == _hex_bytes(contract["lambda_hex"], 8), "LAMBDA_WORD_IDENTITY")
    g, b = f64_values(g_raw, G_BYTES), f64_values(b_raw, B_BYTES)
    lam, constant = f64_values(lambda_raw, 8)[0], f64_values(c_raw, 8)[0]
    need(lam >= 0, "NEGATIVE_LAMBDA")
    G = [[[g[a*DIM*DIM+i*DIM+j] for j in range(DIM)] for i in range(DIM)]
         for a in range(BLOCKS)]
    for block in G:
        need(all(block[i][j] == block[j][i] for i in range(DIM) for j in range(DIM)),
             "EXACT_GRAM_SYMMETRY")  # Numerical equality accepts either signed zero.
    return G, [b[a*DIM:(a+1)*DIM] for a in range(BLOCKS)], constant, lam


def exact_spd_certificate(G):
    """Same strict original-coordinate criterion as the pinned solve.py."""
    factors, pivots = [], []
    for block in G:
        L = [[F() for _ in range(DIM)] for _ in range(DIM)]
        D = []
        for i in range(DIM):
            pivot = bounded(block[i][i]-LOWER-sum(
                (L[i][k]**2*D[k] for k in range(i)), F()))
            need(pivot > 0, "EXACT_POSITIVE_LDL_PIVOT")
            D.append(pivot)
            L[i][i] = F(1)
            for j in range(i+1, DIM):
                L[j][i] = bounded((block[j][i]-sum(
                    (L[j][k]*L[i][k]*D[k] for k in range(i)), F()))/pivot)
        factors.append({"L_strict_lower": [[str(v) for v in row[:i]]
                                           for i, row in enumerate(L)],
                        "D": [str(v) for v in D]})
        pivots.append(min(D))
    return {"schema": "hepta.f64-quadratic.exact-spd-certificate.v1",
            "lower_eigenvalue_bound": str(LOWER), "blocks": factors,
            "minimum_pivot_by_block": [str(v) for v in pivots],
            "arithmetic": "exact rational values of stored IEEE binary64 words",
            "claimed_matrix": "G minus lower_eigenvalue_bound times identity"}


def exact_solution_certificate(G, b, constant, delta, lam):
    norm2 = bounded(sum((v*v for row in delta for v in row), F()))
    base = {"radius": str(RADIUS), "actual_norm_squared": str(norm2),
            "common_lambda": str(lam), "matrix_lower_bound": str(LOWER),
            "reservation": str(RESERVATION),
            "reservation_is_search_work_radius_only": True}
    if norm2 > RADIUS**2:
        return {"status": "NUMERICAL_INADMISSIBLE", "reason": "EXACT_BALL",
                "certificate": {**base, "exact_feasible": False},
                "residual": None}
    residual, residual2, objective = [], F(), constant
    for a in range(BLOCKS):
        for i in range(DIM):
            gd = sum((G[a][i][j]*delta[a][j] for j in range(DIM)), F())
            value = bounded(gd + lam*delta[a][i]-b[a][i])
            residual.append(value)
            residual2 = bounded(residual2+value*value)
            objective -= 2*b[a][i]*delta[a][i]
            objective += delta[a][i]*gd
    objective = bounded(objective)
    gap = bounded(lam*(RADIUS**2-norm2)+residual2/(LOWER+lam))
    need(gap >= 0, "NONNEGATIVE_GAP")
    return {
        "status": "NUMERIC_CERTIFIED_PROPOSAL", "reason": None,
        "certificate": {**base, "exact_feasible": True,
            "exact_residual_squared": str(residual2),
            "objective_on_f64_compiled_matrix": str(objective),
            "certified_suboptimality_upper": str(gap),
            "bound_scope": "full declared 159-coordinate ball for the sealed compiled quadratic only",
            "no_end_to_end_quality_claim": True},
        "residual": [str(v) for v in residual],
    }


def _base_result(contract):
    return {"schema": RESULT_SCHEMA, "status": "NOT_EVALUATED", "decision": None,
            "quality_evaluated": False, "adoption_authority": None,
            "production_eligible": False, "epsilon_gap_gate": None,
            "training_steps": 0, "new_native_invocations": 0,
            "new_model_calls": 0, "new_teacher_queries": 0, "TEST_reads": 0,
            "scope": "content-bound fixed-lambda numeric proposal; no task-value inference",
            "external_loader_and_administrator_authority_required": True,
            "service_authentication_performed_here": False,
            "kernel_source_to_image_relation_proved_here": False,
            "buffer_aliasing_proved_here": False,
            "origin": contract.get("origin") if type(contract) is dict else None}


def _read_artifact(reader, reference, kind, snapshots):
    _artifact(reference)
    raw, metadata = reader.get(reference, kind=kind)
    need(type(raw) is bytes and identity(raw)["sha256"] == reference["sha256"],
         "STORED_ARTIFACT_BYTES")
    saved = _copy(metadata)
    snapshots.append((_copy(reference), kind, raw, saved))
    return raw, saved


def _capture(contract, intent_raw, done_raw, reader, snapshots):
    check_pin(intent_raw, contract["intent"], "ORIGINAL_INTENT_PIN")
    check_pin(done_raw, contract["done"], "ORIGINAL_DONE_PIN")
    intent, done = loads(intent_raw), loads(done_raw)
    fields(intent, ("request_id", "session_id", "plan_sha256", "params"), "INTENT_FIELDS")
    for name in ("request_id", "session_id"):
        value = intent[name]
        need(type(value) is str and re.fullmatch("[A-Za-z0-9_.-]{1,128}", value) is not None,
             "ORIGINAL_REQUEST_ID")
    checksum(intent["plan_sha256"])
    params = intent["params"]
    fields(params, ("role", "function", "arguments"), "CALL_FIELDS")
    need(params["role"] == contract["role"] and params["function"] == FUNCTION, "CALL_ROLE_FUNCTION")
    arguments = params["arguments"]
    need(type(arguments) is list and len(arguments) == 3, "CALL_ARGUMENTS")
    initial = []
    for item, size in zip(arguments, (INPUT_BYTES, WORK_BYTES, OUTPUT_BYTES)):
        fields(item, ("bytes_hex",), "CALL_BUFFER_ARGUMENT")
        initial.append(_hex_bytes(item["bytes_hex"], size))
    check_pin(initial[0], contract["packet"], "ACTUAL_CALL_INPUT")
    fields(done, ("request_sha256", "result"), "DONE_FIELDS")
    need(done["request_sha256"] == digest(intent), "ORIGINAL_DONE_REQUEST")
    response, lease = done["result"], contract["lease"]
    need(type(response) is dict and response.get("termination_confirmed") is True,
         "NATIVE_TERMINATION_UNKNOWN")
    need(response.get("status") == "returned", "NATIVE_TERMINATION_UNKNOWN")
    need(same(response.get("artifact"), lease["artifact"])
         and canonical_generation(response.get("generation"))
         and response["generation"] == lease["generation"], "NATIVE_LEASE_IDENTITY")
    values = response.get("values")
    need(type(values) is list and len(values) == 1 and type(values[0]) is int
         and 0 <= values[0] <= 7, "NATIVE_STATUS_SCHEMA")
    image, image_metadata = _read_artifact(reader, lease["artifact"], "native", snapshots)
    check_pin(image, contract["kernel"]["image"], "KERNEL_IMAGE")
    need(digest(image_metadata) == contract["kernel"]["metadata_sha256"]
         and type(image_metadata) is dict and image_metadata.get("output_kind") == "shared"
         and type(image_metadata.get("signatures")) is dict
         and FUNCTION in image_metadata["signatures"], "KERNEL_METADATA")
    buffers = response.get("buffers")
    need(type(buffers) is list and len(buffers) == 3, "CAPTURED_BUFFER_COUNT")
    actual = {}
    for item in buffers:
        fields(item, ("argument", "kind", "byte_length", "sha256", "artifact"), "BUFFER_FIELDS")
        argument = item["argument"]
        need(type(argument) is int and argument in (0, 1, 2)
             and argument not in actual, "CAPTURED_ARGUMENT")
        raw, metadata = _read_artifact(reader, item["artifact"], "invocation-buffer", snapshots)
        size = (INPUT_BYTES, WORK_BYTES, OUTPUT_BYTES)[argument]
        need(item["kind"] == ("readbuf" if argument == 0 else "mutbuf")
             and type(item["byte_length"]) is int and len(raw) == item["byte_length"] == size
             and item["sha256"] == identity(raw)["sha256"]
             and same(metadata, {"lease": lease["id"], "generation": lease["generation"],
                     "artifact": lease["artifact"], "function": FUNCTION,
                     "argument": argument, "termination_confirmed": True}),
             "CAPTURED_BUFFER_PROVENANCE")
        actual[argument] = raw
    need(actual[0] == initial[0], "ACTUAL_INPUT_CHANGED")
    if values[0] != 0:
        need(actual[2] == initial[2], "REFUSAL_OUTPUT_CHANGED")
    return {
        "packet": actual[0], "candidate": actual[2], "numeric_status": values[0],
        "binding": {"intent": identity(intent_raw), "done": identity(done_raw),
                    "request_sha256": digest(intent), "lease": _copy(lease),
                    "kernel_image": identity(image), "kernel_metadata_sha256": digest(image_metadata),
                    "input": identity(actual[0]), "workspace": identity(actual[1]),
                    "output": identity(actual[2]),
                    "kernel_source_sha256_declared": contract["kernel"]["source_sha256"]},
    }


def _after(reader, snapshots):
    for reference, kind, before, metadata in snapshots:
        current, current_metadata = reader.get(reference, kind=kind)
        need(type(current) is bytes and current == before
             and same(current_metadata, metadata), "RECORDED_ARTIFACT_CHANGED")


def review_numeric_receipt(contract, gram_raw, c_raw, intent_raw, done_raw, reader):
    """Read-only; reader exposes get(reference, *, kind) and no mutation is used.

    Expected pins and the original lease must be supplied by the trusted
    administrator/record loader. Synthetic fixtures do not establish actual
    owned execution. The result never carries quality or adoption authority.
    """
    result, snapshots = _base_result(contract), []
    try:
        contract = _copy(contract)
        result["contract_sha256"] = digest(contract)
        manifest = _admit_contract(contract, gram_raw, c_raw)
        captured = _capture(contract, intent_raw, done_raw, reader, snapshots)
        result["record_binding"] = captured["binding"]
        result["numeric_status"] = captured["numeric_status"]
        if captured["numeric_status"] != 0:
            result.update(status="NUMERIC_REFUSED", reason="COMPLETED_KERNEL_REFUSAL",
                          output_unchanged_on_completed_refusal=True)
        else:
            G, b, constant, lam = _problem(captured["packet"], c_raw, manifest, contract)
            flat = f64_values(captured["candidate"], OUTPUT_BYTES)
            delta = [flat[a*DIM:(a+1)*DIM] for a in range(BLOCKS)]
            spd = exact_spd_certificate(G)
            result["SPD_certificate"] = spd
            result.update(exact_solution_certificate(G, b, constant, delta, lam))
            result["parameter_semantics"] = "stored residual delta[3,53]; no addition to a parent theta"
            result["candidate"] = identity(captured["candidate"])
            result["fit_constraints_sha256"] = digest(contract["fit_constraints"])
    except ReceiptError as error:
        result.update(status="UNKNOWN" if error.code in (
            "NATIVE_TERMINATION_UNKNOWN", "ACTUAL_INPUT_CHANGED", "REFUSAL_OUTPUT_CHANGED"
        ) else "NOT_EVALUATED", reason=error.code)
    except Exception as error:
        result.update(status="NOT_EVALUATED", reason="CHECKER_EXCEPTION",
                      error_type=type(error).__name__)
    if snapshots:
        try:
            _after(reader, snapshots)
            result["recorded_artifacts_after_equal"] = True
        except Exception as error:
            result["prior_status"] = result["status"]
            result["prior_reason"] = result.get("reason")
            result.update(status="UNKNOWN", reason="RECORDED_ARTIFACT_CHANGED",
                          recorded_artifacts_after_equal=False, after_error_type=type(error).__name__)
    else:
        result["recorded_artifacts_after_equal"] = None
    need(result["decision"] is None and result["adoption_authority"] is None
         and result["quality_evaluated"] is False, "NO_AUTHORITY_INVARIANT")
    return result
