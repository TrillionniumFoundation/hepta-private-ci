"""Immutable residual gate on 177 exposed worlds using cached parent outputs."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import ctypes, gzip, hashlib, importlib.util, json, math, resource, signal
import struct, time, traceback, zipfile
ROOT = Path(__file__).resolve().parent
COUNTS = defaultdict(int)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def file_pin(path):
    sha, size = hashlib.sha256(), 0
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            sha.update(block); size += len(block)
    return {"bytes": size, "sha256": sha.hexdigest()}

def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def jb(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def write(path, raw):
    with path.open("xb") as f:
        f.write(raw)
    COUNTS["output_bytes"] += len(raw)
    need(COUNTS["output_bytes"] <= 134217728, "output cap")
    return {"path": str(path), **pin(raw)}

def public43(public, state):
    """Literal scalar formulas: legacy public36 plus joint public7."""
    pending = state["pending"]
    row = [state["tick"]/6, state["budget"]/3, state["elapsed"]/9,
           state["charges"], float(state["broken"]), float(pending is not None),
           (pending["due_tick"]-state["tick"])/2 if pending else 0.,
           state["last_symbol"], state["last_reliability"], public["latency_price"],
           public["repair_price"], public["failure_probability"]]
    for i in range(6):
        row += [public["duration"][i]/2, public["reliability"][i],
                public["read_price"][i], public["read_delay"][i]/2]
    row += public["drive"] + [public["prior_distance"]]
    need(len(row) == 43 and all(math.isfinite(v) for v in row), "finite public43")
    COUNTS["public_feature_rows"] += 1
    return struct.pack("<43d", *row)

def checked_zip(archive, entry, identity):
    raw = archive.read(entry)
    need(pin(raw) == identity, "zip identity " + entry)
    COUNTS["checked_archive_members"] += 1
    return raw

def compare(new, old):
    delta = [a-b for a,b in zip(new, old)]
    return {"root_delta_exact": str(delta[0]), "root_delta_display": float(delta[0]),
            "minimum_exact": str(min(delta)), "minimum_display": float(min(delta)),
            "negative": sum(d<0 for d in delta), "positive": sum(d>0 for d in delta),
            "zero": sum(d==0 for d in delta),
            "negative_states": [i for i,d in enumerate(delta) if d<0]}, delta

def main():
    wall, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU, (600, 601))
    resource.setrlimit(resource.RLIMIT_AS, (805306368,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (134217728,)*2)
    def alarm(*_):
        raise TimeoutError("900-second wall cap")
    signal.signal(signal.SIGALRM, alarm); signal.alarm(900)
    protocol_raw = (ROOT / "PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    output = Path(protocol["output_directory"])
    output.mkdir(parents=True, exist_ok=False)
    result = {"event": protocol["event"], "completed": False, "protocol": pin(protocol_raw),
              "parent_Actor_calls": 0, "gradient_steps": 0, "candidate_selection": False,
              "fresh_holdout": False, "new_NDU_authorization": False}
    summaries, outputs = [], []
    try:
        for path, identity in protocol["file_inputs"].items():
            need(file_pin(path) == identity, "file identity " + path)
        core = load_module(protocol["value_core"], "exposure_core")
        gate = load_module(protocol["gate_core"], "residual_core")
        need(ctypes.CDLL(None).fegetround() == 0, "round-to-nearest environment")
        need(float.fromhex("0x1p-1022")*.5 == float.fromhex("0x0.8p-1022"), "gradual underflow representative")
        direction, alpha = gate.load_parameters(Path(protocol["parameters"]).read_bytes(), COUNTS)
        need(alpha == 1.0, "unchanged alpha=1")
        reference_x = Path(protocol["reference_x597"]).read_bytes()
        reference_q = Path(protocol["reference_q597"]).read_bytes()
        reference_a = Path(protocol["reference_actions597"]).read_bytes()
        manifest = json.loads((ROOT / "INPUT_INDEX.json").read_bytes())
        need(len(manifest["cases"]) == 177 and sum(c["states"] for c in manifest["cases"]) == 76984, "complete177")
        run_cases(protocol, manifest, output, core, gate, direction, alpha,
                  reference_x, reference_q, reference_a, summaries, outputs)
        need(COUNTS["original597_exact_row_reproductions"] == 597, "all597 reproductions")
        aggregate = aggregate_cases(summaries)
        result.update(completed=True, aggregate=aggregate,
                      full177_cached_parent_qualified=all(v[b]["all_state_nonregression"] for v in aggregate.values() for b in ("e6", "r3")),
                      changed_worlds=sum(r["changed_actions"]>0 for r in summaries),
                      changed_actions=sum(r["changed_actions"] for r in summaries),
                      activated_states=sum(r["activated_states"] for r in summaries),
                      value_counts=dict(core.COUNTS),
                      scope="All177 exposed. Only residual executes on cached parent outputs; no full-parent Actor, holdout, market-risk or NDU approval.")
        outputs.append(write(output / "ALL_CASE_SUMMARIES.json", jb(summaries)))
    except BaseException as e:
        result["error"] = {"type": type(e).__name__, "message": str(e), "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
        result.update(counts=dict(COUNTS), cpu_seconds_before_result=time.process_time()-cpu,
                      wall_seconds_before_result=time.monotonic()-wall,
                      max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write(output / "OUTPUT_MANIFEST.json", jb(outputs))
        write(output / "RESULT.json", jb(result))
        print(json.dumps({"completed": result["completed"], "output": str(output),
                          "error": result.get("error"), "aggregate": result.get("aggregate")}), flush=True)
    return 0 if result["completed"] else 1

def run_cases(protocol, manifest, output, core, gate, direction, alpha,
              reference_x, reference_q, reference_a, summaries, outputs):
    with zipfile.ZipFile(protocol["world_archive"]) as worlds, zipfile.ZipFile(protocol["e6_archive"]) as parents:
        for case in manifest["cases"]:
            ordinal, cid, n = case["ordinal"], case["case_id"], case["states"]
            world = json.loads(gzip.decompress(checked_zip(worlds, case["world_entry"], case["world_pin"])))
            need(len(world["states"]) == len(world["masks"]) == n and world["root"] == 0, "root-zero world")
            forward = checked_zip(parents, case["e6_forward_entry"], case["e6_forward_pin"])
            e6_actions = checked_zip(parents, case["e6_actions_entry"], case["e6_actions_pin"])
            r3_actions = Path(case["r3_actions_path"]).read_bytes()
            need(pin(r3_actions) == case["r3_actions_pin"], "R3 action identity")
            need(len(forward) == n*400 and len(e6_actions) == len(r3_actions) == n, "complete axes")
            xrows, qrows, gate_rows, actions = bytearray(), bytearray(), bytearray(), bytearray()
            trace_sha, control_sha = hashlib.sha256(), hashlib.sha256()
            activated, changed = [], []
            for i, state in enumerate(world["states"]):
                f = forward[i*400:(i+1)*400]
                x85, parent_q = public43(world["public"], state) + f[64:], f[:48]
                legal = tuple(j for j, good in enumerate(world["masks"][i]) if good)
                need(gate.first_legal(parent_q, legal, COUNTS) == e6_actions[i], "saved E6 action rule")
                q6, z, trace = gate.forward(direction, alpha, x85, parent_q, COUNTS)
                zero_q, zero_z, zero_trace = gate.forward(direction, 0.0, x85, parent_q, COUNTS)
                need(zero_q == parent_q and zero_z == z and zero_trace == trace, "alpha-zero control")
                a = gate.first_legal(q6, legal, COUNTS)
                if z > 0:
                    activated.append(i)
                if a != e6_actions[i]:
                    changed.append(i)
                if cid in ("old33_08_train_07", "exposed128_iid_00"):
                    g = i + (319 if cid == "exposed128_iid_00" else 0)
                    need(x85 == reference_x[g*680:(g+1)*680], "original597 X85")
                    need(q6 == reference_q[g*48:(g+1)*48], "original597 Q6")
                    need(a == reference_a[g], "original597 actions")
                    COUNTS["original597_exact_row_reproductions"] += 1
                xrows.extend(x85); qrows.extend(q6); gate_rows.extend(struct.pack("<d", z)); actions.append(a)
                trace_sha.update(trace); control_sha.update(zero_trace)
            need(trace_sha.digest() == control_sha.digest(), "complete identical gate work")
            candidate_actions = bytes(actions)
            case_dir = output / (str(ordinal).zfill(3) + "_" + cid)
            case_dir.mkdir()
            for name, raw in (("X85.f64le.gz", gzip.compress(bytes(xrows), mtime=0)),
                              ("CANDIDATE_Q6.f64le.gz", gzip.compress(bytes(qrows), mtime=0)),
                              ("GATE.f64le.gz", gzip.compress(bytes(gate_rows), mtime=0)),
                              ("CANDIDATE_ACTIONS.u8", candidate_actions)):
                outputs.append(write(case_dir / name, raw))
            row = {k: case[k] for k in ("ordinal", "case_id", "states", "source_group", "stratum", "cohort")}
            row.update(changed_actions=len(changed), changed_state_indices=changed, activated_states=len(activated),
                       gate_trace_sha256=trace_sha.hexdigest(), gate_trace_bytes=n*1368, laws={})
            for law_name in ("independent", "learned"):
                law = core.parse_law(world["raw_laws"][law_name], world["states"], world["masks"])
                policies = {"r3": r3_actions, "e6": e6_actions, "residual": candidate_actions}
                values, other = {}, {}
                for name, policy in policies.items():
                    v, hit, calls, continuation = core.evaluate_policy(law, policy, set(changed))
                    values[name] = v
                    other[name] = {"root_value_exact": str(v[0]), "root_value_display": float(v[0]),
                                   "root_hit_change_exact": str(hit[0]), "root_hit_change_display": float(hit[0]),
                                   "expected_calls_exact": str(calls[0]), "expected_calls_display": float(calls[0])}
                saved_e6_raw = checked_zip(parents, case["e6_values"][law_name]["entry"], case["e6_values"][law_name]["pin"])
                saved_e6 = json.loads(gzip.decompress(saved_e6_raw))["values_exact"]
                r3_value = case["r3_values"][law_name]
                r3_raw = Path(r3_value["path"]).read_bytes()
                need(pin(r3_raw) == r3_value["pin"], "R3 value identity")
                saved_r3 = json.loads(gzip.decompress(r3_raw))["values_exact"]
                need(values["e6"] == list(map(F, saved_e6)), "all E6 original values")
                need(values["r3"] == list(map(F, saved_r3)), "all R3 original values")
                COUNTS["saved_value_equalities"] += n*2
                comparisons, deltas = {}, {}
                for baseline in ("e6", "r3"):
                    comparisons[baseline], delta = compare(values["residual"], values[baseline])
                    deltas[baseline] = list(map(str, delta))
                price = F(comparisons["e6"]["root_delta_exact"]) / F(other["residual"]["expected_calls_exact"])
                row["laws"][law_name] = {"policies": other, "comparisons": comparisons,
                                         "break_even_inclusive_gate_price_exact": str(price),
                                         "break_even_inclusive_gate_price_display": float(price)}
                payload = {"case_id": cid, "law": law_name, "residual_values_exact": list(map(str, values["residual"])),
                           "residual_minus_baseline_exact": deltas}
                outputs.append(write(case_dir / (law_name + "_VALUES.json.gz"), gzip.compress(jb(payload), mtime=0)))
            outputs.append(write(case_dir / "SUMMARY.json", jb(row)))
            summaries.append(row)
            COUNTS["completed_worlds"] += 1
            if (ordinal+1)%25 == 0:
                print(json.dumps({"completed_worlds": ordinal+1, "changed_actions": sum(r["changed_actions"] for r in summaries)}), flush=True)

def aggregate_cases(summaries):
    aggregate = {}
    for law_name in ("independent", "learned"):
        aggregate[law_name] = {}
        for baseline in ("e6", "r3"):
            comparisons = [r["laws"][law_name]["comparisons"][baseline] for r in summaries]
            roots = [F(c["root_delta_exact"]) for c in comparisons]
            aggregate[law_name][baseline] = {
                "negative_states": sum(c["negative"] for c in comparisons),
                "positive_states": sum(c["positive"] for c in comparisons),
                "zero_states": sum(c["zero"] for c in comparisons),
                "negative_roots": sum(d<0 for d in roots), "positive_roots": sum(d>0 for d in roots), "zero_roots": sum(d==0 for d in roots),
                "uniform177_root_mean_delta_exact": str(sum(roots, F(0))/177),
                "uniform177_root_mean_delta_display": float(sum(roots, F(0))/177),
                "worst_root_delta_display": float(min(roots)),
                "all_state_nonregression": all(c["negative"] == 0 for c in comparisons)}
    return aggregate

if __name__ == "__main__":
    raise SystemExit(main())
