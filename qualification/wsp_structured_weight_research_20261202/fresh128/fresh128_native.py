"""Frozen fit11 KEEP/0ccddbd paired diagnostic; qualify, draw once, evaluate.

Research only. Never changes a selected model or service. Every new world keeps
the attempted frozen candidate's quality even when the native gate rolls back.
The native gate requires a supplied KEEP policy, so physical reference and
native hidden computations are both counted, not silently conflated.
"""
import argparse
import copy
import gzip
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import subprocess
import sys
import time
import zipfile
from fractions import Fraction as F

KEEP = "cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b"
EDIT = "0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e"
NATIVE = "355e00b254891d42012c8ae027b8fd5bff2bf422fbf3cf309417aa38be5a998b"
FIXED = "b29cbe29a5783ef86bd8370ad72b3e9f295b048e2f51593ec1fa389b8ab0076d"
NATIVE_SOURCE = "fa3b36a301f059790c7e1a7400bbc37aaa1dccc09879575e97616395c59a7c63"
PEER = "9f8a5fb7b1e609498e666873fb6cb1d5cb04cd8eded8ead5335d1ceb2d52eb7c"
STAGE_FIELDS = {"qualification_receipt", "draw_receipt"}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False, ensure_ascii=False).encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def save(path, value, raw=False):
    data = value if raw else canonical(value) + b"\n"
    with Path(path).open("xb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    return {"path": str(path), **pin(data)}


def read(spec):
    raw = Path(spec["path"]).read_bytes()
    need(pin(raw) == {k: spec[k] for k in ("bytes", "sha256")}, "pinned file: " + spec["path"])
    return raw


def f(value):
    need(type(value) in (float, int) and math.isfinite(value), "finite scalar")
    return F.from_float(float(value))


def frac(value):
    return {"numerator_hex": format(value.numerator, "x"), "denominator_hex": format(value.denominator, "x")}


def unfrac(value):
    return F(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))


def dyadic(value):
    v, e = int(value["coefficient_hex"], 16), value["exponent"]
    need(type(e) is int, "exact dyadic exponent")
    return F(v * 2**e) if e >= 0 else F(v, 2**(-e))


def words(values):
    return [struct.pack(">d", float(x)).hex() for x in values]


def typed(value):
    if type(value) is float:
        return ["f64", words([value])[0]]
    if type(value) is list:
        return ["list", [typed(v) for v in value]]
    if type(value) is dict:
        return ["dict", [[k, typed(value[k])] for k in sorted(value)]]
    need(value is None or type(value) in (bool, str, int), "closed typed JSON")
    return [type(value).__name__, value]


def protected(value):
    value = copy.deepcopy(value)
    for j in range(3):
        value["network"]["w2"][j] = None
        value["network"]["b2"][j] = None
    return sha(canonical(typed(value)))


def head(model):
    net = model["network"]
    return [list(net["w2"][i]) + [net["b2"][i]] for i in range(4)]


def framed(domain, parts):
    domain = domain.encode()
    h = hashlib.sha256(struct.pack("<Q", len(domain)) + domain + struct.pack("<Q", len(parts)))
    for part in parts:
        h.update(struct.pack("<Q", len(part)))
        h.update(part)
    return h.hexdigest()


def method_sha(p):
    return sha(canonical({k: v for k, v in p.items() if k not in STAGE_FIELDS}))


def usage():
    own = resource.getrusage(resource.RUSAGE_SELF)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"self_cpu": own.ru_utime+own.ru_stime,
            "child_cpu": child.ru_utime+child.ru_stime,
            "child_user": child.ru_utime, "child_system": child.ru_stime,
            "self_maxrss_kib": own.ru_maxrss, "child_maxrss_kib": child.ru_maxrss}


class Budget:
    def __init__(self, limits):
        self.limits, self.start, self.first = limits, time.monotonic(), usage()

    def spent(self):
        u = usage()
        return {"self_cpu_seconds": u["self_cpu"]-self.first["self_cpu"],
                "waited_child_cpu_seconds": u["child_cpu"]-self.first["child_cpu"],
                "total_cpu_seconds": u["self_cpu"]+u["child_cpu"]-self.first["self_cpu"]-self.first["child_cpu"],
                "wall_seconds": time.monotonic()-self.start,
                "self_maxrss_kib": u["self_maxrss_kib"], "child_maxrss_kib": u["child_maxrss_kib"]}

    def check(self, cpu=0.0, wall=0.0):
        s = self.spent()
        need(s["total_cpu_seconds"]+cpu < self.limits["cpu_seconds"] and
             s["wall_seconds"]+wall < self.limits["wall_seconds"], "fixed family CPU/wall budget exhausted")


