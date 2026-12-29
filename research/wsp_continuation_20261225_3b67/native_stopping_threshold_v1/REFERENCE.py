"""Exact direct-inverse oracle; no native bisection, filesystem work, or work on import."""
import hashlib
import threshold_inverse as direct

FUNCTION = "first_stopping_threshold_rn64"
INPUT_BYTES = 40
OUTPUT_BYTES = 16
SIGN = 1 << 63
MAGNITUDE = SIGN - 1
ONE = 0x3ff0000000000000


def arguments(case):
    if type(case) is not dict or case.get("function") != FUNCTION:
        raise ValueError("registered stopping-threshold entry required")
    entries = case.get("arguments")
    if type(entries) is not list or len(entries) != 2:
        raise ValueError("two separately owned borrowed buffers required")
    result = []
    for entry in entries:
        if type(entry) is not dict or set(entry) != {"bytes_hex"}:
            raise ValueError("exact byte descriptor required")
        spelling = entry["bytes_hex"]
        if type(spelling) is not str:
            raise ValueError("hex text required")
        raw = bytes.fromhex(spelling)
        if raw.hex() != spelling:
            raise ValueError("canonical lowercase byte spelling")
        result.append(raw)
    return tuple(result)


def path_query_count(first, last):
    """Integer decision-tree depth after an already known exact threshold.

    The interval is represented by cardinality/relative rank, independently of
    native absolute lo/hi arithmetic. No floating-point predicate is evaluated.
    This verifies accounting, not a second independent threshold theorem.
    """
    if type(first) is not int or type(last) is not int or not 0 <= first <= last < (1 << 63):
        raise ValueError("bounded canonical threshold words required")
    size, rank, count = last + 1, first, 1  # endpoint query is always performed
    while size > 1:
        left_size = (size + 1) // 2
        if rank < left_size:
            size = left_size
        else:
            rank -= left_size
            size -= left_size
        count += 1
    if rank != 0 or not 1 <= count <= 64:
        raise ArithmeticError("word-order depth invariant")
    return count


def expected(case):
    raw, output = arguments(case)
    status, oracle = 0, None
    if (len(raw), len(output)) != (INPUT_BYTES, OUTPUT_BYTES):
        status = 3
    else:
        u, bias, terminal, strict, exponent = [
            int.from_bytes(raw[i:i + 8], "little") for i in range(0, INPUT_BYTES, 8)]
        words = (u, bias, terminal)
        if any(((word >> 52) & 2047) == 2047 for word in words):
            status = 1
        elif strict > 1 or exponent > 1020:
            status = 4
        else:
            Aword = (exponent + 1023) << 52
            Tmag = terminal & MAGNITUDE
            if ((u & MAGNITUDE) > Aword or (bias & MAGNITUDE) > Aword
                    or Tmag > ONE or (terminal & SIGN and Tmag != 0)):
                status = 4
            else:
                inverse = direct.single_threshold(u, bias, terminal, bool(strict), exponent)
                first, last = inverse["threshold_word"], inverse["last_parameter_word"]
                hand = case.get("hand_threshold_word")
                if type(hand) is not int or first != hand:
                    raise AssertionError("direct inverse disagrees with frozen hand threshold")
                count = path_query_count(first, last)
                output = first.to_bytes(8, "little") + count.to_bytes(8, "little")
                oracle = {
                    "direct_inverse_threshold_hex": f"{first:016x}",
                    "hand_threshold_hex": f"{hand:016x}",
                    "last_parameter_hex": f"{last:016x}",
                    "native_predicate_queries_expected": count,
                    "independent_inverse_verification_predicates": inverse["verification_predicates"],
                    "independent_inverse_verification_rn_additions": inverse["verification_rn_additions"],
                    "independent_inverse_fraction_conversions": inverse["rn_fraction_conversions"],
                    "oracle_floating_point_search_queries": 0,
                    "integer_rank_path_is_accounting_only": True,
                }
    if status != case.get("contract_expected_status"):
        raise AssertionError("oracle status disagrees with frozen case contract")
    return {"status": status, "output_hex": output.hex(), "oracle": oracle}


def observation(case, result):
    raw, initial_output = arguments(case)
    if type(result) is not dict or set(result) != {"status", "output_hex", "oracle"}:
        raise ValueError("complete independent result required")
    if type(result["status"]) is not int or result["status"] not in (0, 1, 3, 4):
        raise ValueError("internal failure is not a valid-domain expected outcome")
    if type(result["output_hex"]) is not str:
        raise ValueError("complete output bytes required")
    output = bytes.fromhex(result["output_hex"])
    if output.hex() != result["output_hex"] or len(output) != len(initial_output):
        raise ValueError("output encoding or extent changed")
    if result["status"] and output != initial_output:
        raise ValueError("refusal must preserve the full output sentinel")
    def record(index, kind, data):
        return {"argument": index, "kind": kind, "byte_length": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
    return {"status": "returned", "values": [result["status"]],
            "buffers": [record(0, "readbuf", raw), record(1, "mutbuf", output)]}
