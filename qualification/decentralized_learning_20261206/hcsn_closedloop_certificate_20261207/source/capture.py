"""Observe the unmodified frozen NumPy FP32 methods on existing training rows."""
import hashlib, importlib.util, json, pathlib, platform, sys, time, types
import numpy as np
import scipy

ROOT = pathlib.Path(__file__).resolve().parents[1]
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
    output = ROOT/"closedloop-capture01"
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
    with (output/"python_frames.jsonl").open("x") as stream:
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
            try:
                observed = obj.forward(params, x)
                forward_count += 1
            finally:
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
    assert output_count == 3840
    result = {"schema":"hepta.research.original-population-capture.v1",
        "status":"complete","capture_source_sha256":sha(pathlib.Path(__file__)),
        "input_manifest_sha256":sha(ROOT/"INPUT_MANIFEST.json"),
        "backend_sha256":sha(ROOT/"upstream/backend.py"),
        "protocol_sha256":sha(ROOT/"PROTOCOL.json"),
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
    print(json.dumps({"status":result["status"],"cell_steps":result["cell_steps"],"frames_sha256":result["frames_sha256"],"model_forward_calls":result["model_forward_calls"],"capture_source_sha256":result["capture_source_sha256"],"anchor_models":len(records),"target_arrays_accessed":False}),flush=True)
if __name__ == "__main__":
    main()