class Caller:
    def __init__(self, budget, work):
        self.budget, self.work, self.active = budget, work, None

    def run(self, exe, raw, directory, label, cpu, wall):
        self.budget.check(cpu+0.2, wall+0.2)
        read(exe)
        save(directory/(label+".stdin"), raw, raw=True)
        before, start = usage(), time.monotonic()
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
            resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024*1024, 16*1024*1024))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        receipt = {"binary_sha256": exe["sha256"], "request": pin(raw), "attempted": True,
                   "reaped": False, "CPU_limit": cpu, "wall_limit": wall}
        process = None
        try:
            with (directory/(label+".stdout")).open("xb") as out, (directory/(label+".stderr")).open("xb") as err:
                process = subprocess.Popen([exe["path"]], stdin=subprocess.PIPE, stdout=out, stderr=err,
                    cwd=directory, start_new_session=True, preexec_fn=limits)
                self.active = process
                process.communicate(input=raw, timeout=wall)
                receipt.update(exit_code=process.returncode, reaped=True)
            stdout = (directory/(label+".stdout")).read_bytes()
            stderr = (directory/(label+".stderr")).read_bytes()
            read(exe)
            need(process.returncode == 0 and stderr == b"", "native/reference child unsuccessful")
            need(len(stdout) < 8*1024*1024, "bounded complete child response")
            return stdout
        finally:
            if process is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
                receipt.update(exit_code=process.returncode, reaped=True, terminated=True)
            self.active = None
            after = usage()
            receipt.update(child_CPU_seconds=after["child_cpu"]-before["child_cpu"],
                           wall_seconds=time.monotonic()-start)
            save(directory/(label+".COST.json"), receipt)
            self.work["child_dispatches"] += 1
            self.budget.check()


def numeric_profile(np):
    import ctypes
    lib = ctypes.CDLL(None)
    need(lib.fegetround() == 0, "Python owner round-to-nearest")
    tiny = np.array([float.fromhex("0x1p-1022")], dtype=np.float64)
    need((tiny*0.5)[0].hex() == "0x0.8000000000000p-1022", "gradual underflow")
    one = np.array([1.0], dtype=np.float64)
    need((one+2.0**-53)[0] == 1.0 and (one+3.0*2.0**-54)[0] == math.nextafter(1.0, math.inf), "RN tie probes")
    dispatch = np.lib.introspect.opt_func_info(func_name="tanh")
    files = {}
    for name in ("numpy._core._multiarray_umath", "numpy.random._generator", "numpy.random._pcg64",
                 "numpy.random._common", "numpy.random._bounded_integers", "numpy.random.bit_generator"):
        module = importlib.import_module(name)
        files[name] = pin(Path(module.__file__).read_bytes())
    return {"python": platform.python_version(), "python_binary": pin(Path(sys.executable).resolve().read_bytes()),
            "numpy": np.__version__, "machine": platform.machine(), "byteorder": sys.byteorder,
            "extension_files": files, "tanh_dispatch": dispatch,
            "cpu_features": np._core._multiarray_umath.__cpu_features__}


