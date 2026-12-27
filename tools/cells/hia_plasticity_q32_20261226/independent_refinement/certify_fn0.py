"""Check retained proof provenance for the internal pointer-ABI lemma."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import z3
from prepare_fn0 import PINNED

EXTRA = {
    "prepare_fn0.py": "8376a13d8992e8c417493f721610d7e17f226ad11ec588aa4c705363fa09da4b",
    "solve_query.py": "55a7c9ac19bd4efc3e16263810fb1e89c04215a412ff8118178412c87ece391f",
    "abstract_products_v3.py": "aab13fdcbd2bd1dfd96efe7d054bbd85ffc2f082515ad52084e9cd6685328830",
}
FRONT = ["internal_caller_contract_nonvacuous", "internal_memory_and_arithmetic_faults",
         "internal_sysv_alignment_and_callee_saved", "internal_all_inputs_terminal",
         "write_frame_private_stack_or_output_only", "caller_inputs_return_address_external_memory_preserved"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def certify(root, output):
    require(z3.get_version_string() == "4.15.4", "solver identity")
    for name, expected in {**PINNED, **EXTRA}.items():
        require(sha(root / name) == expected, "source identity: " + name)
    partitions, contract, max_private = [], None, 0
    for sign in ("00", "01", "10", "11"):
        folder = root / "internal_fn0_v1" / sign
        prepared = read(folder / "PREPARED.json")
        require(prepared["source_sha256"] == EXTRA["prepare_fn0.py"] and prepared["sources"] == PINNED, "lemma model identity")
        require(prepared["front_six_passed"] and prepared["preparation_complete"], "lemma preparation incomplete")
        require(prepared["input_partition"] == {"fixed_sign_bits": sign, "remaining_input_bits": 126}, "input partition differs")
        require(prepared["binding"]["image_sha256"] == PINNED["program.so"], "different image")
        require(prepared["binding"]["proof_entry_text_offset"] == 0 and not prepared["binding"]["public_wrapper_used_as_callee_lemma"], "not the internal function")
        require(prepared["borrowed_buffers"] == {"input_pointer_rsp_offset": 48, "input_words": 2, "output_pointer_rsp_offset": 40, "output_words": 1}, "different pointer ABI")
        if contract is None:
            contract = prepared["external_contract"]
        require(contract == prepared["external_contract"], "different caller contracts")
        require([r["query"] for r in prepared["front_obligations"]] == [n + ".smt2" for n in FRONT], "missing frame/ABI obligation")
        for row in prepared["front_obligations"] + prepared["sign_lemmas"]:
            require(row["result"] == row["expected"], "unproved lemma obligation")
            require(sha(folder / row["query"]) == row["query_sha256"], "changed lemma query")
        require(len(prepared["sign_lemmas"]) == 2, "sign lemma count")
        depth = prepared["model_counts"]["maximum_private_stack_bytes"]
        require(0 < depth <= 4096, "callee private-stack budget")
        max_private = max(max_private, depth)
        for access in prepared["write_inventory"]:
            offset, size = access["stack_offset"], access["bytes"]
            require(offset is not None and ((-depth <= offset and offset + size <= 0) or (offset == 40 and size == 8)), "write outside callee frame/output")
        query_sha = prepared["proved_sign_pruning"]["query_sha256"]
        require(sha(folder / "sign_pruned.smt2") == query_sha, "changed numerical query")
        if sign in ("00", "11"):
            proof_file = folder / "refinement_direct_30s.json"
            proof = read(proof_file)
            require(proof["runner_sha256"] == EXTRA["solve_query.py"], "direct proof runner")
            require(proof["result"] == "unsat" and proof["passed"] and proof["query_sha256"] == query_sha, "numerical lemma not established")
            method = "direct violation-only UNSAT"
        else:
            proof_file = folder / "product_proof/RESULT.json"
            proof = read(proof_file)
            require(proof["source_sha256"] == EXTRA["abstract_products_v3.py"], "abstract proof source")
            require(proof["refinement_passed"] and proof["input_query_sha256"] == query_sha and proof["signs"] == sign, "abstract numerical lemma incomplete")
            names = [c["name"] for c in proof["checks"]]
            require(all(n in names for n in ["canonicalization", "unrestricted_32x32_width_lift", "rewrite_congruence", "stronger_abstract_refinement"]), "abstract theorem absent")
            for check in proof["checks"]:
                require(check["result"] == "unsat" and check["passed"], "unproved abstract lemma")
                require(sha(proof_file.parent / (check["name"] + ".smt2")) == check["query_sha256"], "changed abstract query")
                require(read(proof_file.parent / (check["name"] + ".json")) == check, "inconsistent abstract receipt")
            method = "proved product abstraction UNSAT"
        partitions.append({"signs": sign, "front_six_passed": True, "numerical_refinement_passed": True,
                           "prepared_sha256": sha(folder / "PREPARED.json"), "proof_path": str(proof_file.relative_to(root)),
                           "proof_sha256": sha(proof_file), "method": method, "maximum_private_stack_bytes": depth})
    a, b = z3.BitVecs("fn0_arbitrary_word0 fn0_arbitrary_word1", 64)
    cases = [z3.And(z3.Extract(63, 63, a) == i, z3.Extract(63, 63, b) == j) for i in range(2) for j in range(2)]
    violation = z3.Or(z3.Not(z3.Or(*cases)), *[z3.And(cases[i], cases[j]) for i in range(4) for j in range(i + 1, 4)],
                      a != z3.Concat(z3.Extract(63, 63, a), z3.Extract(62, 0, a)),
                      b != z3.Concat(z3.Extract(63, 63, b), z3.Extract(62, 0, b)))
    solver = z3.Solver()
    solver.add(violation)
    raw = solver.to_smt2().encode()
    (output / "partition_exhaustiveness.smt2").write_bytes(raw)
    solver.set(timeout=1000)
    started = time.perf_counter()
    answer = str(solver.check())
    require(answer == "unsat", "internal partition coverage")
    return {"schema": "hepta.q32.internal-fn0-pointer-abi.lemma.v1", "lemma_established": True,
            "sources": {**PINNED, **EXTRA}, "input_bits": 128, "partitions": partitions,
            "entry_text_offset": 0, "input_rsp_offsets": [48, 56], "output_rsp_offset": 40,
            "private_havoc_bytes": max_private, "private_contract_bytes": 4096,
            "preserved_gprs": [3, 5, 12, 13, 14, 15], "rsp_on_return": "entry_rsp + 8",
            "caller_frame_writes": [[40, 48]], "caller_inputs_and_return_slot_preserved": True,
            "external_memory_preserved": True, "public_wrapper_used_as_callee_lemma": False,
            "partition_coverage": {"result": answer, "seconds": time.perf_counter() - started, "query_sha256": hashlib.sha256(raw).hexdigest()},
            "external_contract": contract, "certifier_source_sha256": sha(Path(__file__)),
            "trusted_evidence_boundary": "Retained actual solver receipts and pinned source/query bytes; not a proof-kernel certificate validator or execution gate.",
            "execution_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    result = certify(Path(__file__).resolve().parent, args.out)
    (args.out / "INTERNAL_FN0_LEMMA.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ["lemma_established", "input_bits", "private_havoc_bytes", "public_wrapper_used_as_callee_lemma"]}), flush=True)


if __name__ == "__main__":
    main()
