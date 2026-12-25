"""Full closed-origin row/array admission, with no model, exp or node recompilation."""
import gzip
import io
import json
import math
from pathlib import Path
from baseline_io import close_preserving, trace_line, trace_eof
from bounded_npz import integers
from closed_history import OLD, SEEDS, encoded, pin
from exact_cost import need

BASE = {"physical_p0": (10,), "physical_pt": (10, 10), "physical_pit": (10, 10),
        "actor_0": (10, 3), "actor_1": (10, 10, 3), "actor_2": (10, 3)}
PHYSICAL = {n+"_"+kind: ("<i8" if kind == "counts" else "<f8", s)
            for n, s in BASE.items() for kind in ("probability", "counts")}
PHYSICAL.update({n+"_logits": ("<f8", BASE[n]) for n in ("actor_0", "actor_1", "actor_2")})
PHYSICAL.update({"feature_"+str(i): ("<f8", s) for i, s in enumerate(((10, 96), (10, 10, 96), (10, 96)))})
PHYSICAL.update(images=("<f8", (111, 64)), h=("<f8", (16,)),
                text0_logits=("<f8", (10,)), image0_logits=("<f8", (64,)))
PHYSICAL.update({"leaf_"+n: ("<i8", (320,)) for n in ("token", "macs", "image_index", "route")})
DERIVED = {n: ("<f8", (320,)) for n in ("quality", "reward", "correct", "pixel_error")}
DERIVED["qplus_numerators_u64"] = ("<u8", (320, 4))
INVENTORY = {"input_index.npy", "ids.npy"} | {
    role+"_"+name+".npy" for role in ("baseline", "candidate") for name in PHYSICAL | DERIVED}
LAYOUTS = {"input_index.npy": ("<i8", (32,)), "ids.npy": ("<i8", (32,))}
LAYOUTS.update({"baseline_"+n+".npy": (dtype, (32,)+shape) for n, (dtype, shape) in PHYSICAL.items()})
FIELDS = ("spec", "complete", "role", "nodes", "model_identity", "dense",
          "wall_ns", "cpu_ns", "baseline_restored")


def physical(value):
    return {name: value[name] for name in FIELDS}


def semantic(value):
    result = {n: value[n] for n in FIELDS if n not in ("wall_ns", "cpu_ns")}
    strip = lambda rows: [{k: v for k, v in row.items() if k not in ("wall_ns", "cpu_ns")} for row in rows]
    result["nodes"] = strip(value["nodes"])
    result["dense"] = dict(value["dense"], calls=strip(value["dense"]["calls"]))
    return pin(encoded(result))


def names(seed, k=0):
    prefix = str(seed)+"/k"+str(k)+"/"
    return [prefix+n for n in ("TRIAL_RESULT.json", "MODEL_ROLES.json")] + [
        prefix+family+str(start).zfill(3)+suffix for start in range(0, 512, 32)
        for family, suffix in (("ARRAYS_", ".npz"), ("TRACE_", ".jsonl.gz"))]


def check_row(pair, seed, index, ids, key, state, model):
    need(pair["complete"] is True and pair["seed"] == seed
         and pair["input_index"] == index and pair["identifier"] == ids[index],
         "entire_original_origin_row")
    old = pair["endpoints"]["baseline"]
    e = old["baseline_evaluation"]
    expected_spec = dict(seed=seed, weight_role="baseline", input_index=index, identifier=ids[index])
    need(old["spec"] == expected_spec and old["complete"] is old["baseline_restored"] is True
         and old["model_identity"] == model and e["kind"] == "origin" and e["cache_key"] == key
         and e["origin_seed"] == seed and e["origin_k"] == 0 and e["origin_index"] == index
         and e["state_before"] == e["state_after"] == state
         and e["physical_record"] == pin(encoded(physical(old)))
         and e["semantic_forward"] == semantic(old)
         and e["row_key"]["seed"] == seed and e["row_key"]["input_index"] == index
         and e["row_key"]["identifier"] == ids[index]
         and e["row_key"]["public"]["sha256"] == old["dense"]["calls"][0]["input_sha256"]
         and len(old["nodes"]) == 141 and all(n["returned"] is True for n in old["nodes"]),
         "original_forward_full_state_nodes_and_physical_record")
    return old


