"""One independent comparison of a frozen native candidate with the original Python task.

No parameter search, new worlds, hidden-layer forwards, or adoption occurs here.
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
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def decode(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON member")
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=unique)
    encode(value)
    return value


def read(path, pin, cap):
    with Path(path).open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap or {"bytes": len(raw), "sha256": sha(raw)} != pin:
        raise ValueError("complete immutable input identity")
    return raw


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if Path(path).read_bytes() != raw:
        raise ValueError("complete output readback")
    return {"bytes": len(raw), "sha256": sha(raw)}


def correspondence(graph, native):
    """Use exact parsed state identity only; no nearest-state or float-tolerance match."""
    keys = [encode(state).decode() for state in graph["states"]]
    native_keys = [encode(node["state"]).decode() for node in native["nodes"]]
    if keys != graph["keys"] or len(set(keys)) != len(keys):
        raise ValueError("original graph complete unique canonical states")
    if len(set(native_keys)) != len(native_keys) or set(native_keys) != set(keys):
        return None, {"exact_state_correspondence": False,
                      "original_states": len(keys), "native_states": len(native_keys),
                      "missing_states": len(set(keys) - set(native_keys)),
                      "additional_states": len(set(native_keys) - set(keys))}
    lookup = {key: index for index, key in enumerate(native_keys)}
    mapping = [lookup[key] for key in keys]
    inverse = {source: target for target, source in enumerate(mapping)}
    legal_equal = True
    terminal_equal = True
    edge_equal = True
    for old, native_index in enumerate(mapping):
        node = native["nodes"][native_index]
        legal_equal &= node["legal"] == graph["masks"][old]
        terminal_equal &= encode(node["terminal_payoffs"]) == encode(
            [graph["terminal"][old][a] for a in (0, 4, 5)])
        continuation = {entry["action"]: entry["outcomes"] for entry in node["continuations"]}
        if len(continuation) != len(node["continuations"]):
            raise ValueError("duplicate native continuation action")
        for action in (1, 2, 3):
            original_edges = [list(edge) for edge in graph["edges"][old][action-1] if edge[0] > 0]
            native_edges = [[edge["probability"], inverse[edge["target"]], edge["fee"]]
                            for edge in continuation.get(action, []) if edge["probability"] > 0]
            edge_equal &= encode(original_edges) == encode(native_edges)
    return mapping, dict(exact_state_correspondence=True, original_states=len(keys),
        native_states=len(native_keys), all_legal_masks_equal=bool(legal_equal),
        all_terminal_words_equal=bool(terminal_equal),
        all_ordered_positive_edge_words_equal=bool(edge_equal))


def main():
    started, wall = time.process_time(), time.monotonic()
    protocol_path, expected_sha, inputs_path, output_path = sys.argv[1:]
    raw = Path(protocol_path).read_bytes()
    if sha(raw) != expected_sha:
        raise ValueError("frozen protocol identity")
    protocol = decode(raw)
    if protocol["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
        raise ValueError("draft verification")
    here = Path(__file__).resolve().parent
    for name, pin in protocol["source_files"].items():
        if Path(name).name != name:
            raise ValueError("flat frozen source only")
        read(here / name, pin, 131072)
    config = decode(Path(inputs_path).read_bytes())
    if set(config) != {"original_root", "native_archive"}:
        raise ValueError("fixed private locator keys")
    root = Path(config["original_root"])
    output = Path(output_path)
    output.mkdir(mode=0o700)
    report = dict(schema="hepta.native-candidate-original-task-verification.v1", status="FAILED",
        protocol_sha256=expected_sha, work={}, native_candidate_selected_again=False,
        new_worlds=0, optimizer_calls=0, neural_gradients=0, hidden_forward_calls=0,
        source_model_writes=0, original_five_parent_parity_qualification="UNCHANGED_0_OF_5",
        generalization_qualified=False, production_adoption=False)

    def budget():
        if time.process_time()-started > 90 or time.monotonic()-wall > 110:
            raise TimeoutError("fixed independent verification budget")

    try:
        import numpy as np
        import data_contract as dc
        import value_graph as vg
        import exact_dag_certificate as exact
        import fresh_io
        if dict(python=sys.version.split()[0], numpy=np.__version__) != protocol["numerical_versions"]:
            raise ValueError("frozen Python and NumPy")
        numeric = fresh_io.runtime_record(root/"numerical/mxcsr.so", protocol["numeric_reader_sha256"])
        report["numerical_before"] = numeric
        original_raw = read(root/"ORIGINAL_PROTOCOL.json", protocol["original_protocol"], 1 << 20)
        original = decode(original_raw)
        fit = original["fits"]["53"]
        item = fit["graphs"][0]
        if (item["world_index"], item["row_start"], item["row_end"]) != (48, 21836, 22142):
            raise ValueError("unique original fit53 GEN ordinal0 world48")
        observed_inputs = {}
        for name, source in (("model", fit["model"]), ("hidden", fit["hidden"]), ("graph", item["graph"])):
            pin = {key: source[key] for key in ("bytes", "sha256")}
            if pin != protocol["original_inputs"][name]:
                raise ValueError("original fixed input differs")
            relative = Path(source["path"])
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("original bounded relative path")
            observed_inputs[name] = read(root/relative, pin, 16 << 20)
        base = decode(gzip.decompress(observed_inputs["model"]))
        graph = decode(gzip.decompress(observed_inputs["graph"]))
        if (graph["state_order_sha256"] != item["state_order_sha256"]
                or sha(encode(graph["keys"])) != item["state_order_sha256"]):
            raise ValueError("original cached hidden state order")
        with np.load(io.BytesIO(observed_inputs["hidden"]), allow_pickle=False) as data:
            if data.files != ["H"]:
                raise ValueError("one complete original hidden array")
            all_hidden = data["H"]
        if all_hidden.dtype != np.dtype("<f8") or all_hidden.shape != (29215, 49) or not np.isfinite(all_hidden).all():
            raise ValueError("original complete hidden matrix")
        hidden = all_hidden[item["row_start"]:item["row_end"]].copy()
        if hidden.shape != (306,49) or len(graph["states"]) != 306 or not np.all(hidden[:,48] == 1):
            raise ValueError("complete original 306-state slice")
        archive = read(config["native_archive"], protocol["native_archive"], 4 << 20)
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            names = bundle.namelist()
            manifest = decode(bundle.read("ARTIFACT_MEMBERS.json"))
            if (len(names) != 28 or len(names) != len(set(names))
                    or set(names) != set(manifest)|{"ARTIFACT_MEMBERS.json"} or bundle.testzip() is not None):
                raise ValueError("complete 28-member native archive")
            native_members = {name:bundle.read(name) for name in names}
            for name, pin in manifest.items():
                payload = native_members[name]
                if dict(bytes=len(payload),sha256=sha(payload)) != pin:
                    raise ValueError("native member commitment")
        report["work"]["native_archive_members_verified"] = 28
        candidate_raw = native_members["CANDIDATE.model.json.gz"]
        if dict(bytes=len(candidate_raw),sha256=sha(candidate_raw)) != protocol["candidate"]:
            raise ValueError("only the already frozen candidate")
        candidate = decode(gzip.decompress(candidate_raw))
        parent_head, candidate_head = dc.head(base), dc.head(candidate)
        if (parent_head.astype("<f8").tobytes() != native_members["PARENT_HEAD196.f64"]
                or candidate_head.astype("<f8").tobytes() != native_members["ACCEPTED_HEAD196.f64"]):
            raise ValueError("original parent and serialized candidate head word identity")
        expected_model, norm = dc.model_with_head(base, candidate_head, "Q")
        if encode(expected_model) != encode(candidate):
            raise ValueError("B49 and all non-head original fields protected")
        if native_members["CURRENT.model.json.gz"] != observed_inputs["model"]:
            raise ValueError("native whole original gzip inverse")
        report["weight_gate"] = norm
        report["candidate"] = protocol["candidate"]
        report["candidate_head_sha256"] = sha(candidate_head.astype("<f8").tobytes())
        native = decode(native_members["NATIVE_GRAPH.json"])
        mapping, graph_parity = correspondence(graph, native)
        report["graph_correspondence"] = graph_parity
        budget()
        old_scores, old_belief, old_logits = vg.strict_scores(parent_head, hidden)
        new_scores, new_belief, new_logits = vg.strict_scores(candidate_head, hidden)
        old_report, old_arrays = vg.evaluate(graph, old_scores)
        new_report, new_arrays = vg.evaluate(graph, new_scores, old_arrays["occupancy"])
        certificate = exact.certify(graph, old_arrays["actions"].tolist(), new_arrays["actions"].tolist())
        report["original_task"] = dict(parent=old_report, candidate=new_report,
            delta_utility=new_report["utility"]-old_report["utility"],
            original_state_action_changes=int(np.count_nonzero(old_arrays["actions"] != new_arrays["actions"])),
            exact_stored_graph=certificate,
            scope="One historical GEN task, original cached H and original ordered Python scores/DP; no fresh-world or five-parent qualification.")
        arrays = dict(original_hidden=hidden, parent_head=parent_head, candidate_head=candidate_head,
                      parent_logits=old_logits, candidate_logits=new_logits,
                      parent_belief=old_belief, candidate_belief=new_belief)
        for prefix, group in (("parent",old_arrays),("candidate",new_arrays)):
            arrays.update({prefix+"_"+key:value for key,value in group.items()})
        if mapping is not None:
            native_hidden = np.asarray([native["nodes"][i]["hidden"] for i in mapping],dtype="<f8")
            native_saved_scores = np.asarray([native["nodes"][i]["network_scores"] for i in mapping],dtype="<f8")
            native_saved_actions = np.asarray([native["nodes"][i]["policy_action"] for i in mapping],dtype="i8")
            if (native_hidden.shape != hidden.shape or not np.isfinite(native_hidden).all()
                    or native_saved_scores.shape != old_scores.shape or not np.isfinite(native_saved_scores).all()):
                raise ValueError("complete finite mapped native arrays")
            native_old, _, _ = vg.strict_scores(parent_head, native_hidden)
            native_new, _, _ = vg.strict_scores(candidate_head, native_hidden)
            masks = np.asarray(graph["masks"],dtype=bool)
            native_old_actions = np.where(masks,native_old,-np.inf).argmax(1)
            native_new_actions = np.where(masks,native_new,-np.inf).argmax(1)
            def difference(a,b):
                aa,bb=np.ascontiguousarray(a,dtype="<f8"),np.ascontiguousarray(b,dtype="<f8")
                return dict(left_sha256=sha(aa.tobytes()),right_sha256=sha(bb.tobytes()),
                    total_words=aa.size,differing_words=int(np.count_nonzero(aa.view("<u8")!=bb.view("<u8"))),
                    maximum_absolute_difference=float(np.max(np.abs(aa-bb))))
            report["arithmetic_comparison"] = dict(
                original_hidden_vs_native_hidden=difference(hidden,native_hidden),
                original_parent_scores_vs_native_saved=difference(old_scores,native_saved_scores),
                python_on_native_hidden_vs_native_saved=difference(native_old,native_saved_scores),
                parent_action_differences_original_vs_native_saved=int(np.count_nonzero(old_arrays["actions"]!=native_saved_actions)),
                parent_action_differences_python_native_H_vs_native_saved=int(np.count_nonzero(native_old_actions!=native_saved_actions)),
                candidate_action_differences_original_H_vs_native_H=int(np.count_nonzero(new_arrays["actions"]!=native_new_actions)),
                native_candidate_complete_quality_DP_performed=False)
            arrays.update(native_hidden=native_hidden,native_saved_scores=native_saved_scores,
                native_saved_actions=native_saved_actions,python_native_parent_scores=native_old,
                python_native_candidate_scores=native_new,python_native_parent_actions=native_old_actions,
                python_native_candidate_actions=native_new_actions,original_to_native=np.asarray(mapping,dtype="i8"))
        budget()
        report["numerical_after"] = fresh_io.runtime_record(root/"numerical/mxcsr.so", protocol["numeric_reader_sha256"])
        if {k:v for k,v in report["numerical_after"].items() if k!="mxcsr_hex"} != {k:v for k,v in numeric.items() if k!="mxcsr_hex"}:
            raise ValueError("observed numerical profile changed")
        for name,source in (("model",fit["model"]),("hidden",fit["hidden"]),("graph",item["graph"])):
            read(root/source["path"],protocol["original_inputs"][name],16<<20)
        read(config["native_archive"],protocol["native_archive"],4<<20)
        report["whole_original_and_native_inputs_unchanged"] = True
        buffer=io.BytesIO();np.savez_compressed(buffer,**arrays)
        report["arrays"] = put(output/"VERIFIED_ARRAYS.npz",buffer.getvalue())
        report["status"]="COMPLETE"
    except BaseException as error:
        import traceback
        report["error"]=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        if "vg" in locals():report["original_module_work"]=dict(vg.WORK)
        report["body_cpu_seconds"]=time.process_time()-started
        report["body_wall_seconds"]=time.monotonic()-wall
        report["body_cost_excludes_initial_imports_and_final_write"]=True
        if report["body_cpu_seconds"]>90 or report["body_wall_seconds"]>110:
            report["status"]="FAILED"
        put(output/"RESULT.json",encode(report)+b"\n")
        print(json.dumps(dict(status=report["status"],work=report.get("original_module_work")),sort_keys=True),flush=True)
    return 0 if report["status"]=="COMPLETE" else 1


if __name__=="__main__":
    raise SystemExit(main())
