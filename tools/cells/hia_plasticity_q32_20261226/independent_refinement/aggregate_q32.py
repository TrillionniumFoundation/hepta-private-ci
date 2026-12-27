"""Bind the four proved partitions to one frozen model and prove their coverage."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import z3

SOURCES = {
    "model_x64.py": "6944922a449bb9bc2409638118896b7b1613c0c0b1f6e75dae0cd78f24345701",
    "binding.py": "d5f83e118be4f8b2c548afe7f8a32f60c8922b12a5c73f21f4acb0af5fd6aff8",
    "core_model.py": "5a11f1d666fd9a552bea88fbab2970a858f60a8e37237eceba682c9cdceb73fc",
    "qualify.py": "ad95961062a40fecfbaa6ed259a16ebde5bdb8c59e4d3a8ac806261881ecd2d9",
    "prepare_partition.py": "2adf85cfac77991a99f5419fc414907ebae6450c259afab979f7fb6f85a8fa80",
    "solve_query.py": "55a7c9ac19bd4efc3e16263810fb1e89c04215a412ff8118178412c87ece391f",
    "abstract_products_v2.py": "67b489196a8281e1115b24d7941b2507b4de3594184aaa54ab9928f7d3ae8f48",
    "program.so": "89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099",
    "native/program.core.json": "735b77d8b9fb143c9866c34520674eedab8b6e2f6fd17bc23ad8c9f4f77d976b",
}
FRONT = ["caller_contract_nonvacuous", "native_memory_and_arithmetic_faults",
         "sysv_stack_alignment_and_preservation", "all_inputs_reach_terminal_outcome"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text())


def aggregate(root, output):
    verify(z3.get_version_string() == "4.15.4", "solver identity")
    for name, expected in SOURCES.items():
        verify(sha(root / name) == expected, "source identity: " + name)
    partitions, contract, binding = [], None, None
    for sign in ("00", "01", "10", "11"):
        folder = root / "partitions_v3" / sign
        prepared = read(folder / "PREPARED.json")
        verify(prepared["preparation_complete"] and prepared["front_four_passed"], "preparation incomplete")
        verify(prepared["preparation_source_sha256"] == SOURCES["prepare_partition.py"], "preparation source")
        verify(prepared["input_partition"] == {"fixed_sign_bits": sign, "remaining_input_bits": 126}, "partition identity")
        verify(prepared["binding"]["image_sha256"] == SOURCES["program.so"], "bound image identity")
        for name, expected in prepared["reviewed_sources"].items():
            verify(SOURCES[name] == expected, "preparation model differs")
        if contract is None:
            contract, binding = prepared["external_contract"], prepared["binding"]
        verify(contract == prepared["external_contract"] and binding == prepared["binding"], "different caller or binding")
        verify([r["query"] for r in prepared["front_obligations"]] == [x + ".smt2" for x in FRONT], "front inventory")
        for row in prepared["front_obligations"] + prepared["sign_lemmas"]:
            verify(row["result"] == row["expected"], "unproved front or sign obligation")
            verify(sha(folder / row["query"]) == row["query_sha256"], "raw front query differs")
        verify(len(prepared["sign_lemmas"]) == 2, "sign lemma count")
        query_sha = prepared["proved_sign_pruning"]["query_sha256"]
        verify(sha(folder / "sign_pruned.smt2") == query_sha, "pruned formula differs")
        row = {"fixed_sign_bits": sign, "remaining_input_bits": 126, "front_four_passed": True,
               "sign_lemmas_passed": True, "prepared_sha256": sha(folder / "PREPARED.json"),
               "refinement_query_sha256": query_sha}
        if sign in ("00", "11"):
            result_file = folder / "sign_pruned_default_30s.json"
            proof = read(result_file)
            verify(proof["runner_sha256"] == SOURCES["solve_query.py"], "direct runner differs")
            verify(proof["result"] == "unsat" and proof["passed"] is True, "direct refinement not established")
            verify(proof["query_sha256"] == query_sha, "direct proof binds wrong query")
            row.update(method="direct stronger violation-only formula", final_query_seconds=proof["seconds"])
        else:
            proof_dir = root / "limb_abstraction_v2" / sign
            result_file = proof_dir / "RESULT.json"
            proof = read(result_file)
            verify(proof["source_sha256"] == SOURCES["abstract_products_v2.py"], "abstraction source differs")
            verify(proof["input_query_sha256"] == query_sha and proof["signs"] == sign, "abstraction input differs")
            verify(proof["refinement_passed"] is True and proof["abstract_result"] == "unsat", "abstract theorem unproved")
            names = [r["name"] for r in proof["checks"]]
            verify(all(n in names for n in ["canonicalization", "unrestricted_32x32_width_lift", "rewrite_congruence", "stronger_abstract_refinement"]), "required lemma absent")
            for check in proof["checks"]:
                verify(check["result"] == "unsat" and check["passed"] is True, "unproved rewrite")
                verify(sha(proof_dir / (check["name"] + ".smt2")) == check["query_sha256"], "raw abstract query differs")
                verify(read(proof_dir / (check["name"] + ".json")) == check, "per-query record differs")
            verify(proof["abstract_variables"] == ["arbitrary_limb_product_" + str(i) for i in range(4)], "unexpected abstract variable set")
            row.update(method="proved limb rewrites and stronger universal product abstraction",
                       final_query_seconds=proof["checks"][-1]["seconds"], required_checks=len(proof["checks"]))
        row.update(result_record=str(result_file.relative_to(root)), result_sha256=sha(result_file), refinement_passed=True)
        partitions.append(row)

    a, b = z3.BitVecs("arbitrary_abi_word0 arbitrary_abi_word1", 64)
    cases = [z3.And(z3.Extract(63, 63, a) == i, z3.Extract(63, 63, b) == j) for i in range(2) for j in range(2)]
    bad = z3.Or(z3.Not(z3.Or(*cases)), *[z3.And(cases[i], cases[j]) for i in range(4) for j in range(i + 1, 4)],
                a != z3.Concat(z3.Extract(63, 63, a), z3.Extract(62, 0, a)),
                b != z3.Concat(z3.Extract(63, 63, b), z3.Extract(62, 0, b)))
    solver = z3.Solver()
    solver.add(bad)
    query = solver.to_smt2().encode()
    (output / "partition_exhaustiveness.smt2").write_bytes(query)
    solver.set(timeout=1000)
    started = time.perf_counter()
    result = str(solver.check())
    coverage = {"result": result, "seconds": time.perf_counter() - started,
                "query_sha256": hashlib.sha256(query).hexdigest(), "timeout_ms": 1000,
                "claim": "disjoint exhaustive sign cases and exact MSB/low63 reconstruction for two unrestricted 64-bit words"}
    verify(result == "unsat", "partition coverage not established")
    return {"schema": "hepta.q32.frozen-elf.all-input-refinement.v4", "export": "q32_mul",
            "q32_export_128bit_return_or_abort_refinement": True, "all_four_partitions_passed": True,
            "input_words": 2, "input_bits": 128, "partitions": partitions, "partition_coverage": coverage,
            "binding": binding, "source_sha256": SOURCES, "external_contract": contract,
            "aggregate_source_sha256": sha(Path(__file__)), "solver_version": z3.get_version_string(),
            "whole_elf_all_exports_qualified": False, "plasticity_delta_384bit_refinement": False,
            "execution_authorized": False, "checker_soundness_formally_proved": False,
            "retained_failures": ["Original v2 monolithic queries timed out; missing old RAM runs are not evidence.",
                                  "Sign-pruned 01 and 10 direct 30-second queries returned unknown(timeout).",
                                  "Limb abstraction v1 canonicalization returned unknown(timeout).",
                                  "Unrestricted product abstraction on 00 and 11 returned SAT; these stronger formulas are not used to establish those partitions."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    result = aggregate(Path(__file__).resolve().parent, args.out)
    (args.out / "ALL_INPUT_Q32_RESULT.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ["q32_export_128bit_return_or_abort_refinement", "all_four_partitions_passed", "plasticity_delta_384bit_refinement", "partition_coverage"]}), flush=True)


if __name__ == "__main__":
    main()
