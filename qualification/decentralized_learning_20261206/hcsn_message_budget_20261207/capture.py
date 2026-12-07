"""Observe the unmodified frozen NumPy FP32 methods on existing training rows."""
import hashlib, importlib.util, inspect, json, pathlib, platform, sys, time, types
import numpy as np
import scipy

ROOT = pathlib.Path("/Users/qianqi/hepta-hcsn-trace-5ff3")
WORK = pathlib.Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def bits(a):
    return np.ascontiguousarray(a, dtype=np.float32).view(np.uint32).reshape(-1).astype(object).tolist()
def load_array(item):
    assert item["dtype"] == "ieee754-binary32-le"
    return np.frombuffer(bytes.fromhex(item["hex"]), dtype="<f4").reshape(item["shape"]).copy()

def main():
    assert np.__version__ == "2.0.2"
    assert scipy.__version__ == "1.13.1"
    manifest = json.loads((ROOT/"INPUT_MANIFEST.json").read_text())
    for item in manifest:
        assert sha(ROOT/item["path"]) == item["sha256"], item["path"]
    output = WORK/"capture-attempt01"
    output.mkdir(exist_ok=False)
    start = time.perf_counter_ns()
    tables = json.loads((ROOT/"inputs/TABLES.json").read_text())
    # The old constructor generated the geometry; this adapter loads already pinned
    # exact binary32 table bytes. The four arithmetic methods remain unchanged.
    model_stub = types.ModuleType("model")
    model_stub.CELLS, model_stub.DELAY, model_stub.DT = 8, 2, 0.025
    model_stub.Network = type("FrozenTableBase", (), {})
    model_stub.reference = types.SimpleNamespace(DIFFUSION=0.004, TOP=1.3, REFERENCE=0.48)
    sys.modules["model"] = model_stub
    spec = importlib.util.spec_from_file_location("pinned_backend", ROOT/"upstream/backend.py")
    backend = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(backend)
    def make_model():
        obj = backend.Network32.__new__(backend.Network32)
        obj.arm, obj.state_size = "hcsn", 28
        obj.geo = {"force":load_array(tables["force32"]),
                   "reset":load_array(tables["reset32"]),
                   "dx":load_array(tables["physical"]["dx"])}
        obj.features = load_array(tables["features32"])
        obj.scale = np.array([10,3,2], dtype=np.float32)
        return obj
    output_count, forward_count = 0, 0
    records = []
    original_frames = ROOT/"python-attempt01/python_frames.jsonl"
    assert sha(original_frames) == "34277247af37732fdcf637e6671d46c9be00e0692918cdfdc579176d46353230"
    before_index = {}
    for line in original_frames.open():
        row = json.loads(line)
        before_index[(row["seed"],row["episode"],row["tick"],row["cell"])] = row["before"]
    assert len(before_index) == 3840
    forward_lines, first_line = inspect.getsourcelines(backend.Network32.forward)
    matches = [first_line+i for i,line in enumerate(forward_lines)
               if line.strip().startswith("u = F32(30)*np.tanh")]
    assert len(matches) == 1
    observed_line = matches[0]
    observed_code = backend.Network32.forward.__code__
    message_count = 0
    with (output/"python_frames.jsonl").open("x") as stream, (output/"actual_messages.jsonl").open("x") as message_stream:
        for seed in (65201,65203,65209):
            with np.load(ROOT/f"inputs/{seed}_hcsn.npz", allow_pickle=False) as z:
                params = {k:z["selected_"+k].astype(np.float32)
                          for k in ("input","bias","recurrent","readout","offset")}
            with np.load(ROOT/f"inputs/data_{seed}.npz", allow_pickle=False) as z:
                x = z["train_x"][:4].astype(np.float32)
            assert x.shape == (4,40,5)
            plain = make_model().forward(params, x)
            forward_count += 1
            obj = make_model()
            original_step, original_rate, original_solve = obj.step32, obj.rate32, backend.solve32
            tape, tick = {}, [0]
            def rate_observer(u):
                up, down = original_rate(u)
                tape["up"], tape["down"] = up.copy(), down.copy()
                return up, down
            def solve_observer(up, down, rhs):
                v = original_solve(up, down, rhs)
                tape["solved"] = v.copy()
                return v
            def step_observer(state, u):
                nonlocal output_count
                before = state.copy()
                result = original_step(state, u)
                assert np.all(np.isfinite(result)) and np.all(result >= 0)
                for episode in range(4):
                    for cell in range(8):
                        record = {"seed":seed,"episode":episode,"tick":tick[0],"cell":cell,
                            "drive":bits(u[episode,cell])[0],
                            "before":bits(before[episode,cell]),
                            "up":bits(tape["up"][episode,cell]),
                            "down":bits(tape["down"][episode,cell]),
                            "solved":bits(tape["solved"][episode,cell]),
                            "after":bits(result[episode,cell])}
                        stream.write(json.dumps(record, separators=(",",":"))+"\n")
                        output_count += 1
                tick[0] += 1
                return result
            obj.rate32, obj.step32, backend.solve32 = rate_observer, step_observer, solve_observer
            def line_observer(frame, event, arg):
                nonlocal message_count
                if event == "line" and frame.f_code is observed_code and frame.f_lineno == observed_line:
                    local = frame.f_locals
                    assert local["params"] is params and local["x"] is x
                    state, y, raw, t = local["state"], local["y"], local["raw"], local["t"]
                    assert y.shape == (4,24) and raw.shape == (4,8)
                    backend.require32(actual_messages=y,actual_raw=raw)
                    for episode in range(4):
                        for cell in range(8):
                            assert bits(state[episode,cell]) == before_index[(seed,episode,t,cell)]
                        message_stream.write(json.dumps({"seed":seed,"episode":episode,"tick":t,
                            "actual_y_bits":bits(y[episode]),"actual_raw_bits":bits(raw[episode]),
                            "source_line":observed_line},separators=(",",":"))+"\n")
                        message_count += 1
                return line_observer
            old_trace = sys.gettrace()
            assert old_trace is None, "isolated process must have no prior tracing hook"
            try:
                sys.settrace(line_observer)
                observed = obj.forward(params, x)
                forward_count += 1
            finally:
                sys.settrace(old_trace)
                backend.solve32 = original_solve
            assert tick[0] == 40
            for name in ("features","prediction","final_state"):
                assert np.array_equal(plain[name].view(np.uint32), observed[name].view(np.uint32)), name
            records.append({"seed":seed,"observer_bit_invariance":True,
                            "mass_error":observed["mass_error"],
                            "minimum_state":observed["minimum_state"],
                            "dtype":observed["dtype"],
                            "anchors":{"input_shape":list(x.shape),"input_bits":bits(x),
                                "parameters":{k:{"shape":list(v.shape),"bits":bits(v)} for k,v in params.items()},
                                "final_features_shape":list(observed["features"].shape),
                                "final_features_bits":bits(observed["features"]),
                                "final_prediction_bits":bits(observed["prediction"]),
                                "final_state_bits":bits(observed["final_state"])}})
    assert output_count == 3840 and message_count == 480
    prior_path = ROOT/"closedloop-capture01/CAPTURE_RESULT.json"
    assert sha(prior_path) == "747740bda2a0640c96d708fabb901215c79ec00091ed7eb9d6982d4a18c27fc5"
    prior = {r["seed"]:r["anchors"] for r in json.loads(prior_path.read_text())["records"]}
    assert all(r["anchors"] == prior[r["seed"]] for r in records)
    result = {"schema":"hepta.research.actual-hcsn-messages-capture.v1",
        "status":"complete","capture_source_sha256":sha(pathlib.Path(__file__)),
        "input_manifest_sha256":sha(ROOT/"INPUT_MANIFEST.json"),
        "backend_sha256":sha(ROOT/"upstream/backend.py"),
        "protocol_sha256":sha(WORK/"PROTOCOL.json"),
        "base_capture_anchors_sha256":sha(prior_path),
        "actual_message_rows":message_count,"actual_messages_sha256":sha(output/"actual_messages.jsonl"),
        "observation_line":observed_line,"base_anchors_bit_equal":True,
        "observation_method":"Python line trace reads actual forward y/raw locals after raw assignment; no source arithmetic edit or message recomputation",
        "python":sys.version,"executable":sys.executable,"platform":platform.platform(),
        "numpy":np.__version__,"scipy":scipy.__version__,
        "source_table_constructor_adapter":True,"arithmetic_source_modified":False,
        "observer_bit_invariance":True,"cell_steps":output_count,
        "existing_training_episodes":12,"fresh_episodes":0,"fits":0,
        "model_forward_calls":forward_count,"target_arrays_accessed":False,
        "frames_sha256":sha(output/"python_frames.jsonl"),
        "frames_bytes":(output/"python_frames.jsonl").stat().st_size,
        "elapsed_ns":time.perf_counter_ns()-start,"records":records}
    (output/"CAPTURE_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    assert result["frames_sha256"] == "34277247af37732fdcf637e6671d46c9be00e0692918cdfdc579176d46353230"
    print(json.dumps({"status":result["status"],"cell_steps":result["cell_steps"],"frames_sha256":result["frames_sha256"],"model_forward_calls":result["model_forward_calls"],"capture_source_sha256":result["capture_source_sha256"],"anchor_models":len(records),"target_arrays_accessed":False,
                      "message_rows":message_count,"message_sha256":result["actual_messages_sha256"],
                      "trace_lineno":observed_line,"base_anchors_equal":True}),flush=True)
if __name__ == "__main__":
    main()