def admit(p, work):
    need(p["schema"] == "hepta-fit11-fresh128-native-method-v1", "method schema")
    need(p["n_per_domain"] == 64 and p["state_cap"] == 1317, "frozen128 complete world family")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        need(os.environ.get(name) == "1", "fixed single-thread profile")
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for s in p["sources"].values():
        read(s)
    need(p["sources"]["fresh128_native.py"]["sha256"] == sha(Path(__file__).read_bytes()), "running source identity")
    raw = {name: read(p["models"][name]) for name in ("KEEP", "EDIT")}
    need(sha(raw["KEEP"]) == KEEP and sha(raw["EDIT"]) == EDIT, "fixed complete models before entropy")
    models = {k: json.loads(v) for k, v in raw.items()}
    need(models["KEEP"]["fit"] == models["EDIT"]["fit"] == 11, "actual fit11 only")
    hh = {k: head(v) for k, v in models.items()}
    need(protected(models["KEEP"]) == protected(models["EDIT"]) and
         words(hh["KEEP"][3]) == words(hh["EDIT"][3]), "B49 and complete non-Q typed tree preserved")
    r2 = sum((f(x)**2 for row in hh["KEEP"][:3] for x in row), F())/4
    d2 = sum(((f(a)-f(b))**2 for ar, br in zip(hh["EDIT"], hh["KEEP"]) for a, b in zip(ar, br)), F())
    need(d2 <= r2, "original exact Q147 sphere")
    qwords = words([v for row in hh["EDIT"][:3] for v in row])
    need(all(int(v, 16) & 0x7fffffffffffffff != 0 for v in qwords), "scale0/add1 exactly reconstructs every nonzero target word")
    peer = json.loads(read(p["independent_peer"]))
    need(p["independent_peer"]["sha256"] == PEER and peer["status"] == "PASS" and
         peer["original_candidate_sha256"] == EDIT, "actual independent recovered-candidate peer")
    read(p["cloud_priority"]["receipt"])
    need(p["native"]["sha256"] == NATIVE, "qualified hidden-reuse native binary")
    read(p["native"])
    read(p["reference_sigmoid"])
    sys.path.insert(0, p["vendor_root"])
    import numpy as np
    import data_contract as dc
    import own_context
    import value_graph as vg
    import public_sampling as sampler
    need(np.__version__ == "2.3.5" and sys.byteorder == "little" and platform.machine() == "x86_64", "frozen numeric target")
    ctx = own_context.load(p["semantic_sources"])
    profile = numeric_profile(np)
    return {"np": np, "dc": dc, "vg": vg, "ctx": ctx, "sampler": sampler,
            "models": models, "raw": raw, "heads": hh, "qwords": qwords,
            "profile": profile, "feature_policy": ctx.NumpyPolicy(models["KEEP"]),
            "norm": {"edit_squared": frac(d2), "radius_squared": frac(r2)},
            "work_before": dict(vg.WORK)}


def reference_head(p, d, H, rows, directory, label, caller, work):
    np = d["np"]
    n = len(H)
    logits = np.empty((n, 4), dtype=np.float64)
    rows = np.asarray(rows, dtype=np.float64)
    for lo in range(0, n, 256):
        logits[lo:lo+256] = (H[lo:lo+256, None, :]*rows[None, :, :]).sum(-1)
    payload = b"HXPCMP1\0"+struct.pack("<I", n)+logits[:, 3].astype("<f8").tobytes()
    reply = caller.run(p["reference_sigmoid"], payload, directory, label+"_sigmoid", 1, 3)
    need(len(reply) == 20+56*n and reply[:8] == b"HXPCMR1\0", "complete compatible sigmoid response")
    count, before, after = struct.unpack_from("<III", reply, 8)
    need(count == n and before & 0xffc0 == 0x1f80 and after & 0xffc0 == 0x1f80, "stable RN/gradual controls")
    result = np.frombuffer(reply, dtype="<u8", offset=20).reshape(n, 7)
    need(result[:, 0].tobytes() == logits[:, 3].astype("<f8").tobytes(), "unaltered complete logit words")
    belief, s4, s5 = [result[:, j].copy().view("<f8") for j in (3, 4, 5)]
    scores = np.column_stack((np.zeros(n), logits[:, :3], s4, s5))
    need(np.isfinite(logits).all() and np.isfinite(scores).all(), "all finite original-order reference scores")
    work["reference_head_rows"] += n
    work["reference_sigmoid_rows"] += n
    return logits, scores, belief


def graph_wire(g, actions):
    n = len(g["states"])
    out = bytearray(b"HNDAG001"+struct.pack("<IIB3x", n, g["initial"], 1))
    out.extend(struct.pack("<"+str(n)+"I", *g["order"]))
    for i in range(n):
        mask = sum(int(g["masks"][i][a]) << a for a in range(6))
        out.extend(struct.pack("<BB2x", g["states"][i]["tick"], mask))
        out.extend(struct.pack("<6d", *g["terminal"][i]))
        for a in range(3):
            edges = g["edges"][i][a]
            out.extend(struct.pack("<B3x", len(edges)))
            for probability, child, fee in edges:
                out.extend(struct.pack("<dId", probability, child, fee))
    out.extend(bytes(actions))
    return bytes(out)


def native_json(p, raw, directory, label, caller):
    output = caller.run(p["native"], raw, directory, label, 3, 7)
    result = json.loads(output)
    unsigned = dict(result)
    expected = unsigned.pop("complete_result_payload_sha256")
    need(sha(canonical(unsigned)) == expected and result["request_sha256"] == sha(raw), "complete native response hash")
    need(result["named_source_binding_sha256"] == NATIVE_SOURCE, "native source binding")
    return result


