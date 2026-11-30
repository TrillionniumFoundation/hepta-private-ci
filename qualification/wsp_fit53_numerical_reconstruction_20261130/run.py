"""One newly computed Fit53 system; old word identity before any new solve.

No missing historical NPZ, optimizer vector, owner receipt or result is
recreated by this program. Its outputs have new custody and new measured cost.
"""
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def parsed(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate object key")
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=unique)
    encoded(value)
    return value


def read(path, pin, cap):
    with Path(path).open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap or dict(bytes=len(raw), sha256=sha(raw)) != pin:
        raise ValueError("whole original input identity")
    return raw


def put(path, raw):
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise ValueError("whole output readback")
    return dict(bytes=len(raw), sha256=sha(raw))


def main():
    started, wall = time.process_time(), time.monotonic()
    protocol_path, expected_sha, inputs_path, output_path = sys.argv[1:]
    protocol_raw = Path(protocol_path).read_bytes()
    if sha(protocol_raw) != expected_sha:
        raise ValueError("exact frozen protocol")
    protocol = parsed(protocol_raw)
    if protocol["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
        raise ValueError("draft original-input study")
    here = Path(__file__).resolve().parent
    for name, pin in protocol["source_files"].items():
        if Path(name).name != name:
            raise ValueError("bounded flat source names")
        read(here / name, pin, 131072)
    config = parsed(Path(inputs_path).read_bytes())
    root = Path(config["original_root"])
    output = Path(output_path); output.mkdir(mode=0o700)
    report = dict(schema="hepta.fit53.new-reconstruction-dual.v1", status="FAILED",
        protocol_sha256=expected_sha, work={}, worlds=[], original_inputs={},
        original_optimizer_vector_recovered=False, old_archival_objects_recreated=False,
        neural_gradients=0, parameter_writes=0, new_worlds=0,
        original_model_quality_improvement_claimed=False, production_adoption=False)
    work = report["work"]

    def budget():
        if time.process_time() - started > 110 or time.monotonic() - wall > 125:
            raise TimeoutError("reconstruction/scientific body reserve")

    def progress(stage):
        with (output / "PROGRESS.jsonl").open("ab") as stream:
            stream.write(encoded(dict(stage=stage, work=work)) + b"\n")
            stream.flush(); os.fsync(stream.fileno())

    def original(relative, pin, cap):
        value = read(root / relative, pin, cap)
        report["original_inputs"][relative] = pin
        return value

    try:
        import numpy as np
        import scipy
        import data_contract as dc
        import value_graph as vg
        import fixed_b_targets as targets
        import policy_cell as cell
        import dual_direction as dual
        observed_profile = dict(numpy=np.__version__, scipy=scipy.__version__, python=sys.version.split()[0])
        if observed_profile != protocol["numerical_versions"]:
            raise ValueError("frozen new numerical version profile")
        report["numerical_versions"] = observed_profile
        original_protocol = parsed(original("ORIGINAL_PROTOCOL.json", protocol["original_protocol"], 1 << 20))
        spec = original_protocol["fits"]["53"]
        model_raw = original(spec["model"]["path"], {k:spec["model"][k] for k in ("bytes","sha256")}, 1 << 20)
        base = parsed(gzip.decompress(model_raw))
        parent = dc.head(base)
        if parent.shape != (4,49) or not np.isfinite(parent).all():
            raise ValueError("original represented readout layout")
        parent_q = np.ascontiguousarray(parent[:3], dtype="<f8")
        q_sha = dual.sha_words(parent_q)
        if q_sha != protocol["expected_word_pins"]["parent_q_sha256"]:
            raise ValueError("old original Q147 identity")
        hidden_raw = original(spec["hidden"]["path"], {k:spec["hidden"][k] for k in ("bytes","sha256")}, 16 << 20)
        with np.load(io.BytesIO(hidden_raw), allow_pickle=False) as archive:
            if archive.files != ["H"]:
                raise ValueError("whole original hidden array schema")
            hidden = archive["H"]
        if hidden.dtype != np.dtype("<f8") or hidden.shape != (29215,49) or not np.isfinite(hidden).all():
            raise ValueError("whole original hidden matrix")
        matrices, inner, outer, identities = [], [], [], []
        if len(spec["graphs"]) != 32:
            raise ValueError("all original 32 graph identities")
        progress("ORIGINAL_PARENT_AND_HIDDEN_ADMITTED")
        for item in spec["graphs"]:
            budget()
            pin = {k:item["graph"][k] for k in ("bytes","sha256")}
            graph = parsed(gzip.decompress(original(item["graph"]["path"], pin, 1 << 20)))
            index = int(item["world_index"])
            h = hidden[item["row_start"]:item["row_end"]]
            if (h.shape != (len(graph["states"]),49) or not np.all(h[:,48] == 1)
                    or np.any(np.abs(h) > 1) or sha(encoded(graph["keys"])) != item["state_order_sha256"]
                    or graph["state_order_sha256"] != item["state_order_sha256"]):
                raise ValueError("complete original state ordering and H slice")
            scores, _, _ = vg.strict_scores(parent, h)
            target = targets.compute(graph, scores, work, budget)
            system = cell.build_cell(graph, h.tolist(), scores[:,[0,4,5]].tolist(),
                target["actions"], parent_q.tolist(), work, budget)
            matrix = np.asarray(system["matrix"], dtype="<f8").reshape(-1,147)
            lo, hi = np.asarray(system["outer_rhs"], dtype="<f8"), np.asarray(system["inner_rhs"], dtype="<f8")
            matrices.append(matrix); outer.append(lo); inner.append(hi)
            identities.extend(dict(world_index=index, **row) for row in system["identities"])
            raw_q, aligned_q = np.zeros((len(h),3)), np.zeros((len(h),3))
            for node, values in enumerate(target["continuation"]):
                t = target["terminal_winners"][node]
                shift = Fraction.from_float(float(scores[node,t])) - target["terminal_rewards"][node]
                for action, value in enumerate(values):
                    if value is not None:
                        raw_q[node,action] = float(value)
                        aligned_q[node,action] = float(value + shift)
            world_arrays = dict(raw_q=raw_q, aligned_q=aligned_q, scores=scores,
                actions=np.asarray(target["actions"], dtype="i1"),
                terminal_winners=np.asarray(target["terminal_winners"], dtype="i1"),
                matrix=matrix, inner=hi, outer=lo)
            buffer=io.BytesIO(); np.savez_compressed(buffer, **world_arrays)
            world_pin = put(output/("WORLD_"+str(index)+".npz"), buffer.getvalue())
            world_record = dict(world_index=index, graph_pin=pin, arrays=world_pin,
                state_order_sha256=item["state_order_sha256"], rows=len(matrix),
                scores_word_sha256=dual.sha_words(np.ascontiguousarray(scores)),
                support_nodes=len(system["support"]),
                support_unique=all(len(target["optimal_actions"][node])==1 for node in system["support"]))
            put(output/("WORLD_"+str(index)+".json"), encoded(dict(world_record,
                constraint_identities=system["identities"]))+b"\n")
            report["worlds"].append(world_record)
            progress("WORLD_COMPLETED")
        matrix, rhs = np.concatenate(matrices), np.concatenate(outer)
        observed = dict(matrix_sha256=dual.sha_words(matrix), outer_rhs_sha256=dual.sha_words(rhs),
            parent_q_sha256=q_sha, row_identity_sha256=sha(encoded(identities)),
            rows=len(rhs), columns=147)
        report["reconstructed_word_pins"] = observed
        for name, arrays in [("RECONSTRUCTED.npz",dict(matrix=matrix, outer=rhs,
                inner=np.concatenate(inner), parent_q=parent_q))]:
            buffer=io.BytesIO(); np.savez_compressed(buffer, **arrays)
            report[name] = put(output/name, buffer.getvalue())
        report["ROW_IDENTITIES.json"] = put(output/"ROW_IDENTITIES.json", encoded(identities)+b"\n")
        if observed != protocol["expected_word_pins"]:
            raise ValueError("new reconstruction differs from one or more original numerical premises; no solve")
        report["all_original_numerical_word_identities_match"] = True
        progress("OLD_WORD_IDENTITIES_RECOVERED_BY_NEW_COMPUTATION")
        radius = sum((Fraction.from_float(float(v))**2 for v in parent_q.flat), Fraction(0))/4
        if dual.rational(radius) != protocol["original_radius_squared"]:
            raise ValueError("same exact original radius")
        rows = protocol["selected_rows"]
        if len(rows)!=46 or len(set(rows))!=46 or any(type(i) is not int or not 0<=i<len(rhs) for i in rows):
            raise ValueError("exact fixed cutoff row subset")
        budget()
        work["new_numerical_solves_attempted"] = 1
        proposal, numerical = dual.propose(matrix[rows], rhs[rows])
        work["new_numerical_solves_returned"] = 1
        report["numerical"] = numerical
        buffer=io.BytesIO();np.savez_compressed(buffer, multipliers=proposal)
        report["NEW_MULTIPLIERS.npz"] = put(output/"NEW_MULTIPLIERS.npz", buffer.getvalue())
        budget()
        report["exact_certificate"] = dual.certify(matrix[rows], rhs[rows], proposal, radius)
        for relative, pin in report["original_inputs"].items():
            budget(); read(root/relative, pin, 16 << 20)
        report["all_original_input_files_unchanged"] = True
        report["new_value_lower_bound_claimed"] = False
        report["value_scope"] = "Recorded original affine subset only; historical loss-classification/necessity provenance not upgraded by reconstruction."
        report["status"] = "COMPLETE"
    except BaseException as error:
        report["error"] = dict(type=type(error).__name__, message=str(error))
    finally:
        if "vg" in locals(): report["original_module_work"] = dict(vg.WORK)
        report["body_cpu_seconds"] = time.process_time()-started
        report["body_wall_seconds"] = time.monotonic()-wall
        report["body_cost_excludes_initial_imports_and_final_result_write"] = True
        if report["body_cpu_seconds"] > 110 or report["body_wall_seconds"] > 125:
            report["status"] = "FAILED"
        put(output/"RESULT.json", encoded(report)+b"\n")
        print(json.dumps(dict(status=report["status"],work=work), sort_keys=True), flush=True)
    return 0 if report["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
