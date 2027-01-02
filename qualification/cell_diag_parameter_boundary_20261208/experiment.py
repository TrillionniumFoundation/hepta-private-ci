"""One frozen three-case parameter-boundary campaign on actual source operators."""
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
L = B = None
NAMES = ("__init__", "initial_state", "_step", "_head", "_coarsened_loss_and_gradient",
         "forward", "loss_and_grads", "fit_step")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
    return sha(raw)


def dump(path, value):
    return write(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def arrays(path, values):
    with path.open("xb") as stream:
        np.savez_compressed(stream, **values)


def model_state(model):
    return {prefix + name: value.copy() for prefix, group in
            (("p_", model.params), ("m_", model.m), ("v_", model.v)) for name, value in group.items()}


class Profile:
    def __init__(self):
        self.codes = {getattr(L.Model, name).__code__: name for name in NAMES}
        self.calls = {name: {"attempted": 0, "returned": 0, "nonnull_returned": 0} for name in NAMES}

    def __call__(self, frame, event, value):
        name = self.codes.get(frame.f_code)
        if name and event == "call":
            self.calls[name]["attempted"] += 1
        if name and event == "return":
            self.calls[name]["returned"] += 1
            self.calls[name]["nonnull_returned"] += value is not None

    def copy(self):
        return json.loads(json.dumps(self.calls))


def load_model(spec):
    model = L.Model(**spec["config"])
    with np.load(ROOT / "fixtures" / spec["id"] / "parameters.npz", allow_pickle=False) as values:
        model.params = {name: values[name].copy() for name in values.files}
    assert L.identity(model)[0] == spec["old_identity"] and model.parameter_count == 10
    return model


def gradients(raw):
    outer = json.loads(raw)
    proposal = json.loads(bytes.fromhex(outer["raw_gradient_proposal_hex"]))
    return {name: L.unpacked(value, tuple(value["shape"])) for name, value in proposal["gradients"].items()}, float.fromhex(proposal["loss_hex"])


def coordinate_layout(model):
    return [(name, index) for name in sorted(model.params) for index in np.ndindex(model.params[name].shape)]


def vector(values, coordinates):
    return np.array([values[name][index] for name, index in coordinates])


def assert_near(left, right, plan, *, finite_difference=False):
    tag = "fd" if finite_difference else "analytic"
    np.testing.assert_allclose(left, right, atol=plan["tolerances"][tag + "_atol"],
                               rtol=plan["tolerances"][tag + "_rtol"])


def refuse(label, code, call, old, model, profile, rows):
    snapshot, identity, counts = old.snapshot(), L.identity(model)[0], profile.copy()
    try:
        call()
    except L.Refusal as error:
        assert str(error) == code, (label, str(error), code)
    else:
        raise AssertionError("expected boundary refusal missing: " + label)
    assert old.snapshot() == snapshot and L.identity(model)[0] == identity and profile.copy() == counts
    rows.append({"id": label, "code": code, "origin_unchanged": True, "source_calls": 0})
    print(json.dumps({"event": "boundary_refused", **rows[-1]}), flush=True)


def stale_probe(model, old_h, old_e, observation, action, allowed, weights):
    """Deliberately invalid new-parameter derivative arm, never a proposal API."""
    state, (x, previous, n, alpha) = L.Model._step(model, observation, {"fast": old_h.copy()})
    owners = L.identity(model)[1]
    gate = (1-alpha)*(1-n*n)
    direct = np.concatenate(((gate[:, None, :]*x[:, :, None]).reshape(len(x), -1),
                             gate, (previous-n)*alpha*(1-alpha)), axis=1)
    e = old_e*alpha[owners] + direct
    logits, (features, hidden) = L.Model._head(model, state, action)
    loss, dl = L.Model._coarsened_loss_and_gradient(logits, allowed, weights)
    dh = (dl @ model.params["Wy"].T)*(1-hidden*hidden)
    teacher = (dh @ model.params["Wh"].T)[:, :model.h]
    values = {"Wh": features.T @ dh, "bh": dh.sum(axis=0), "Wy": hidden.T @ dl, "by": dl.sum(axis=0)}
    packed = (teacher[:, owners]*e).sum(axis=0)
    position = 0
    for name in ("Wx", "bx", "decay"):
        count = model.params[name].size
        values[name] = packed[position:position+count].reshape(model.params[name].shape)
        position += count
    return values, {"h": state["fast"], "e": e, "teacher": teacher, "alpha": alpha,
                    "expected_encoder_bias": (teacher[:, owners]*alpha[owners]*old_e).sum(axis=0)}, loss


def objective(model, inputs, old_h, mode):
    if mode == "replay":
        logits = model.forward(inputs["history"], inputs["action"])
    else:
        assert mode == "detach"
        state, _ = L.Model._step(model, inputs["history"][:, 1], {"fast": old_h.copy()})
        logits, _ = L.Model._head(model, state, inputs["action"])
    return L.Model._coarsened_loss_and_gradient(logits, inputs["allowed"], inputs["weights"])[0]


def finite_differences(model, inputs, old_h, coordinates, plan, output):
    result = {}
    with (output / "fd-events.jsonl").open("x") as journal:
        for mode in ("replay", "detach"):
            grids = []
            for grid, epsilon in enumerate(plan["finite_difference_relative_steps"]):
                values = []
                for name, index in coordinates:
                    original = float(model.params[name][index])
                    step = epsilon*max(1.0, abs(original))
                    observed = []
                    try:
                        for sign in (1, -1):
                            model.params[name][index] = original+sign*step
                            loss = objective(model, inputs, old_h, mode)
                            observed.append(loss)
                            journal.write(json.dumps({"mode": mode, "grid": grid, "parameter": name,
                                "index": index, "sign": sign, "step_hex": step.hex(),
                                "value_hex": float(model.params[name][index]).hex(), "loss_hex": loss.hex()})+"\n")
                            journal.flush()
                    finally:
                        model.params[name][index] = original
                    values.append((observed[0]-observed[1])/(2*step))
                grids.append(values)
                arrays(output / f"{mode}-fd-grid{grid:02}.npz", {"derivatives": np.array(values)})
            result[mode] = np.asarray(grids)
    return result


def run_case(spec, plan, profile):
    output = ROOT / "results" / spec["id"]
    output.mkdir()
    with np.load(ROOT / "fixtures" / "inputs.npz", allow_pickle=False) as raw:
        inputs = {name: raw[name].copy() for name in raw.files}
    old_model, model = load_model(spec), load_model(spec)
    old = L.DiagonalDerivativeTrace(old_model, spec["old_identity"], spec["sequence"], spec["rows"])
    old.advance(spec["sequence"], 0, spec["rows"], inputs["history"][:, 0])
    origin_bytes = old.snapshot()
    origin_digest = write(output / "origin.snapshot", origin_bytes)
    old_h, old_e = old.h, old.e
    arrays(output / "old_checkpoint.npz", model_state(old_model))
    before = model_state(model)
    arrays(output / "update_before.npz", before)
    update_loss, update_error = None, None
    try:
        if spec["update"] == "controlled_w_to_zero":
            model.params["Wx"][0, 0] = 0.0
        else:
            assert spec["update"] == "actual_fit"
            update_loss = model.fit_step(inputs["history"][:, :1], inputs["action"],
                        np.array([spec["training_allowed"]], dtype=bool),
                        lr=plan["learning_rate"], clip=plan["gradient_cap"], sample_weights=inputs["weights"])
    except Exception as error:
        update_error = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        after = model_state(model)
        arrays(output / "update_after.npz", after)
        dump(output / "update-execution.json", {"update": spec["update"], "loss": update_loss,
             "error": update_error, "step_before": 0, "step_after": model.steps})
    expected_steps = 0 if spec["update"] == "controlled_w_to_zero" else 1
    assert model.steps == expected_steps and old_model.steps == 0 and old.snapshot() == origin_bytes
    assert all(np.array_equal(value, model_state(old_model)[name]) for name, value in before.items())
    new_identity = L.identity(model)[0]
    dump(output / "actual_update.json", {"kind": spec["update"], "source_fit_calls": expected_steps,
         "step_before": 0, "step_after": model.steps, "loss": update_loss,
         "new_identity": new_identity, "new_identity_origin": "fixed after actual declared update and before boundary use"})
    encoder_equal = B.encoder_record(old_model) == B.encoder_record(model)
    assert encoder_equal == spec["encoder_bytes_equal"]
    head_keys = ("Wh", "bh", "Wy", "by")
    head_changed = any(before["p_"+name].tobytes() != after["p_"+name].tobytes() for name in head_keys)
    assert head_changed == (spec["update"] == "actual_fit")
    refusals = []
    history = inputs["history"][:, :1].copy()
    def cut(mode, **kw):
        return B.ParameterBoundaryTrace.cutover(old, model, new_identity, mode, origin_digest, **kw)
    if spec["negative_contracts"]:
        refuse("wrong_origin_commitment", "ORIGIN_COMMITMENT", lambda: B.ParameterBoundaryTrace.cutover(
            old, model, new_identity, B.BoundaryMode.DETACH, "0"*64), old, model, profile, refusals)
        refuse("wrong_new_version", "MODEL_VERSION", lambda: B.ParameterBoundaryTrace.cutover(
            old, model, spec["old_identity"], B.BoundaryMode.DETACH, origin_digest), old, model, profile, refusals)
        refuse("missing_boundary_mode", "BOUNDARY_MODE", lambda: cut(None), old, model, profile, refusals)
        refuse("replay_missing_history", "HISTORY_REQUIRED", lambda: cut(B.BoundaryMode.REPLAY), old, model, profile, refusals)
        refuse("replay_changed_history", "HISTORY_COMMITMENT", lambda: cut(B.BoundaryMode.REPLAY,
            history=history+1, expected_history_digest=plan["prefix_history_digest"]), old, model, profile, refusals)
        different = history+1
        refuse("replay_different_prefix", "HISTORY_PREFIX", lambda: cut(B.BoundaryMode.REPLAY,
            history=different, expected_history_digest=L.digest(L.canonical(L.packed(different)))), old, model, profile, refusals)
    if not encoder_equal:
        refuse("readout_rebind_encoder_changed:"+spec["id"], "ENCODER_CHANGED",
               lambda: cut(B.BoundaryMode.READOUT_ONLY), old, model, profile, refusals)
    modes = [("replay", B.BoundaryMode.REPLAY), ("detach", B.BoundaryMode.DETACH)]
    if encoder_equal:
        modes.append(("readout_only", B.BoundaryMode.READOUT_ONLY))
    arms, retained = {}, {}
    for name, mode in modes:
        bound = cut(mode, history=history, expected_history_digest=plan["prefix_history_digest"]) if name == "replay" else cut(mode)
        write(output / (name+"_initial.snapshot"), bound.snapshot())
        assert bound.global_ordinal == 1
        if name != "replay":
            assert bound.h.tobytes() == old_h.tobytes()
            assert (bound.e.tobytes() == old_e.tobytes()) if name == "readout_only" else (not np.count_nonzero(bound.e))
        bound.advance(1, spec["rows"], inputs["history"][:, 1])
        write(output / (name+"_terminal.snapshot"), bound.snapshot())
        retained[name] = {"h": bound.h, "e": bound.e}
        ticket = bound.freeze_terminal(spec["objective"], inputs["action"])
        raw = bound.teach(ticket, {"evidence_id": spec["objective"]["evidence_id"],
                                  "allowed": inputs["allowed"], "weights": inputs["weights"]})
        write(output / (name+".proposal"), raw)
        arms[name], loss = gradients(raw)
        assert json.loads(raw)["global_terminal_ordinal"] == 2
        retained[name]["loss"] = np.array(loss)
    stale, state, stale_loss = stale_probe(model, old_h, old_e, inputs["history"][:, 1],
                    inputs["action"], inputs["allowed"], inputs["weights"])
    arrays(output / "stale-probe.npz", {**state, **{"invalid_gradient_"+name: value for name, value in stale.items()}})
    assert_near(state["h"], retained["detach"]["h"], plan)
    assert_near(state["e"]-retained["detach"]["e"], old_e*state["alpha"], plan)
    observed_bias = np.concatenate([(stale[name]-arms["detach"][name]).ravel() for name in ("Wx", "bx", "decay")])
    assert_near(observed_bias, state["expected_encoder_bias"], plan)
    assert all(np.array_equal(stale[name], arms["detach"][name]) for name in head_keys)
    source_loss, bptt = model.loss_and_grads(inputs["history"], inputs["action"], inputs["allowed"], inputs["weights"])
    arrays(output / "source-bptt.npz", bptt)
    dump(output / "source-bptt.json", {"loss": source_loss, "scope": "fixed new checkpoint; complete recorded two-step history"})
    coordinates = coordinate_layout(model)
    assert_near(vector(arms["replay"], coordinates), vector(bptt, coordinates), plan)
    assert_near(retained["replay"]["loss"], source_loss, plan)
    if encoder_equal:
        assert retained["readout_only"]["h"].tobytes() == retained["replay"]["h"].tobytes()
        assert retained["readout_only"]["e"].tobytes() == retained["replay"]["e"].tobytes()
        assert_near(vector(arms["readout_only"], coordinates), vector(bptt, coordinates), plan)
        assert_near(vector(stale, coordinates), vector(bptt, coordinates), plan)
    else:
        assert state["h"][0, 0] > retained["replay"]["h"][0, 0]
        assert stale["by"][0] > bptt["by"][0]  # Same monotone head, different retained history state.
    if spec["update"] == "controlled_w_to_zero":
        for actual, expected in ((old_h[0, 0], 1/4), (old_e[0, 0], 3/8),
            (state["h"][0, 0], 1/8), (state["e"][0, 0], 11/16),
            (retained["detach"]["e"][0, 0], 1/2), (retained["replay"]["e"][0, 0], 3/4)):
            assert_near(actual, expected, plan)
        assert_near(bptt["Wx"][0, 0], -3/4, plan)
        assert stale_loss < source_loss  # Constructed signal-retention diagnostic only.
    grids = finite_differences(model, inputs, old_h, coordinates, plan, output)
    for name, fd in grids.items():
        for row in fd:
            assert_near(row, vector(arms[name], coordinates), plan, finite_difference=True)
    assert L.identity(model)[0] == new_identity and model.steps == expected_steps
    assert all(value.tobytes() == model_state(model)[name].tobytes() for name, value in after.items())
    if spec["negative_contracts"]:
        old.freeze_terminal(spec["objective"], inputs["action"])
        pending_digest = L.digest(old.snapshot())
        refuse("pending_ticket_keeps_old_version", "ORIGIN_PHASE", lambda: B.ParameterBoundaryTrace.cutover(
            old, model, new_identity, B.BoundaryMode.DETACH, pending_digest), old, model, profile, refusals)
    values = {"bptt": vector(bptt, coordinates), "stale_invalid": vector(stale, coordinates),
              "old_h": old_h, "old_e": old_e, **state}
    values.update({name+"_gradient": vector(value, coordinates) for name, value in arms.items()})
    values.update({name+"_fd": value for name, value in grids.items()})
    values.update({name+"_"+key: value for name, data in retained.items() for key, value in data.items()})
    arrays(output / "diagnostics.npz", values)
    dump(output / "coordinates.json", coordinates)
    return {"id": spec["id"], "completed": True, "passed": True, "encoder_bytes_equal": encoder_equal,
            "actual_fit_steps": expected_steps, "head_parameters_changed": head_changed,
            "coordinates": len(coordinates), "fd_target_evaluations": 2*2*len(coordinates)*len(plan["finite_difference_relative_steps"]),
            "max_replay_error_vs_source_bptt": float(np.max(np.abs(vector(arms["replay"], coordinates)-vector(bptt, coordinates)))),
            "max_stale_error_vs_source_bptt": float(np.max(np.abs(vector(stale, coordinates)-vector(bptt, coordinates)))),
            "max_fd_errors": {name: float(np.max(np.abs(value-vector(arms[name], coordinates)))) for name, value in grids.items()},
            "refusals": refusals, "new_independent_tasks": 0}


def main():
    global L, B
    plan = json.loads((ROOT / "PLAN.json").read_text())
    manifest = json.loads((ROOT / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
    for name, value in manifest["files"].items():
        assert sha((ROOT / name).read_bytes()) == value["sha256"], name
    sys.path.insert(0, str(ROOT / "vendor"))
    import diag_trace as trace_module
    import version_boundary as boundary_module
    L, B = trace_module, boundary_module
    output = ROOT / "results"; output.mkdir(exist_ok=False)
    profile, started = Profile(), time.perf_counter()
    rows = []
    sys.setprofile(profile)
    for spec in plan["cases"]:
        print(json.dumps({"event": "case_attempted", "id": spec["id"]}), flush=True)
        try:
            row = run_case(spec, plan, profile)
        except Exception as error:
            row = {"id": spec["id"], "completed": False, "passed": False,
                   "error": {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}}
        rows.append(row)
        dump(output / spec["id"] / "result.json", row)
        print(json.dumps({"event": "case_finished", "id": spec["id"], "passed": row["passed"]}), flush=True)
    sys.setprofile(None)
    counts = profile.copy()
    count_gate = all(counts[name]["attempted"] == counts[name]["returned"] == count
        and counts[name]["nonnull_returned"] == (0 if name == "__init__" else count)
        for name, count in plan["budget"]["source_calls"].items())
    refusals = [item["id"] for row in rows for item in row.get("refusals", [])]
    refusal_gate = sorted(refusals) == sorted(plan["refusal_cases"])
    report = {"schema": "hepta.diag-parameter-boundary.results.v1", "plan_sha256": sha((ROOT/"PLAN.json").read_bytes()),
              "attempted_cases": len(rows), "completed_cases": sum(row["completed"] for row in rows),
              "passed_cases": sum(row["passed"] for row in rows), "cases": rows, "source_calls": counts,
              "source_count_gate": count_gate, "refusal_gate": refusal_gate,
              "all_checks_passed": all(row["passed"] for row in rows) and count_gate and refusal_gate,
              "wall_s": time.perf_counter()-started, "maxrss_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "environment": {"python": sys.version, "numpy": np.__version__, "platform": platform.platform()},
              "new_independent_tasks": 0, "scope": "Three declared gradient objectives and exactly two source optimizer updates; no EVAL or adoption"}
    dump(output / "report.json", report)
    dump(output / "ARTIFACT_MANIFEST.json", {str(p.relative_to(output)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
         for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps({key: report[key] for key in ("attempted_cases", "completed_cases", "passed_cases", "all_checks_passed", "source_calls", "wall_s")}), flush=True)
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