def inspect_models(p, d, directory, caller):
    observed = {}
    for name in ("KEEP", "EDIT"):
        request = {"operation": "inspect_neuron_charge244", "checkpoint":
                   {"sha256": sha(d["raw"][name]), "bytes_hex": d["raw"][name].hex()}}
        result = native_json(p, canonical(request), directory, "inspect_"+name, caller)
        need(result["complete_source_sha256"] == sha(d["raw"][name]) and
             result["serialize_readmit_parameters_identical"] is True and
             result["serialize_readmit_noneditable_semantics_identical"] is True and
             result["hidden_forward_verified_here"] is False, "inspection does not infer or evaluate")
        raw = bytes.fromhex(result["serialized_checkpoint_hex"])
        need(sha(raw) == result["serialized_checkpoint_sha256"] and
             typed(json.loads(raw)) == typed(d["models"][name]), "native canonical model all words/types equal")
        need(result["fixed_noneditable_model_semantics_sha256"] == FIXED, "fixed native semantics")
        observed[name] = {"raw_file_sha256": sha(d["raw"][name]), "canonical_sha256": sha(raw),
                          "complete_typed_model_equal": True}
    return observed


def validate_graph(g):
    n = len(g["states"])
    need(1 <= n <= 1317 and sorted(g["order"]) == list(range(n)), "complete bounded topological graph")
    rank = {v: i for i, v in enumerate(g["order"])}
    mass_bound = F(1)+F(1, 10**10)
    for s in range(n):
        tick = g["states"][s]["tick"]
        need(type(tick) is int and 0 <= tick <= 6 and all(g["masks"][s][a] for a in (0, 4, 5)), "time and terminal legality")
        need(all(abs(f(v)) <= 1 for v in g["terminal"][s]), "bounded terminal utilities")
        for a, edges in enumerate(g["edges"][s], 1):
            if not g["masks"][s][a]:
                need(not edges, "no illegal edges")
                continue
            for prob, child, fee in edges:
                need(f(prob) >= 0 and 0 <= f(fee) <= F(1, 4) and rank[s] < rank[child]
                     and g["states"][child]["tick"] == tick+1, "bounded exact stochastic DAG edge")
            mass = sum((f(prob) for prob, _, _ in edges), F())
            need(abs(mass-1) <= F(1, 10**10), "exact conditional probability tolerance")
    need(F(7, 2)*mass_bound**6 < 4, "predeclared paired root bound")


def exact_dp(g, actions, work):
    n = len(g["states"])
    value, gross, fees = [[F()] * n for _ in range(3)]
    for s in reversed(g["order"]):
        a = actions[s]
        need(type(a) is int and 0 <= a < 6 and g["masks"][s][a], "full actual legal policy")
        if a in (0, 4, 5):
            value[s] = gross[s] = f(g["terminal"][s][a])
        else:
            for probability, child, fee in g["edges"][s][a-1]:
                pr, c = f(probability), f(fee)
                value[s] += pr*(value[child]-c)
                gross[s] += pr*gross[child]
                fees[s] += pr*(fees[child]+c)
                work["independent_exact_edge_terms"] += 1
        need(value[s] == gross[s]-fees[s], "independent exact gross-cost equality")
    work["independent_exact_DP"] += 1
    work["independent_exact_state_equations"] += n
    return value, gross, fees


