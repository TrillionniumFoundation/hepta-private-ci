"""Fixed exact interface checks; no Rust execution, sampling, or scientific trial."""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import traceback
import types

SOURCE_GIT = "9995843bae0263dca2ed302b2681c467df689867"
SOURCE_SHA = "4fb042eb615dfa69fd4e5babb390ea69b2b79b57c54144e120aeb875450eb18d"
S = 1 << 32
REPORT = {"schema": "joint-observation-exact-interface-v1", "complete": False,
          "groups": [], "current": {}, "positive_backups": 0,
          "scientific_trials": 0, "model_forwards": 0, "rng_calls": 0,
          "rust_executed": False, "authority_mask": 0}


def check(condition, label):
    if not condition:
        raise AssertionError(label)


def h(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode()
                                    + b"\0" + raw).hexdigest()}


def wire(value):
    if type(value) is F:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is dict:
        return {key: wire(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [wire(item) for item in value]
    return value


def sample(name, nxt, raw):
    return {"sample_id": name, "state_id": "state-a", "action_id": "action-a",
            "next_state_id": nxt, "outcome": raw, "evidence_digest": h("evidence-" + name)}


CONTRACT = h("fixed observed outcome; complete next-state continuation; units v1")
CONTINUATION = h("value-v1: state-b=1/2; state-c=1/4")
PAIR_CONTINUATION = h("value-v1: state-x=0; state-y=1")
PARTITION_CONTINUATION = h("partition-v1: eta=log2; state-x=1; state-y=1/2")
DATASET = h("dataset")


def make_table(m, rows, kind, tag, function, radius=F(0), contract=CONTRACT,
               continuation=CONTINUATION):
    values = {}
    for row in rows:
        key = (row["next_state_id"], row["outcome"])
        value = function(F(row["outcome"], S), row["next_state_id"])
        values[key] = (key[0], key[1], value - radius, value + radius)
    return m.freeze_targets(kind, contract, continuation, h(tag), list(values.values()))


def evaluate(m, model, table):
    result = m.backup(model, model.identity, "state-a", "action-a", table, table.identity)
    REPORT["positive_backups"] += 1
    check(result["synthetic"] is True and result["authority_mask"] == 0,
          "non-authorizing result")
    return result


def legacy_group(m):
    state = REPORT["current"] = {"group": "G1_existing_fixture_and_joint_mass"}
    rows = [sample("sample-3", "state-c", 30), sample("sample-1", "state-b", 10),
            sample("sample-2", "state-b", 20)]
    state["original_rows"] = rows
    model = m.fit("world-model-1", DATASET, CONTRACT, rows)
    permuted = m.fit("world-model-1", DATASET, CONTRACT, list(reversed(rows)))
    check(model == permuted, "canonical permutation")
    projection = m.legacy_projection(model, model.identity, "state-a", "action-a")
    state["legacy_projection"] = projection
    check(projection == {"sample_count": 3, "mean_outcome_raw": 20,
                         "branches": [["state-b", 2, 2863311531],
                                      ["state-c", 1, 1431655765]]}, "original Rust fixture")
    cell = m.predict(model, model.identity, "state-a", "action-a")
    check([(a.next_state_id, a.outcome, a.count) for a in cell.atoms]
          == [("state-b", 10, 1), ("state-b", 20, 1), ("state-c", 30, 1)],
          "joint atom retention")
    continuation = {"state-b": F(1, 2), "state-c": F(1, 4)}
    target = lambda reward, nxt: reward + continuation[nxt]
    direct = sum((F(r["outcome"], S) + continuation[r["next_state_id"]]
                  for r in rows), F(0)) / 3
    table = make_table(m, rows, "phi_expectation", "affine r+V", target)
    exact = evaluate(m, model, table)
    state["exact_backup"] = exact
    check(exact["lower"] == exact["upper"] == direct == F(20, S) + F(5, 12),
          "direct empirical affine backup")
    projected = F(projection["mean_outcome_raw"], S) + sum(
        (F(word, S) * continuation[nxt] for nxt, count, word in projection["branches"]), F(0))
    state["q32_projection_error"] = projected - direct
    check(projected - direct == F(1, 12 * S), "declared legacy quantization")
    enclosed = evaluate(m, model, make_table(m, rows, "phi_expectation",
                         "affine certified box", target, F(1, 16)))
    state["interval_backup"] = enclosed
    check((enclosed["lower"], enclosed["upper"]) == (direct - F(1, 16), direct + F(1, 16)),
          "exact interval averaging")
    merged = [dict(row) for row in rows]
    merged[2]["outcome"] = 10
    merged_model = m.fit("world-model-merged", DATASET, CONTRACT, merged)
    merged_cell = m.predict(merged_model, merged_model.identity, "state-a", "action-a")
    check([(a.next_state_id, a.outcome, a.count) for a in merged_cell.atoms]
          == [("state-b", 10, 2), ("state-c", 30, 1)], "same joint atom coalesces")
    merged_value = evaluate(m, merged_model, make_table(
        m, merged, "phi_expectation", "affine r+V", target))
    state["merged_rows"], state["merged_backup"] = merged, merged_value
    expected = F(50, 3 * S) + F(5, 12)
    check(merged_value["lower"] == merged_value["upper"] == expected,
          "count weights rather than unique-atom mean")
    state["passed"] = True
    REPORT["groups"].append(state)
    return rows, model, table

def coupling_group(m):
    state = REPORT["current"] = {"group": "G2_joint_pairing_and_frozen_operators", "arms": []}
    continuation = {"state-x": F(0), "state-y": F(1)}
    partition_continuation = {"state-x": F(1), "state-y": F(1, 2)}
    affine = lambda reward, nxt: reward + continuation[nxt]
    phi = lambda reward, nxt: reward + (1 + reward) * continuation[nxt]
    def partition(reward, nxt):
        check(reward in (F(-1), F(1)), "declared integer reward support")
        return (F(2) if reward == -1 else F(1, 2)) * partition_continuation[nxt]
    projections, identities, values = [], [], []
    for label, first, second, wanted_phi, wanted_z in (
            ("A", S, -S, F(0), F(3, 4)),
            ("B", -S, S, F(1), F(9, 8))):
        rows = [sample("sample-1", "state-x", first), sample("sample-2", "state-y", second)]
        model = m.fit("world-model-coupling", DATASET, CONTRACT, rows)
        entry = {"label": label, "rows": rows, "model_identity": model.identity, "backups": {}}
        state["arms"].append(entry)
        identities.append(model.identity)
        projections.append(m.legacy_projection(model, model.identity, "state-a", "action-a"))
        for name, kind, fn, expected in (
                ("affine", "phi_expectation", affine, F(1, 2)),
                ("monotone_phi", "phi_expectation", phi, wanted_phi),
                ("eta_log2_partition", "entropic_partition", partition, wanted_z)):
            continuation_id = (PARTITION_CONTINUATION if kind == "entropic_partition"
                               else PAIR_CONTINUATION)
            table = make_table(m, rows, kind, name, fn, continuation=continuation_id)
            result = evaluate(m, model, table)
            direct = sum((fn(F(row["outcome"], S), row["next_state_id"])
                          for row in rows), F(0)) / 2
            entry["backups"][name] = {"result": result, "direct_rows": direct, "expected": expected}
            check(result["lower"] == result["upper"] == direct == expected, name)
        values.append(wanted_z)
    state["legacy_projections"] = projections
    check(projections[0] == projections[1], "same legacy numeric surface")
    check(identities[0] != identities[1], "different joint evidence identity")
    check(values[0] < 1 < values[1], "strict partition order reverses against safe return zero")
    state["safe_partition"] = F(1)
    state["passed"] = True
    REPORT["groups"].append(state)


def rejection_group(m, rows, model, table):
    state = REPORT["current"] = {"group": "G3_necessary_contract_rejections", "cases": []}
    def expect(name, reason, function):
        record = {"name": name, "expected_message": reason}
        state["cases"].append(record)
        try:
            function()
        except ValueError as error:
            record["actual_message"] = str(error)
            check(str(error) == reason, "wrong rejection boundary: " + name)
            record["rejected"] = True
        else:
            record["rejected"] = False
            raise AssertionError("accepted invalid case: " + name)
    def changed_row(index, key, value):
        result = [dict(row) for row in rows]
        result[index][key] = value
        return result
    fit = lambda observations: m.fit("world-model-1", DATASET, CONTRACT, observations)
    query = lambda changed_model: m.backup(changed_model, model.identity, "state-a", "action-a",
                                           table, table.identity)
    expect("duplicate_sample", "duplicate sample",
           lambda: fit(changed_row(0, "sample_id", rows[1]["sample_id"])))
    expect("duplicate_evidence", "duplicate evidence",
           lambda: fit(changed_row(0, "evidence_digest", rows[1]["evidence_digest"])))
    expect("boolean_outcome", "outcome raw domain",
           lambda: fit(changed_row(0, "outcome", True)))
    expect("outcome_outside_fixedq32_profile", "outcome raw domain",
           lambda: fit(changed_row(0, "outcome", S + 1)))
    expect("unsupported_pair", "unsupported state/action",
           lambda: m.predict(model, model.identity, "state-unknown", "action-a"))
    missing = m.freeze_targets(table.kind, CONTRACT, CONTINUATION, table.operator_digest,
                               table.bounds[:-1])
    expect("missing_continuation_atom", "exact continuation/atom coverage",
           lambda: m.backup(model, model.identity, "state-a", "action-a", missing, missing.identity))
    other_contract = m.freeze_targets(table.kind, h("other-contract"), CONTINUATION,
                                      table.operator_digest, table.bounds)
    expect("semantic_contract_swap", "semantic contract mismatch",
           lambda: m.backup(model, model.identity, "state-a", "action-a",
                            other_contract, other_contract.identity))
    cell = model.cells[0]
    changed_atoms = (replace(cell.atoms[0], outcome=11),) + cell.atoms[1:]
    forged = replace(model, cells=(replace(cell, atoms=changed_atoms),))
    expect("mutated_joint_atom", "model identity", lambda: query(forged))
    changed_counts = (replace(cell.atoms[0], count=2),) + cell.atoms[1:]
    wrong_mass = replace(model, cells=(replace(cell, atoms=changed_counts),))
    expect("mutated_count", "exact row mass", lambda: query(wrong_mass))
    altered_table = replace(table, continuation_digest=h("other-continuation"))
    expect("continuation_identity_swap", "target identity",
           lambda: m.backup(model, model.identity, "state-a", "action-a",
                            altered_table, table.identity))
    expect("zero_partition_lower", "positive partition target",
           lambda: m.freeze_targets("entropic_partition", CONTRACT, CONTINUATION,
                                    h("eta-log2"), [("state-b", 10, F(0), F(1))]))
    state["passed"] = True
    REPORT["groups"].append(state)

def source_bytes(path):
    with path.open("rb") as stream:
        raw = stream.read(32_769)
    check(len(raw) <= 32_768, "bounded reference source")
    return raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source, output = Path(args.source), Path(args.output)
    check(not output.exists(), "fresh output")
    REPORT["python_optimization"] = sys.flags.optimize
    try:
        check(sys.flags.optimize == 0, "optimization disabled")
        raw = source_bytes(source)
        REPORT["source_before"] = identity(raw)
        check(REPORT["source_before"] == {"bytes": 10721, "sha256": SOURCE_SHA,
                                          "git_blob": SOURCE_GIT}, "frozen source bytes")
        module = types.ModuleType("joint_observation_frozen")
        module.__file__ = str(source)
        sys.modules[module.__name__] = module
        exec(compile(raw, str(source), "exec"), module.__dict__)
        rows, model, table = legacy_group(module)
        coupling_group(module)
        rejection_group(module, rows, model, table)
        check(len(REPORT["groups"]) == 3 and REPORT["positive_backups"] == 9
              and len(REPORT["groups"][2]["cases"]) == 11, "fixed workload")
        REPORT["complete"] = True
    except BaseException as error:
        REPORT["complete"] = False
        REPORT["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
    finally:
        try:
            REPORT["source_after"] = identity(source_bytes(source))
            check(REPORT.get("source_before") == REPORT["source_after"], "source unchanged")
        except BaseException as error:
            REPORT["complete"] = False
            REPORT["finalization_error"] = {"type": type(error).__name__,
                                            "message": str(error)}
    encoded = (json.dumps(wire(REPORT), sort_keys=True, separators=(",", ":"),
                          allow_nan=False) + "\n").encode("utf-8")
    check(len(encoded) <= 262_144, "result byte cap")
    with output.open("xb") as stream:
        stream.write(encoded)
    print(json.dumps({"complete": REPORT["complete"], "groups": len(REPORT["groups"]),
                      "positive_backups": REPORT["positive_backups"],
                      "scientific_trials": 0, "authority_mask": 0}), flush=True)
    return 0 if REPORT["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