class OriginAudit:
    def __init__(self, history, ids, checkpoint):
        self.history, self.ids, self.checkpoint = history, list(ids), checkpoint
        self.origins, self.rows, self.trace_reads, self.members = {}, {}, [], {}
        self.cleanup_failures, self.complete = [], False
        self.work = dict(rows_attempted=0, rows_returned=0, array_hashes_attempted=0,
                         array_hashes_returned=0, array_payload_bytes_hashed=0)
        cache = history.child["baseline_reuse"]
        self.key, self.fields = cache["cache_key"], cache["key_fields"]
        wanted = dict(schema="hepta.baseline-forward-reuse.key.v1", source_freeze=history.plan["old_freeze"],
            original_inputs=history.child["input_before"], loaded_arrays=history.child["array_before"],
            original_model_roles=self.fields["original_model_roles"], semantic_state=self.fields["semantic_state"],
            fee_f64_hex=float(5e-6).hex(), semantic_graph="fixed_batch_one_320_leaf",
            reused_scope="26 physical arrays and returned node evidence; no CE cache")
        need(self.fields == wanted and self.key == pin(encoded(wanted)), "complete_original_key_including_RNG")
        for seed in SEEDS:
            origin = cache["origins"][str(seed)]
            need(origin["seed"] == seed and origin["k"] == 0 and origin["ready"] is True
                 and origin["cache_key"] == self.key and set(origin["files"]) == set(names(seed)),
                 "three_fixed_external_closed_origins")
            for name in names(seed):
                need(origin["files"][name] == history.plan["old_files"]["science/"+name],
                     "origin_member_in_actual_whole_manifest")
                raw, _ = history.whole(OLD/"science"/name, origin["files"][name])
                if name.endswith("TRIAL_RESULT.json"):
                    need(json.loads(raw) == next(t for t in history.child["trials"]
                         if t["seed"] == seed and t["k"] == 0), "whole_original_trial_result")
                elif name.endswith("MODEL_ROLES.json"):
                    roles = json.loads(raw)
                    need(roles["current_identity"] == roles["original_identity"]
                         == self.fields["original_model_roles"][str(seed)]
                         and roles["phase"] == "baseline" and roles["poisoned"] is False,
                         "original_entire_twenty_one_roles_restored")
            self.origins[seed] = origin

    def run(self, expected_key=None):
        for seed in SEEDS:
            origin = self.origins[seed]
            state, model = pin(encoded(self.fields["semantic_state"][str(seed)])), self.fields["original_model_roles"][str(seed)]
            for start in range(0, 512, 32):
                prefix = str(seed)+"/k0/"
                array, trace = [prefix+f+str(start).zfill(3)+s for f, s in
                                (("ARRAYS_", ".npz"), ("TRACE_", ".jsonl.gz"))]
                raw, _ = self.history.reads.read(OLD/"science"/array, origin["files"][array])
                values, members = self.history.reads.selected(raw, INVENTORY, LAYOUTS, self.checkpoint)
                need(integers(values["input_index.npy"]) == list(range(start, start+32))
                     and integers(values["ids.npy"]) == self.ids[start:start+32], "origin_NPZ_full_order")
                self.members[(seed, start)] = members
                raw, _ = self.history.reads.read(OLD/"science"/trace, origin["files"][trace])
                e = dict(seed=seed, start=start, trace_name=trace, opened=False, line_read_calls=0,
                         eof_read_calls=0, lines=0, bytes_read=0, data_bytes=0, sentinel_bytes=0,
                         eof_checked=False, close_attempted=False, closed=False, complete=False)
                self.trace_reads.append(e)
                stream, primary = None, None
                try:
                    stream = gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb")
                    e["opened"] = True
                    for offset in range(32):
                        self.checkpoint()
                        index = start+offset
                        self.work["rows_attempted"] += 1
                        old = check_row(json.loads(trace_line(stream, e)), seed, index, self.ids,
                                        self.key, state, model)
                        evidence = old["baseline_evaluation"]
                        if expected_key is not None:
                            need(evidence["row_key"] == expected_key(seed, index),
                                 "old_public_target_label_equal_current_loaded_row")
                        pins = {}
                        for name, (dtype, shape) in PHYSICAL.items():
                            width = 8*math.prod(shape)
                            payload = values["baseline_"+name+".npy"][offset*width:(offset+1)*width]
                            self.work["array_hashes_attempted"] += 1
                            self.work["array_payload_bytes_hashed"] += len(payload)
                            need(len(payload) == width, "whole_physical_row_payload")
                            pins[name] = dict(dtype=dtype, shape=list(shape), **pin(payload))
                            self.work["array_hashes_returned"] += 1
                        need(pins == evidence["physical_arrays"], "all26_original_physical_bits")
                        self.rows[(seed, index)] = dict(evidence=evidence,
                            nodes=pin(encoded(old["nodes"])), metrics=pin(encoded(old["metrics"])))
                        self.work["rows_returned"] += 1
                    trace_eof(stream, e)
                    need(e["bytes_read"] == origin["raw_trace_bytes"][trace], "whole_original_gzip_extent")
                except BaseException as error:
                    primary = error
                    raise
                finally:
                    e["close_attempted"] = stream is not None
                    error = close_preserving(stream, self.cleanup_failures, "external_origin_admission")
                    e["closed"] = stream is not None and error is None
                    if primary is None and error is not None:
                        raise error
                e["complete"] = True
        need(len(self.rows) == 1536 and all(e["complete"] for e in self.trace_reads)
             and not self.cleanup_failures, "all_origins_admitted_before_any_reuse")
        self.complete = True

    def report(self):
        return dict(schema="hepta.e96.closed-origin.full-byte-admission.v1", complete=self.complete,
            work=dict(self.work), trace_reads=list(self.trace_reads), cleanup_failures=list(self.cleanup_failures),
            original_key=self.key, ready_seeds=list(SEEDS) if self.complete else [],
            row_identity=pin(encoded({str(s)+"/"+str(i): v for (s, i), v in sorted(self.rows.items())})),
            new_model_calls=0, new_exp_log_calls=0, new_node_compilations=0)