def run_world(p, d, row, directory, caller, budget, work, inspections, expected=None):
    np, vg = d["np"], d["vg"]
    directory.mkdir(exist_ok=False)
    budget.check(6, 10)
    public = row["public"]
    g = d["dc"].serializable(vg.build(d["ctx"], public, d["models"]["KEEP"], 1317, budget.check))
    validate_graph(g)
    n = len(g["states"])
    X, feature_counts = vg.semantic_inputs(d["ctx"], public, d["feature_policy"], g["states"], budget.check)
    need(X.shape == (n, 85) and X.dtype.str == "<f8" and np.isfinite(X).all() and np.abs(X).max() <= 8192,
         "bounded full X85")
    H = vg.strict_hidden(d["models"]["KEEP"], X)
    need(H.shape == (n, 49) and np.isfinite(H).all() and np.abs(H[:, :48]).max() <= 1 and np.all(H[:, 48] == 1), "bounded H49")
    logits, scores, _ = reference_head(p, d, H, d["heads"]["KEEP"], directory, "reference_KEEP", caller, work)
    ka = np.where(np.asarray(g["masks"]), scores, -np.inf).argmax(1).tolist()
    trace = framed("hepta.weight.frozen-hidden.logits4-scores6.f64-le.v1", [np.column_stack((logits, scores)).astype("<f8").tobytes()])
    ids = [sha(canonical(["hepta-fit11-fixed128-state-v1", row["label"], i, key])) for i, key in enumerate(g["keys"])]
    state_sha = framed("hepta.weight.state-sequence.v1", [x.encode() for x in ids])
    wire, xb = graph_wire(g, ka), X.tobytes()
    binding = framed("hepta.weight.native-full-hidden-x85.v1", [
        b"hepta.renewal.bound-supplied-x85.native-hidden.v1", KEEP.encode(), KEEP.encode(), FIXED.encode(),
        sha(wire).encode(), state_sha.encode(), sha(xb).encode(), struct.pack("<Q", n)])
    parent = {"sha256": KEEP, "bytes_hex": d["raw"]["KEEP"].hex()}
    request = {"operation": "transact_neuron_charge244", "parent": parent, "anchor": parent,
        "program": [{"target": "readout", "rect": [0, 3, 0, 49],
                     "operation": {"opcode": "scale", "factor_word": "0000000000000000"}},
                    {"target": "readout", "rect": [0, 3, 0, 49],
                     "operation": {"opcode": "add", "alpha_word": "3ff0000000000000", "delta_words": d["qwords"]}}],
        "gate": {"graph_wire_hex": wire.hex(), "graph_sha256": sha(wire), "feature_f64_le_hex": xb.hex(),
                 "feature_sha256": sha(xb), "state_ids": ids, "state_order_sha256": state_sha,
                 "feature_binding_sha256": binding, "minimum_gain_word": "0000000000000000",
                 "require_all_states_nondecreasing": True}}
    save(directory/"GRAPH_PRIVATE.json.gz", gzip.compress(canonical(g), mtime=0), raw=True)
    save(directory/"FEATURES.f64le", xb, raw=True)
    save(directory/"REFERENCE_H.f64le", H.tobytes(), raw=True)
    result = native_json(p, canonical(request), directory, "native_fixed_EDIT", caller)
    gate = result["gate"]
    need(gate is not None and result["candidate_sha256"] == inspections["EDIT"]["canonical_sha256"], "fixed native candidate identity on accepted and rejected worlds")
    for key in ("anchor_budget_pass", "head_budget_pass", "structure_budget_pass", "noneditable_complete_model_semantics_preserved"):
        need(result[key] is True, "native original parameter/structure budget")
    need(result["source_modified"] is False and result["live_pointer_changed"] is False, "research copies only")
    need(gate["parent_actions"] == ka and gate["parent_logit_score_trace_sha256"] == trace, "all parent scores/actions agree across independent forwards")
    need(gate["parent_hidden_f64_le_sha256"] == gate["candidate_hidden_f64_le_sha256"] == sha(H.tobytes()), "all native/reference H words equal")
    need(gate["hidden_forwards"] == n and gate["head_forwards"] == 2*n and gate["exact_policy_evaluations"] == 2 and
         gate["candidate_hidden_reused_from_current_parent"] is True, "honest native hidden reuse work")
    need(gate["model_gradients"] == gate["new_worlds_generated"] == 0, "no native fitting or world generation")
    need(gate["graph_sha256"] == sha(wire) and gate["feature_binding_sha256"] == binding and
         gate["feature_sha256"] == sha(xb) and gate["state_order_sha256"] == state_sha, "full original task binding")
    ca = gate["candidate_actions"]
    kv, kg, kc = exact_dp(g, ka, work)
    cv, cg, cc = exact_dp(g, ca, work)
    diff = [a-b for a, b in zip(cv, kv)]
    negatives = [(i, x) for i, x in enumerate(diff) if x < 0]
    need([(v["state_index"], dyadic(v)) for v in gate["negative_states"]] == negatives, "complete negative-state dyadic values")
    root = g["initial"]
    need(dyadic(gate["root_gain"]) == diff[root] and gate["positive_states"] == sum(v > 0 for v in diff)
         and gate["equal_states"] == sum(v == 0 for v in diff), "native and independent full exact policy values")
    expected_accept = diff[root] > 0 and not negatives
    need(result["accepted"] is expected_accept, "strict root plus all-state gate disposition")
    final = bytes.fromhex(result["final_checkpoint_hex"])
    if not result["accepted"]:
        need(final == d["raw"]["KEEP"] and result["rollback_words_verified"] is True and
             result["rollback_complete_source_bytes_verified"] is True, "complete rollback on failed or zero-gain edit")
    else:
        need(typed(json.loads(final)) == typed(d["models"]["EDIT"]), "accepted actual stored model all words identical")
    need(abs(diff[root]) <= 4, "actual paired root bound")
    if expected is not None:
        with zipfile.ZipFile(expected["archive"]["path"]) as z:
            need(typed(json.loads(z.read("GRAPH.json"))) == typed(g), "complete fit11 graph qualification")
            for name, value in (("X.f64le", xb), ("ORIGINAL_H.f64le", H.tobytes()),
                                ("ORIGINAL_KEEP_logits.f64le", logits.tobytes()), ("ORIGINAL_KEEP_scores.f64le", scores.tobytes())):
                need(z.read(name) == value, "fit11 qualification original complete words: " + name)
        eq = expected["values"]
        qlogits, qscores, _ = reference_head(p, d, H, d["heads"]["EDIT"], directory, "reference_EDIT_qualification_only", caller, work)
        need([words(row) for row in qlogits[:, :3]] == eq["candidate_q_words"], "all qualified candidate Q RN words")
        ctrace = framed("hepta.weight.frozen-hidden.logits4-scores6.f64-le.v1", [np.column_stack((qlogits, qscores)).astype("<f8").tobytes()])
        need(gate["candidate_logit_score_trace_sha256"] == ctrace and ca == eq["candidate_actions"] and
             cv == [unfrac(x) for x in eq["candidate_values"]], "complete original candidate policy and exact value qualification")
    work["completed_worlds"] += 1
    work["native_hidden_rows"] += n
    work["native_head_rows"] += 2*n
    work["native_exact_DP"] += 2
    report = {"label": row["label"], "domain": row["domain"], "states": n,
        "root_gain": frac(diff[root]), "root_gain_f64": float(diff[root]), "root_keep_value": frac(kv[root]),
        "root_candidate_value": frac(cv[root]), "root_keep_gross": frac(kg[root]), "root_candidate_gross": frac(cg[root]),
        "root_keep_fees": frac(kc[root]), "root_candidate_fees": frac(cc[root]),
        "negative_states": len(negatives), "positive_states": sum(v > 0 for v in diff),
        "action_changes": sum(a != b for a, b in zip(ka, ca)), "native_accepted": result["accepted"],
        "candidate_quality_preserved_before_rollback": True, "graph_sha256": sha(wire),
        "feature_counts": feature_counts, "source_candidate_sha256": EDIT,
        "native_canonical_candidate_sha256": result["candidate_sha256"]}
    save(directory/"VALUES_PRIVATE.json.gz", gzip.compress(canonical({"keep_actions": ka, "candidate_actions": ca,
        "keep_values": [frac(x) for x in kv], "candidate_values": [frac(x) for x in cv],
        "keep_gross": [frac(x) for x in kg], "candidate_gross": [frac(x) for x in cg],
        "keep_fees": [frac(x) for x in kc], "candidate_fees": [frac(x) for x in cc]}), mtime=0), raw=True)
    save(directory/"RESULT.json", report)
    size = sum(x.stat().st_size for x in directory.iterdir() if x.is_file())
    need(size <= 12*1024*1024, "fixed per-world evidence bound")
    budget.check()
    print(json.dumps({"world": row["label"], "root_gain": float(diff[root]), "negative_states": len(negatives),
                      "cost": budget.spent()}), flush=True)
    return report


