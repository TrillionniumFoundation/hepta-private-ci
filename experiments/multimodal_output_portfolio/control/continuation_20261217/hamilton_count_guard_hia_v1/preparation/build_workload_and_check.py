"""Independent integer checks; no HIA, Rust, AST, Hamilton or model execution."""
import hashlib
import itertools
import json
import pathlib
import re
from count_guard_reference import U32_MAX, count_guard_reference as oracle
from count_guard_reference import count_guard_word_model as words

ROOT = pathlib.Path(__file__).resolve().parent
CHECKS = []


def check(name, condition, detail=None):
    if not condition:
        raise AssertionError(name)
    CHECKS.append({"name": name, "passed": True, "detail": detail})


def save(name, value):
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with (ROOT / name).open("xb") as handle:
        handle.write(data)
    return {"name": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob_sha1": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}


def perms(values):
    return sorted(set(itertools.permutations(values)))


def source_accounting():
    source = (ROOT / "count_guard.hia").read_text()
    lines = source.splitlines()
    sig = "a:u32,b:u32,c:u32,d:u32,e:u32"
    check("header", lines[0] == "hia-asm.v1 hepta.hia.program.v6 hamilton_count_guard_v1")
    check("export_signature_entry", lines[1:4] == ["exports(count_guard)",
          "fn count_guard(" + sig + ") -> (u32) effects() entry(entry)", "block entry(" + sig + ")"])
    check("ret_end", lines[-2:] == ["  ret(result)", "end"])
    pattern = re.compile(r"  ([A-Za-z][A-Za-z0-9_]*):(u32|bool) = ([a-z.]+)\(([^()]*)\)(?: (\{.*\}))?")
    known = {x: "u32" for x in "abcde"}
    counts, constants = {}, {}
    for line in lines[4:-2]:
        match = pattern.fullmatch(line)
        check("lexical_" + str(len(known)), match is not None)
        name, result, op, raw_args, raw_attrs = match.groups()
        args = raw_args.split(",") if raw_args else []
        attrs = json.loads(raw_attrs) if raw_attrs else {}
        check("SSA_" + name, name not in known and all(x in known for x in args))
        types = [known[x] for x in args]
        if op == "const":
            okay = not args and result == "u32" and set(attrs) == {"value"} and type(attrs["value"]) is int and 0 <= attrs["value"] <= U32_MAX
            constants[name] = attrs.get("value")
        elif op == "int.add.wrap":
            okay = not attrs and types == ["u32", "u32"] and result == "u32"
        elif op in ("compare.lt", "compare.eq"):
            okay = not attrs and types == ["u32", "u32"] and result == "bool"
        elif op == "bool.and":
            okay = not attrs and types == ["bool", "bool"] and result == "bool"
        elif op == "select":
            okay = not attrs and types == ["bool", "u32", "u32"] and result == "u32"
        else:
            okay = False
        check("observed_signature_" + name, okay)
        known[name] = result
        counts[op] = counts.get(op, 0) + 1
    check("constants", constants == {"k_zero": 0, "k_one": 1, "k_eleven": 11, "k_sixteen": 16, "k_twenty_three": 23})
    check("op_counts", counts == {"const": 5, "compare.lt": 18, "bool.and": 11, "int.add.wrap": 6, "compare.eq": 1, "select": 12})
    check("shape_caps", sum(counts.values()) == 53 and len(known) == 58 and sum(x.startswith("fn ") for x in lines) == 1 and sum(x.startswith("block ") for x in lines) == 1)
    return {"operations": 53, "ret_terminators": 1, "blocks": 1, "functions": 1,
            "abi_input_words": 5, "result": "u32", "op_counts": counts,
            "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
            "lexical_only_not_HIA_admission": True}


def workload(tables):
    rows = {}
    def add(row, tag):
        rows.setdefault(tuple(row), set()).add(tag)
    a, b = perms((10, 2, 2, 1, 1)), perms((9, 4, 1, 1, 1))
    for tag, family in (("vertex_A", a), ("vertex_B", b)):
        for row in family:
            add(row, tag)
    excluded = []
    for shape in ((10, 3, 1, 1, 1), (11, 2, 1, 1, 1), (12, 1, 1, 1, 1)):
        for row in perms(shape):
            excluded.append(row)
            add(row, "excluded_positive_D16")
    interior = [r for r in tables if oracle(*r) and r not in set(a + b)]
    for index in range(128):
        add(interior[index * (len(interior) - 1) // 127], "spread_P_representative")
    for position in range(5):
        for value in (0, 1, 10, 11, 15, 16, 17, 2147483647, 2147483648, 4294967294, U32_MAX):
            row = [4, 3, 3, 3, 3]
            row[position] = value
            add(row, "single_position_u32_boundary")
    for value in (0, 1, 2, 3, 4, 5, 10, 11, 2147483648, U32_MAX):
        add((value,) * 5, "all_equal")
    for shape in ((U32_MAX, 1, 1, 1, 14), (U32_MAX, 17, 0, 0, 0),
                  (2147483648, 2147483648, 1, 1, 14)):
        for row in perms(shape):
            add(row, "modulo_sum_16_outside_range")
    for shape in ((4, 4, 4, 3, 1), (5, 5, 2, 2, 2)):
        for row in perms(shape):
            add(row, "repeated_maximum")
    for shape in ((9, 3, 1, 1, 1), (10, 3, 2, 1, 1)):
        for row in perms(shape):
            add(row, "individual_range_valid_wrong_sum")
    check("mandatory_within_512", len(rows) <= 512, len(rows))
    for row in tables:
        if len(rows) == 512:
            break
        if row not in rows:
            add(row, "extra_positive_D16_representative")
    check("512_unique", len(rows) == 512)
    check("all_50_vertices", len(set(a + b)) == 50 and set(a + b) <= set(rows))
    check("all_45_exclusions", len(set(excluded)) == 45 and set(excluded) <= set(rows))
    cases, mapping, categories, positives = [], [], {}, 0
    for index, (row, tags) in enumerate(rows.items()):
        expected = oracle(*row)
        check("integer_word_equivalence_case_" + str(index), words(*row) == expected)
        check("arity_u32_expected_case_" + str(index), len(row) == 5
              and all(type(x) is int and 0 <= x <= U32_MAX for x in row)
              and type(expected) is int and expected in (0, 1))
        positives += expected
        for tag in tags:
            categories[tag] = categories.get(tag, 0) + 1
        cases.append({"function": "count_guard", "arguments": list(row),
                      "expected": {"status": "returned", "values": [expected]}})
        mapping.append({"case_index": index, "arguments": list(row),
                        "expected_u32": expected, "categories": sorted(tags)})
    w = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
         "warmup_iterations": 0, "repetitions": 1}
    return w, {"schema": "hepta.hamilton-count-guard.workload-map.v1",
               "cases": mapping, "expected_one": positives,
               "expected_zero": 512 - positives, "category_counts_nonexclusive": categories}


def grid(name, values):
    digest, count, accepted = hashlib.sha256(), 0, 0
    for row in itertools.product(values, repeat=5):
        result = oracle(*row)
        if words(*row) != result:
            raise AssertionError((name, row, result))
        digest.update((",".join(map(str, row)) + ":" + str(result) + "\n").encode())
        count += 1
        accepted += result
    detail = {"vectors": count, "accepted": accepted, "rejected": count - accepted,
              "stream_sha256": digest.hexdigest()}
    check(name, True, detail)
    return detail


def main():
    source = source_accounting()
    tables = sorted(prefix + (16 - sum(prefix),)
                    for prefix in itertools.product(range(1, 13), repeat=4)
                    if 1 <= 16 - sum(prefix) <= 12)
    check("positive_D16_count", len(tables) == 1365)
    check("positive_D16_exact_P_count", sum(oracle(*row) for row in tables) == 1320)
    check("all_positive_D16_word_model", all(words(*row) == oracle(*row) for row in tables))
    w, mapping = workload(tables)
    small = grid("small_complete_grid_0_through_11", range(12))
    edge = grid("u32_extreme_cartesian_grid", (0, 1, 2, 10, 11, 2147483647,
                                            2147483648, 4294967294, U32_MAX))
    check("grid_member_counts", small["accepted"] == 1320 and edge["accepted"] == 30)
    for row in ((True, 3, 3, 3, 6), (-1, 3, 3, 3, 8), (4294967296, 3, 3, 3, 6)):
        for ref in (oracle, words):
            rejected = False
            try:
                ref(*row)
            except ValueError:
                rejected = True
            check("outside_u32_transport_" + str(row) + "_" + ref.__name__, rejected)
    outputs = [save("WORKLOAD_512.json", w), save("WORKLOAD_CASE_MAP.json", mapping)]
    result = {"schema": "hepta.hamilton-count-guard.integer-preparation-checks.v1",
              "passed": True, "check_records": len(CHECKS), "checks": CHECKS,
              "source_accounting": source, "workload_cases": 512,
              "workload_expected_one": mapping["expected_one"],
              "workload_expected_zero": mapping["expected_zero"],
              "integer_grid_vectors": small["vectors"] + edge["vectors"],
              "positive_D16_total": 1365, "P_integer_members": 1320,
              "full_u32_power5_exhaustion_claimed": False,
              "pure_integer_reference_execution_only": True,
              "HIA_admission_VM_native_refinement_evaluation": None,
              "Rust_compiled_or_executed": False,
              "model_Hamilton_DP_solver_exp_log_H_process_CI_ref": False,
              "outputs": outputs}
    result_id = save("STATIC_CHECKS.json", result)
    print(json.dumps({"passed": True, "check_records": len(CHECKS),
                      "integer_grid_vectors": result["integer_grid_vectors"],
                      "workload_one": mapping["expected_one"],
                      "workload_zero": mapping["expected_zero"],
                      "categories": mapping["category_counts_nonexclusive"],
                      "outputs": outputs + [result_id]}))


if __name__ == "__main__":
    main()
