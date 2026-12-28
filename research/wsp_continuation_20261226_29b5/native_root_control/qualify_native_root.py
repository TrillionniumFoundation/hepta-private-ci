"""Native replay of frozen boundaries and saved observations; no model execution.

Binary records are <8Q: six ABI arguments, expected result, actual result.
"""
import argparse, collections, gzip, hashlib, json, math, os, pathlib, struct, sys, time
from native_root_control import NativeRootControl

ARMS = ("b17", "ball_direct", "ball_adam", "full_mlp_adam")
INITIAL = {"broken": False, "budget": 3, "charges": 0.0, "elapsed": 0.0,
           "history": [], "last_reliability": 0.5, "last_symbol": 0,
           "pending": None, "submitted": None, "terminal": False, "tick": 0}
RECORD = struct.Struct("<8Q")

def pin_bytes(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def pin_file(path):
    return pin_bytes(pathlib.Path(path).read_bytes())

def checked_bytes(record):
    data = pathlib.Path(record["path"]).read_bytes()
    if pin_bytes(data) != {k: record[k] for k in ("bytes", "sha256")}:
        raise ValueError("frozen input identity mismatch: " + record["path"])
    return data

def checked_json(record):
    return json.loads(checked_bytes(record))

def word_float(word):
    return struct.unpack("<d", struct.pack("<Q", word))[0]

def float_word(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]

def reference(words):
    phase, parent, root, price_word, q4_word, q5_word = words
    if phase > 1: return 11
    if parent > 5: return 7
    if root > 1: return 8
    if root == 0 or parent < 4: return parent
    price = word_float(price_word)
    if not math.isfinite(price): return 6
    if not (price < 0.03 or price > 0.12): return parent
    if phase == 0: return 10
    q4, q5 = word_float(q4_word), word_float(q5_word)
    if not (math.isfinite(q4) and math.isfinite(q5)): return 9
    if q4 > q5: return 4
    if q5 > q4: return 5
    return parent

def persist(path, value):
    encoded = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with pathlib.Path(path).open("xb") as f:
        f.write(encoded); f.flush(); os.fsync(f.fileno())

def check_saved_tree(root, manifest):
    files = manifest["files"]
    for rel, expected in files.items():
        p = pathlib.PurePosixPath(rel)
        if p.is_absolute() or ".." in p.parts: raise ValueError("invalid saved member")
        if pin_file(root / rel) != expected: raise ValueError("saved member changed: " + rel)
    return len(files)

def check_build_sources(freeze):
    root = pathlib.Path(freeze["source_root"])
    for rel, expected in freeze["source_files"].items():
        if pin_file(root / rel) != expected: raise ValueError("build source changed: " + rel)
    checked_bytes(freeze["linker"])
    return len(freeze["source_files"])

def run(request_path, output):
    request_bytes = request_path.read_bytes(); request = json.loads(request_bytes)
    output.mkdir(parents=True, exist_ok=False)
    started = time.time_ns(); cpu_start, wall_start = time.process_time(), time.monotonic()
    counters = collections.Counter(); outcomes = collections.Counter(); changed = collections.Counter()
    bindings = {}; native = None; raw = None; success = False; error = None
    try:
        persist(output / "REQUEST.private.json", request)
        for name, record in request["inputs"].items():
            checked_bytes(record); bindings[name] = {k: record[k] for k in ("bytes", "sha256")}
        if pathlib.Path(request["inputs"]["runner"]["path"]).resolve() != pathlib.Path(__file__).resolve():
            raise ValueError("runner identity is not this execution")
        import native_root_control
        if pathlib.Path(request["inputs"]["loader"]["path"]).resolve() != pathlib.Path(native_root_control.__file__).resolve():
            raise ValueError("loader identity is not this import")
        build = checked_json(request["inputs"]["build_receipt"]); validation = build["result"]["validation"]
        expected_obligations = {"caller_contract_nonvacuous": "sat", "machine_memory_access_bounds": "unsat",
            "sysv_stack_alignment_and_preservation": "unsat", "all_inputs_reach_a_terminal_model_outcome": "unsat",
            "core_to_final_image_return_abort_and_caller_bytes": "unsat"}
        actual_obligations = {o["name"]: o["result"] for o in validation["obligations"]}
        if (not build["ok"] or not build["final_image_published"] or not validation["ok"] or not validation["complete"]
                or actual_obligations != expected_obligations or len(validation["obligations"]) != 5):
            raise ValueError("actual ELF validation incomplete")
        if validation["subject"]["final_image_sha256"] != request["inputs"]["native_image"]["sha256"]:
            raise ValueError("ELF validation bound to different image")
        if build["source_sha256"] != request["inputs"]["core"]["sha256"]:
            raise ValueError("build receipt bound to different source")
        ieee = checked_json(request["inputs"]["ieee_result"])
        if (not ieee["proved"] or ieee["core"]["sha256"] != build["source_sha256"] or len(ieee["checks"]) != 20
                or any(c["status"] != c["expected"] for c in ieee["checks"])):
            raise ValueError("independent IEEE bridge incomplete")
        build_sources = checked_json(request["inputs"]["build_source_freeze"])
        counters["build_source_files_before"] = check_build_sources(build_sources)
        saved_root = pathlib.Path(request["saved_root"]); manifest = checked_json(request["inputs"]["saved_manifest"])
        counters["saved_files_before"] = check_saved_tree(saved_root, manifest)
        edges = checked_json(request["inputs"]["edges"])
        if edges["calls"] != 1194 or len(edges["arguments"]) != 1194: raise ValueError("boundary domain changed")
        persist(output / "PREFLIGHT.private.json", {"schema": "hepta.wsp.root-terminal-native-preflight.v1",
            "request": pin_bytes(request_bytes), "bindings": bindings, "counters": dict(counters), "ready_for_native_calls": True})
        native = NativeRootControl(request["inputs"]["native_image"]["path"], request["inputs"]["native_image"]["sha256"])
        raw = (output / "CALLS.private.bin").open("xb")
        def call(words, label, saved_expected=None):
            expected = reference(words)
            if saved_expected is not None and expected != saved_expected: raise ValueError("reference disagrees with saved decision")
            actual = native.control_words(*words); raw.write(RECORD.pack(*words, expected, actual))
            counters["recorded_calls"] += 1; counters[label] += 1; outcomes[str(actual)] += 1
            if actual != expected:
                counters["mismatches"] += 1; raise ValueError("native/reference mismatch")
            return actual
        for words in edges["arguments"]: call(words, "boundary_calls")
        raw.flush(); os.fsync(raw.fileno())
        observation_names = sorted(n for n in manifest["files"] if n.startswith("observations/"))
        if observation_names != [f"observations/{i:04d}.jsonl.gz" for i in range(128)]: raise ValueError("observation sequence changed")
        for rel in observation_names:
            compressed = (saved_root / rel).read_bytes()
            if pin_bytes(compressed) != manifest["files"][rel]: raise ValueError("observation changed after preflight")
            rows = gzip.decompress(compressed).splitlines()
            if len(rows) != 256: raise ValueError("chunk length changed")
            for line in rows:
                row = json.loads(line)
                if row["schema"] != "hepta.root-scope.actual-world.v3" or row["index"] != counters["saved_worlds"]:
                    raise ValueError("saved row identity changed")
                decision = row["decision"]
                if decision["state"] != INITIAL or decision["legal"] != [0, 1, 2, 4, 5] or decision["scope"] is not True:
                    raise ValueError("saved root-state contract differs")
                predictions = decision["complete_prediction_f64le_hex"]
                parent_q = struct.unpack("<6d", bytes.fromhex(predictions["e6"]["q"]))
                if not all(math.isfinite(v) for v in parent_q): raise ValueError("nonfinite saved parent score")
                parent = min(decision["legal"], key=lambda a: (-parent_q[a], a))
                if parent != decision["parent_action"]: raise ValueError("saved parent action differs")
                price = row["public"]["read_price"][0]
                if price not in (0.01, 0.18): raise ValueError("saved OOD price support differs")
                price_word = float_word(price)
                request_words = (0, parent, 1, price_word, 0x7FF0000000000001, 0xFFF0000000000000)
                needed = call(request_words, "saved_phase0_calls", 10 if parent in (4, 5) else parent)
                if needed == 10:
                    counters["parent_submit_worlds"] += 1
                    if set(predictions) != set(ARMS) | {"e6"}: raise ValueError("saved candidate set differs")
                    for arm in ARMS:
                        qs = struct.unpack("<6Q", bytes.fromhex(predictions[arm]["q"]))
                        side = call((1, parent, 1, price_word, qs[4], qs[5]), "saved_phase1_calls", decision["sides"][arm])
                        changed[arm] += side != parent
                else:
                    counters["parent_non_submit_worlds"] += 1
                    if set(predictions) != {"e6"} or any(decision["sides"][arm] != parent for arm in ARMS):
                        raise ValueError("saved bypass differs")
                counters["saved_worlds"] += 1
            raw.flush(); os.fsync(raw.fileno()); counters["saved_chunks"] += 1
        expected_counts = {"boundary_calls": 1194, "saved_worlds": 32768, "saved_chunks": 128,
            "saved_phase0_calls": 32768, "saved_phase1_calls": 93496, "parent_submit_worlds": 23374,
            "parent_non_submit_worlds": 9394, "recorded_calls": 127458}
        if any(counters[k] != v for k, v in expected_counts.items()) or native.calls != 127458:
            raise ValueError("fixed workload counts differ")
        if dict(changed) != {"b17": 808, "ball_direct": 595, "ball_adam": 690, "full_mlp_adam": 954}:
            raise ValueError("saved side-change counts differ")
        for name, record in request["inputs"].items(): checked_bytes(record)
        counters["saved_files_after"] = check_saved_tree(saved_root, manifest)
        counters["build_source_files_after"] = check_build_sources(build_sources)
        success = True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if raw is not None: raw.flush(); os.fsync(raw.fileno()); raw.close()
        if native is not None: counters["actual_native_calls"] = native.calls; native.close()
        result = {"schema": "hepta.wsp.root-terminal-native-qualification.v1", "ok": success, "error": error,
            "started_unix_ns": started, "finished_unix_ns": time.time_ns(), "request": pin_bytes(request_bytes),
            "source": pin_file(__file__), "bindings": bindings, "counters": dict(counters),
            "return_code_counts": dict(outcomes), "side_changes": dict(changed), "new_model_calls": 0,
            "new_endpoint_calls": 0, "new_worlds": 0, "new_random_draws": 0, "training_steps": 0, "new_quality_alpha": 0,
            "CPU_seconds": time.process_time() - cpu_start, "wall_seconds": time.monotonic() - wall_start,
            "claims": ["Pinned native control matched float reference and saved decisions."] if success else [],
            "scope": "Functional control replay; unchanged saved quality sample. Root provenance is a host obligation."}
        calls_path = output / "CALLS.private.bin"
        if calls_path.exists():
            result["raw_calls"] = pin_file(calls_path)
            result["raw_record_layout"] = "<8Q: phase,parent,root,price_bits,q4_bits,q5_bits,expected,actual"
        persist(output / "RESULT.public.json", result)
        print(json.dumps({"ok": success, "error": error, "counters": dict(counters),
                          "CPU_seconds": result["CPU_seconds"], "wall_seconds": result["wall_seconds"]}))
    return 0 if success else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--request", type=pathlib.Path, required=True)
    parser.add_argument("--out", type=pathlib.Path, required=True); args = parser.parse_args()
    sys.exit(run(args.request, args.out))