def qualification(p, d, out, caller, budget, work):
    inspected = inspect_models(p, d, out, caller)
    expected = json.loads(read(p["qualification_expected"]))
    rows = []
    for case in p["qualification_cases"]:
        read(case["archive"])
        with zipfile.ZipFile(case["archive"]["path"]) as z:
            public = json.loads(z.read("GRAPH.json"))["public"]
        row = {"label": case["id"], "domain": case["id"][:3], "public": public}
        evidence = {"archive": case["archive"], "values": expected[case["id"]]}
        rows.append(run_world(p, d, row, out/case["id"], caller, budget, work, inspected, evidence))
    need(sum(r["states"] for r in rows) == 573, "all 573 fixed old fit11 states qualified")
    return {"status": "PASS_FIXED_FIT11_573_QUALIFICATION", "method_sha256": method_sha(p),
            "profile": d["profile"], "inspections": inspected, "worlds": rows, "fresh_worlds": 0}


def require_qualification(p, d):
    q = json.loads(read(p["qualification_receipt"]))
    need(q["status"] == "PASS_FIXED_FIT11_573_QUALIFICATION" and q["method_sha256"] == method_sha(p)
         and q["profile"] == d["profile"], "same whole-method qualified numeric profile")
    return q


def draw(p, d, out):
    require_qualification(p, d)
    save(out/"ENTROPY_INTENT.json", {"one_call_bytes": 4096, "method_sha256": method_sha(p),
                                  "no_retry_after_uncertain_draw": True})
    raw = os.urandom(4096)
    seed_pin = save(out/"ENTROPY_PRIVATE.bin", raw, raw=True)
    need(len(raw) == 4096, "one complete OS entropy call")
    rows = []
    counts = {"IID": 0, "OOD": 0}
    for position in range(128):
        domain = ("IID", "OOD")[(position//16) % 2]
        index = counts[domain]
        counts[domain] += 1
        block = raw[32*position:32*(position+1)]
        seed = d["sampler"].seed_for(block, EDIT, 11, domain)
        expected_seed = int.from_bytes(hashlib.sha256(block+canonical([
            "hepta-value-retention-20261121/own-law-confirmation/v1", EDIT, 11, domain])).digest(), "big")
        need(seed == expected_seed, "independent deterministic seed relation")
        label = domain+"_"+format(index, "03d")
        identifier = "fit11_fixed_0cc_fresh128_20261202_v1_"+label
        public = d["sampler"].public_world(d["np"].random.default_rng(seed), p["domains"][domain], p["prior_distances"], identifier)
        rows.append({"position": position, "label": label, "domain": domain, "index": index,
                     "seed_hex": format(seed, "064x"), "public": public})
    need(counts == {"IID": 64, "OOD": 64}, "frozen interleaved full schedule")
    schedules = save(out/"ALL128_PUBLIC_SCHEDULES_PRIVATE.json", rows)
    return {"status": "SEALED128_BEFORE_ANY_NEW_GRAPH", "method_sha256": method_sha(p),
            "qualification_receipt": p["qualification_receipt"], "profile": d["profile"],
            "entropy": seed_pin, "schedules": schedules, "entropy_calls": 1,
            "new_graphs": 0, "duplicate_policy": "retain every occurrence; never redraw"}


def cp_upper(k, n):
    if k == n:
        return F(1)
    low, high = F(), F(1)
    for _ in range(80):
        mid = (low+high)/2
        cdf = sum((F(math.comb(n, j))*mid**j*(1-mid)**(n-j) for j in range(k+1)), F())
        if cdf > F(1, 80):
            low = mid
        else:
            high = mid
    return high


def statistics(rows):
    result = {}
    e_lower = sum((F(51, 10)**j/F(math.factorial(j)) for j in range(40)), F())
    need(e_lower > 160, "rational Hoeffding log upper bound")
    for domain in ("IID", "OOD"):
        group = [r for r in rows if r["domain"] == domain]
        need(len(group) == 64, "no incomplete-family statistical claim")
        x = [unfrac(r["root_gain"]) for r in group]
        mean = sum(x, F())/64
        rad2 = F(51, 5)*16/64
        rad = math.sqrt(float(rad2))
        while f(rad)**2 < rad2:
            rad = math.nextafter(rad, math.inf)
        severe = sum(v < -F(1, 20) for v in x)
        upper = cp_upper(severe, 64)
        upper_float = float(upper)
        if f(upper_float) < upper:
            upper_float = math.nextafter(upper_float, math.inf)
        low, high = mean-f(rad), mean+f(rad)
        result[domain] = {"n": 64, "mean": frac(mean), "mean_f64": float(mean),
            "simultaneous_mean_interval_exact": [frac(low), frac(high)],
            "simultaneous_mean_interval": [math.nextafter(float(low), -math.inf), math.nextafter(float(high), math.inf)],
            "mean_radius_upward_f64": rad, "severe_threshold_exact": "-1/20",
            "severe_root_losses": severe, "severe_probability_upper_exact": frac(upper),
            "severe_probability_upper_f64": upper_float,
            "positive_roots": sum(v > 0 for v in x), "negative_roots": sum(v < 0 for v in x),
            "meaningful_roots_at_least_1e4_inverse": sum(v >= F(1, 10000) for v in x),
            "minimum_root_gain": frac(min(x)), "maximum_root_gain": frac(max(x)),
            "worlds_with_any_state_loss": sum(r["negative_states"] > 0 for r in group)}
    return {"domains": result, "four_endpoint_family_error_bound": "< 1/20",
        "assumption": "independent uniform256bit OS blocks; fixed pushforward law; retain all duplicates",
        "scope": "unconditional coverage for the frozen full128 family, not conditional on budget completion",
        "deployment_acceptance": False, "one_percent_tail_certification": False}


def evaluate(p, d, out, caller, budget, work):
    qual = require_qualification(p, d)
    sealed = json.loads(read(p["draw_receipt"]))
    need(sealed["status"] == "SEALED128_BEFORE_ANY_NEW_GRAPH" and sealed["method_sha256"] == method_sha(p)
         and sealed["qualification_receipt"] == p["qualification_receipt"] and sealed["profile"] == d["profile"],
         "postdraw only receipt bindings may change")
    entropy = read(sealed["entropy"])
    rows = json.loads(read(sealed["schedules"]))
    need(len(entropy) == 4096 and len(rows) == 128, "complete precommitted family")
    need(os.statvfs(out).f_bavail*os.statvfs(out).f_frsize >= 1600*1024*1024, "predeclared disk capacity before first world")
    summaries = []
    for position, row in enumerate(rows):
        seed = d["sampler"].seed_for(entropy[position*32:(position+1)*32], EDIT, 11, row["domain"])
        need(format(seed, "064x") == row["seed_hex"], "sealed seed unchanged")
        reconstructed = d["sampler"].public_world(d["np"].random.default_rng(seed), p["domains"][row["domain"]],
                p["prior_distances"], row["public"]["id"])
        need(typed(reconstructed) == typed(row["public"]), "complete original schedule pushforward")
        budget.check(6, 10)
        result = run_world(p, d, row, out/row["label"], caller, budget, work, qual["inspections"])
        summaries.append(result)
        save(out/("PREFIX_"+format(position+1, "03d")+".json"), summaries)
    budget.check()
    return {"status": "COMPLETE_FIXED128_DIAGNOSTIC", "method_sha256": method_sha(p),
            "profile": d["profile"], "worlds": summaries, "statistics": statistics(summaries),
            "same_candidate_every_world": EDIT, "no_candidate_refit_after_any_new_result": True}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("qualify", "draw", "evaluate"))
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--protocol-sha256", required=True)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    raw = Path(a.protocol).read_bytes()
    need(sha(raw) == a.protocol_sha256, "full stage protocol frozen")
    p = json.loads(raw)
    out = Path(a.output)
    out.mkdir(parents=True, exist_ok=False)
    budget = Budget(p["budgets"][a.mode])
    work = {"completed_worlds": 0, "reference_head_rows": 0, "reference_sigmoid_rows": 0,
            "native_hidden_rows": 0, "native_head_rows": 0, "native_exact_DP": 0,
            "independent_exact_DP": 0, "independent_exact_state_equations": 0,
            "independent_exact_edge_terms": 0, "child_dispatches": 0,
            "neural_backpropagations": 0, "neural_optimizer_steps": 0, "candidate_updates": 0}
    caller, d = Caller(budget, work), None
    save(out/"CLAIM.json", {"mode": a.mode, "protocol_sha256": a.protocol_sha256,
        "method_sha256": method_sha(p), "source_sha256": sha(Path(__file__).read_bytes()),
        "single_execution_no_resume_or_replacement": True})
    def timeout(signum, frame):
        raise TimeoutError("fixed owner wall budget")
    signal.signal(signal.SIGALRM, timeout)
    signal.setitimer(signal.ITIMER_REAL, p["budgets"][a.mode]["wall_seconds"])
    try:
        d = admit(p, work)
        if a.mode == "qualify":
            result = qualification(p, d, out, caller, budget, work)
        elif a.mode == "draw":
            result = draw(p, d, out)
        else:
            result = evaluate(p, d, out, caller, budget, work)
        need(numeric_profile(d["np"]) == d["profile"], "stable owner numeric profile at completion")
        for spec in p["sources"].values():
            read(spec)
        read(p["native"])
        read(p["reference_sigmoid"])
        for spec in p["models"].values():
            read(spec)
        result.update(work=work, original_generator_work={k: d["vg"].WORK[k]-d["work_before"][k] for k in d["vg"].WORK},
                      norm=d["norm"], cost=budget.spent())
        budget.check()
        save(out/"RESULT.json", result)
        print(json.dumps({"status": result["status"], "method_sha256": method_sha(p),
                          "work": work, "cost": budget.spent()}), flush=True)
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if caller.active is not None and caller.active.poll() is None:
            os.killpg(caller.active.pid, signal.SIGKILL)
            caller.active.wait(timeout=5)
        save(out/"FAILURE.json", {"status": "FAILED_OR_INCOMPLETE_NO_REPLACEMENT", "mode": a.mode,
            "type": type(exc).__name__, "message": str(exc), "work": work, "cost": budget.spent(),
            "prefix_retained": True, "future_seed_redraw_or_candidate_adjustment": False})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        save(out/"COMPLETE_COST.json", {"scope": "full waited owner plus children, including failures and serialization",
                                     **budget.spent()})


if __name__ == "__main__":
    main()
