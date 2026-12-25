"""Requires root's publication/authorization record; creates one exclusive run."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import os
from pathlib import Path
import resource
import time
import traceback


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()


def read_small(path, cap=1048576):
    with path.open("rb") as handle:
        data = handle.read(cap + 1)
    if len(data) > cap:
        raise ValueError("READ_BYTES_LIMIT")
    return data


def verify_files(base, manifest):
    for entry in manifest["files"]:
        path = base / entry["path"]
        if not path.resolve().is_relative_to(base.resolve()) or path.is_symlink():
            raise ValueError("SOURCE_PATH_BINDING")
        data = read_small(path)
        if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("SOURCE_BYTES_CHANGED")


def authorize(base):
    auth = json.loads(read_small(base / "AUTHORIZATION.json", 65536))
    manifest_bytes = read_small(base / "SOURCE_MANIFEST.json")
    required = {"schema", "source_manifest_sha256", "published_source_commits",
                "parent_authorized_unique_run", "run_id"}
    if (set(auth) != required or auth["schema"] != "hepta.finite-reference.authorization.v1"
            or auth["parent_authorized_unique_run"] is not True
            or auth["run_id"] != "finite-bellman-v1"
            or type(auth["published_source_commits"]) is not list
            or not auth["published_source_commits"]
            or any(type(c) is not str or len(c) != 40 or any(x not in "0123456789abcdef" for x in c)
                   for c in auth["published_source_commits"])
            or hashlib.sha256(manifest_bytes).hexdigest() != auth["source_manifest_sha256"]):
        raise ValueError("ROOT_PUBLICATION_AUTHORIZATION_REQUIRED")
    manifest = json.loads(manifest_bytes)
    verify_files(base, manifest)
    return auth, manifest, json.loads(read_small(base / "PLAN.json"))


class Writer:
    def __init__(self, folder, limit):
        self.folder, self.limit, self.used, self.records = folder, limit, 0, []
    def write(self, name, value):
        data = encoded(value)
        if self.used + len(data) > self.limit:
            raise ValueError("OUTPUT_BYTES_LIMIT")
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        self.used += len(data)
        result = dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        self.records.append(result)
        return result


def expected_checks(spec, graph, index, solution, old):
    from fractions import Fraction
    from mp1_graph import ACTIONS
    import interval_math as im
    root, name = graph["root_state_id"], spec["name"]
    value, certificate = solution["values"][root], solution["certificates"][root]
    out = dict(node_count=len(index["nodes"]) == spec["expected_nodes"],
               atom_count=index["atoms"] == spec["expected_atoms"],
               structural_work=index["max_path_structural_work"] == spec["host_work_limit"])
    if name in ("v3_adaptive_original", "v3_clean_original", "v3_fee_variant"):
        out["root_value_exact_quarter"] = value.lo == value.hi == im.SCALE // 4
    if name == "v3_adaptive_original":
        out["Text_excluded"] = ACTIONS[1] in certificate["excluded_actions"]
        out["overlapping_optima_retained"] = certificate["status"] == "unresolved_overlap"
        out["old_frozen_prefers_Text"] = old["certificates"][root]["action"] == ACTIONS[1]
    elif name in ("v3_clean_original", "v3_fee_variant"):
        out["Emit_certified"] = certificate["action"] == ACTIONS[0]
    elif name == "v3_committed_text_original":
        out["singleton_Text"] = certificate["status"] == "certified_singleton" and certificate["action"] == ACTIONS[1]
        out["true_value_below_old_frozen"] = value.hi < old["values"][root].lo
    elif name == "deterministic_gain":
        out.update(Text_certified=certificate["action"] == ACTIONS[1],
                   root_value_exact_one=value.lo == value.hi == im.SCALE,
                   old_zero_target_prefers_Emit=old["certificates"][root]["action"] == ACTIONS[0])
    elif name == "tiny_positive_gap":
        epsilon = Fraction.from_float(1e-12)
        out.update(Text_math_certified=certificate["action"] == ACTIONS[1],
                   gap_positive=value.lo > 0, gap_below_native_threshold=value.upper() < epsilon)
    return out


def main():
    if len(sys.argv) != 1:
        raise ValueError("NO_UNFROZEN_ARGUMENTS")
    base = Path(__file__).resolve().parents[1]
    auth, manifest, plan = authorize(base)
    folder = base / "run_v1"
    folder.mkdir(exist_ok=False)
    # Own algebra modules are imported only after authorization and exclusive admission.
    from entropic_solver import Budget, evaluate, point_map, usage
    from finite_fixtures import build_case
    from frozen_bridge import assess_frozen_packet, bridge_mutations, make_packet, verify_packet
    from mp1_graph import validate_graph
    budget, records, bridge_records, halted, baseline = Budget(plan["limits"]), [], [], None, None
    writer = Writer(folder, plan["limits"]["output_bytes"])
    writer.write("ADMISSION.json", dict(authorization=auth, source_manifest=manifest,
        phase="admitted_pure_finite_algebra", no_native_execution=True, no_backend_calls=True))
    try:
        for spec in plan["cases"]:
            if halted is not None:
                records.append(dict(name=spec["name"], status="not_run_due_prior_failure", cause=halted))
                continue
            before = budget.snapshot()
            row = dict(name=spec["name"], declaration=spec, status="started",
                       optimal_trace=[], frozen_trace=[], old_frozen_trace=[])
            try:
                budget.check()
                graph, metadata = build_case(spec)
                writer.write(spec["name"] + "/INPUT.json", dict(graph=graph, fixture_metadata=metadata))
                index = validate_graph(graph, plan["limits"])
                row["graph_identity"] = dict(sha256=index["graph_sha256"], nodes=len(index["nodes"]),
                    joint_atoms=index["atoms"], source_rows=index["source_rows"],
                    max_path_structural_work=index["max_path_structural_work"],
                    physical_budget_complete=True, structural_budget_complete=True,
                    backend_and_deadline_completion_verified=False)
                solution = evaluate(graph, index, budget, row["optimal_trace"])
                if "expected_error" in spec:
                    raise ValueError("DECLARED_REJECTION_NOT_OBSERVED")
                packet = make_packet(graph, index, solution, "finite-target-v1-" + spec["name"], budget)
                row["packet_check"] = verify_packet(packet, graph, index, solution, budget)
                row["bridge_assessment"] = assess_frozen_packet(graph, index, solution, packet,
                                                                budget, row["frozen_trace"])
                old = evaluate(graph, index, budget, row["old_frozen_trace"],
                               fixed_values=point_map(metadata["old_continuation_words"]))
                row["predeclared_checks"] = expected_checks(spec, graph, index, solution, old)
                root_id = graph["root_state_id"]
                row["root_summary"] = dict(state_id=root_id, value=solution["values"][root_id].record(),
                    argmax=solution["certificates"][root_id], old_frozen_value=old["values"][root_id].record(),
                    old_frozen_argmax=old["certificates"][root_id],
                    all_state_argmax_certified=all(c["action"] is not None for c in solution["certificates"].values()))
                row["status"] = "enclosed"
                row["predeclared_checks_all_true"] = all(row["predeclared_checks"].values())
                writer.write(spec["name"] + "/FROZEN_CONTINUATION.json", packet)
                if spec["name"] == "v3_adaptive_original":
                    baseline = (graph, index, solution, packet)
            except Exception as error:
                code = getattr(error, "code", str(error))
                expected = code == spec.get("expected_error")
                row.update(status=("operator_unresolved_as_declared" if spec["kind"] == "operator_domain"
                                   else "rejected_as_declared") if expected else "unexpected_failure",
                           error=dict(type=type(error).__name__, code=code, traceback=traceback.format_exc()))
                if not expected:
                    halted = dict(case=spec["name"], error=code)
            row["usage"] = usage(before, budget.snapshot())
            writer.write(spec["name"] + "/RESULT.json", row)
            records.append(dict(name=row["name"], status=row["status"],
                                predeclared_checks_all_true=row.get("predeclared_checks_all_true")))
        if halted is None and baseline is not None:
            graph, index, solution, packet = baseline
            mutations = bridge_mutations(packet)
            if [m[0] for m in mutations] != plan["bridge_negative_cases"]:
                raise ValueError("BRIDGE_CASE_ORDER_CHANGED")
            for name, expected_code, candidate in mutations:
                before = budget.snapshot()
                result = dict(name=name, expected_error=expected_code)
                try:
                    budget.check()
                    verify_packet(candidate, graph, index, solution, budget)
                    result.update(status="unexpected_acceptance")
                    halted = dict(bridge_case=name, error="unexpected_acceptance")
                except Exception as error:
                    code = getattr(error, "code", str(error))
                    result.update(status="rejected_as_declared" if code == expected_code else "unexpected_failure",
                                  error=dict(type=type(error).__name__, code=code, traceback=traceback.format_exc()))
                    if code != expected_code:
                        halted = dict(bridge_case=name, error=code)
                result["usage"] = usage(before, budget.snapshot())
                writer.write("bridge_negative/" + name + ".json", dict(candidate=candidate, result=result))
                bridge_records.append(result)
                if halted is not None:
                    break
        done = {row["name"] for row in bridge_records}
        bridge_records.extend(dict(name=name, status="not_run_due_prior_failure")
                              for name in plan["bridge_negative_cases"] if name not in done)
        verify_files(base, manifest)
        final = dict(schema="hepta.finite-reference.result.v1", cases=records,
            bridge_negative_cases=bridge_records, usage=budget.snapshot(), failure=halted,
            completed_predeclared_schedule=halted is None and len(records) == len(plan["cases"]),
            all_predeclared_checks_satisfied=halted is None and all(
                r.get("predeclared_checks_all_true") is not False for r in records),
            native_backend_closed=False, general_recursive_NDU_closed=False,
            source_manifest_sha256=auth["source_manifest_sha256"], artifacts=list(writer.records))
        identity = writer.write("RESULT.json", final)
        print(json.dumps(dict(result=identity, total_artifact_bytes=writer.used,
                              interval_ticks=budget.ticks, failure=halted), sort_keys=True))
        return 0 if halted is None else 1
    except Exception as error:
        print(json.dumps(dict(status="incomplete_failure", type=type(error).__name__, error=str(error),
                              traceback=traceback.format_exc(), usage=budget.snapshot(),
                              completed_artifacts=writer.records), sort_keys=True))
        return 1
    finally:
        budget.restore_tick()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(json.dumps(dict(status="blocked_or_failed", type=type(error).__name__, error=str(error))))
        sys.exit(2)
