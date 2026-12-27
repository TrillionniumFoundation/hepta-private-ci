"""Consistent limb-product abstraction; preserve unknowns and abstract SAT."""
import argparse
import hashlib
import json
from pathlib import Path
import signal
import time
import z3
from prepare_partition import nodes, variables

QUERIES = {
    "00": "71c87c0cb2b4de8ef2b59c78314f7471bb48125d1b3b8e4de0950758c60c0492",
    "01": "3f0d9de7a6ff7811e89e24c7d5f4eccb35cf404e0df1443b7a64985fa0a1871e",
    "10": "34788e4e7e2f242e78e2a9421924d3e7a8c69995872a84b64a3f05de039788f4",
    "11": "ebba8a52b428f986b2d2dd13e6ed12fd048ee2ecfb7416cac24155e43606be8a",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def norm(expression):
    return z3.simplify(expression, bv_sort_ac=True)


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def checked(output, name, assertions, timeout=5000):
    solver = z3.Then(z3.With(z3.Tactic("simplify"), bv_sort_ac=True), z3.Tactic("smt")).solver()
    solver.add(*assertions)
    raw = solver.to_smt2().encode()
    (output / (name + ".smt2")).write_bytes(raw)
    solver.set(timeout=timeout)
    started = time.perf_counter()
    answer = str(solver.check())
    record = {"name": name, "query_sha256": digest(raw), "timeout_ms": timeout, "strategy": "simplify(bv_sort_ac=True); smt",
              "result": answer, "seconds": time.perf_counter() - started, "passed": answer == "unsat"}
    if answer == "unknown":
        record["reason"] = solver.reason_unknown()
    elif answer == "sat":
        record["complete_model"] = solver.model().sexpr()
    write(output / (name + ".json"), record)
    return record


def prepare(args, report):
    root = Path(__file__).resolve().parent
    raw = args.query.read_bytes()
    if digest(raw) != args.expected_sha256:
        raise ValueError("frozen input formula identity")
    if z3.get_version_string() != "4.15.4":
        raise ValueError("solver version")
    parser = z3.Solver()
    parser.from_string(raw.decode())
    if len(parser.assertions()) != 1:
        raise ValueError("expected single violation assertion")
    original = parser.assertions()[0]
    formula = norm(original)
    report["input_query_sha256"] = digest(raw)
    report["checks"] = []
    canonical = checked(args.out, "canonicalization", [original != formula])
    report["checks"].append(canonical)
    write(args.out / "RESULT.json", report)
    if not canonical["passed"]:
        raise RuntimeError("canonicalization not proved")
    left, right = z3.BitVecs("generic_left32 generic_right32", 32)
    generic_wide = z3.ZeroExt(96, left) * z3.ZeroExt(96, right)
    generic_exact = z3.ZeroExt(64, z3.ZeroExt(32, left) * z3.ZeroExt(32, right))
    generic = checked(args.out, "unrestricted_32x32_width_lift", [generic_wide != generic_exact], 10000)
    report["checks"].append(generic)
    write(args.out / "RESULT.json", report)
    if not generic["passed"]:
        raise RuntimeError("unrestricted product width lemma not proved")

    products, wide_nodes = {}, []
    for node in nodes(formula):
        if not z3.is_app_of(node, z3.Z3_OP_BMUL) or node.size() not in (64, 128) or node.num_args() != 2:
            continue
        limbs = []
        for operand in node.children():
            limb = norm(z3.Extract(31, 0, operand))
            padded = norm(z3.ZeroExt(node.size() - 32, limb))
            if not norm(operand).eq(padded):
                break
            limbs.append(limb)
        if len(limbs) != 2:
            continue
        limbs.sort(key=lambda x: x.sexpr())
        key = tuple(x.sexpr() for x in limbs)
        if key not in products:
            index = len(products)
            exact = norm(z3.ZeroExt(32, limbs[0]) * z3.ZeroExt(32, limbs[1]))
            products[key] = {"symbol": z3.BitVec("arbitrary_limb_product_" + str(index), 64),
                             "exact": exact, "limbs": limbs}
        wide_nodes.append((node, products[key]))
    if len(products) != 4:
        raise ValueError("expected four independent limb products, found " + str(len(products)))
    report["products"] = [{"symbol": str(p["symbol"]), "exact_definition": p["exact"].sexpr(),
                            "limbs": [x.sexpr() for x in p["limbs"]]} for p in products.values()]
    replacements, proven_equalities, certificates = [], [], []
    replaced_ids = set()
    definitions = [(p["symbol"], p["exact"]) for p in products.values()]
    for node, product in wide_nodes:
        symbol, exact = product["symbol"], product["exact"]
        if node.size() == 128:
            target = z3.ZeroExt(64, symbol)
            concrete = z3.ZeroExt(64, exact)
            inst_wide = z3.substitute(generic_wide, (left, product["limbs"][0]), (right, product["limbs"][1]))
            inst_exact = z3.substitute(generic_exact, (left, product["limbs"][0]), (right, product["limbs"][1]))
            if not norm(node).eq(norm(inst_wide)) or not norm(concrete).eq(norm(inst_exact)):
                raise ValueError("generic width-lemma instance mismatch")
            certificate = {"method": "exact substitution instance", "lemma": generic["name"],
                           "generic_left32": product["limbs"][0].sexpr(),
                           "generic_right32": product["limbs"][1].sexpr()}
        else:
            target, concrete = symbol, exact
            record = checked(args.out, "wide_identity_" + str(len(certificates)), [node != concrete], 2000)
            report["checks"].append(record)
            if not record["passed"]:
                raise RuntimeError("wide product identity not proved")
            certificate = {"method": "direct UNSAT", "lemma": record["name"]}
        replacements.append((node, target))
        proven_equalities.append(node == concrete)
        replaced_ids.add(node.get_id())
        certificates.append({"original": node.sexpr(), "abstract": target.sexpr(),
                             "concrete_replacement": concrete.sexpr(), **certificate})

    low_keys = {}
    for product in products.values():
        low_exact = norm(z3.Extract(31, 0, product["exact"]))
        low_symbol = z3.Extract(31, 0, product["symbol"])
        for exact, abstract in ((low_exact, low_symbol), (norm(-low_exact), -low_symbol)):
            key = exact.sexpr()
            if key in low_keys and not low_keys[key].eq(abstract):
                raise ValueError("ambiguous low-product abstraction")
            low_keys[key] = abstract
    for node in nodes(formula):
        if node.get_id() in replaced_ids or not z3.is_bv(node) or node.size() != 32:
            continue
        target = low_keys.get(norm(node).sexpr())
        if target is None:
            continue
        concrete = z3.substitute(target, *definitions)
        record = checked(args.out, "low_identity_" + str(len(certificates)), [node != concrete], 2000)
        report["checks"].append(record)
        if not record["passed"]:
            raise RuntimeError("low product identity not proved")
        replacements.append((node, target))
        proven_equalities.append(node == concrete)
        certificates.append({"original": node.sexpr(), "abstract": target.sexpr(),
                             "concrete_replacement": concrete.sexpr(),
                             "method": "direct UNSAT", "lemma": record["name"]})

    abstract = norm(z3.substitute(formula, *replacements))
    expanded = z3.substitute(abstract, *definitions)
    bridge = checked(args.out, "rewrite_congruence", [*proven_equalities, formula != expanded], 10000)
    report["checks"].append(bridge)
    report["rewrite_certificates"] = certificates
    report["abstract_DAG_nodes"] = len(nodes(abstract))
    report["abstract_variables"] = variables(abstract)
    report["remaining_multiplications"] = [x.sexpr() for x in nodes(abstract) if z3.is_app_of(x, z3.Z3_OP_BMUL)]
    write(args.out / "RESULT.json", report)
    if not bridge["passed"]:
        raise RuntimeError("substitution bridge not established")
    final = checked(args.out, "stronger_abstract_refinement", [abstract], 15000)
    report["checks"].append(final)
    report["abstract_result"] = final["result"]
    report["refinement_passed"] = all(x["passed"] for x in report["checks"])
    report["logic"] = "Universal UNSAT with arbitrary full limb products implies the concrete formula by proved width instances, exact low projections, congruence, and canonicalization. No product relation or data input is assumed."
    report["counterexample_scope"] = "SAT concerns the stronger abstraction; it is not evidence of an actual ELF counterexample."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signs", required=True, choices=("00", "01", "10", "11"))
    parser.add_argument("--query", required=True, type=Path)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.q32.limb-abstraction.v3.generic-input", "signs": args.signs,
              "source_sha256": digest(Path(__file__).read_bytes()), "refinement_passed": False,
              "solver_version": z3.get_version_string()}
    started = time.perf_counter()

    def deadline(signum, frame):
        report["failure"] = {"type": "OuterDeadline", "message": "55-second total preparation budget"}
        report["seconds"] = time.perf_counter() - started
        write(args.out / "RESULT.json", report)
        raise SystemExit(2)

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(55)
    try:
        prepare(args, report)
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    signal.alarm(0)
    report["seconds"] = time.perf_counter() - started
    write(args.out / "RESULT.json", report)
    print(json.dumps({key: report.get(key) for key in ("signs", "refinement_passed", "abstract_result", "failure", "abstract_DAG_nodes", "seconds")}), flush=True)
    raise SystemExit(0 if report["refinement_passed"] else 2)


if __name__ == "__main__":
    main()
