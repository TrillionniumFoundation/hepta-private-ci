"""Read saved native226 outputs only: no forward, features, CE, or fitting."""
import csv, json, math, struct
from pathlib import Path

ID = "p15-native226-fixed-sse-round0-d01ae8c518bc-v1"
NEW_PROFILE = "hepta.hcsn.reflected-network.p15.226parameter.upper-effective-gain.research.v1"
MASKS = [3, 3, 2, 3]

def check_outputs_v1(source, output, guard):
    source, output = Path(source), Path(output)
    checks = []
    summary = {"schema": "hepta.p15.native226.output-readback.v1",
               "scope": "saved bytes and recorded scalar results; no forward/solver/new CE",
               "native_forward_calls_added": 0, "status": "incomplete"}
    def check(name, condition):
        guard()
        checks.append({"name": name, "ok": bool(condition)})
        if not condition:
            raise ValueError(name)
    def finite_json(value):
        if isinstance(value, float):
            return math.isfinite(value)
        if isinstance(value, dict):
            return all(finite_json(v) for v in value.values())
        if isinstance(value, list):
            return all(finite_json(v) for v in value)
        return True
    def read_json(path):
        value = json.loads(path.read_bytes())
        check(str(path.relative_to(output)) + ": finite JSON", finite_json(value))
        return value
    def raw(path, expected_count=None):
        value = path.read_bytes()
        check(str(path.relative_to(output)) + ": f64 length",
              len(value) % 8 == 0 and
              (expected_count is None or len(value) == 8 * expected_count))
        check(str(path.relative_to(output)) + ": all finite",
              all(math.isfinite(v[0]) for v in struct.iter_unpack("<d", value)))
        return value
    def bits(values):
        return b"".join(struct.pack("<d", v) for v in values)
    def left_sum(values):
        total = 0.0
        for value in values:
            total += value
        return total
    try:
        # A failed native process may leave any durable prefix. No invented counts.
        if not (output / "RESULT.json").is_file():
            summary["reason"] = "native RESULT absent; only actual files/progress establish work"
            summary["native_failure"] = (
                read_json(output / "FAILED.json") if (output / "FAILED.json").is_file() else None)
            progress = output / "PROGRESS.jsonl"
            summary["saved_progress_complete_lines"] = (
                sum(line.endswith(b"\n") for line in progress.read_bytes().splitlines(keepends=True))
                if progress.is_file() else 0)
            return {"summary": summary, "checks": checks}
        result = read_json(output / "RESULT.json")
        invocation = read_json(output / "INVOCATION.json")
        parity = read_json(output / "PARITY_PASSED.json")
        check("experiment identities", result["experiment_id"] == invocation["experiment_id"] == ID)
        check("fixed masks and dimensions",
              invocation["selected_masks"] == MASKS and
              invocation["examples"] == 32 and invocation["steps"] == 80)
        check("no fitting or teacher generation",
              all(invocation[k] == 0 for k in
                  ("new_target_generation", "solver_calls", "body_vjp", "body_jvp")))
        check("new profile", invocation["new_profile"] == NEW_PROFILE)
        check("all original/embedding complete",
              result["baseline_examples"] == result["parity_examples"] == parity["examples"] == 32 and
              parity["zero_extension"] is True and
              parity["full_step_state_controls_features_bit_equal"] is True and
              parity["final_readout_bit_equal"] is True and
              parity["teacher_forced_rows_read"] is False)
        check("no native fatal failure", not (output / "FAILED.json").exists())

        baseline = raw(output / "BASELINE166.f64le", 166)
        embedded = raw(output / "EMBEDDED226.f64le", 226)
        edited = raw(output / "EDITED226.f64le", 226)
        selected = raw(output / "SELECTED92.f64le", 92)
        check("initializer bytes unchanged", baseline == (source / "inputs/INITIAL166.f64le").read_bytes())
        expected_selected = b"".join(
            (source / f"inputs/selected/cell_{cell}.f64le").read_bytes() for cell in range(4, 8))
        check("all 92 selected coefficients unchanged", selected == expected_selected)
        old_indices = []
        nonzero_terms = 0
        for u in range(4):
            indices = [24 + u, 48 + u] + list(range(52 + 4*u, 56 + 4*u)) + [36+2*u, 37+2*u]
            old_indices.extend(indices)
            theta = selected[23*u*8:23*(u+1)*8]
            for j, index in enumerate(indices):
                check(f"cell {u+4} original-coordinate {j} bits",
                      edited[8*index:8*(index+1)] == theta[8*j:8*(j+1)])
            check(f"cell {u+4} appended coefficients bits",
                  edited[(166+15*u)*8:(181+15*u)*8] == theta[8*8:])
            for j in (6, 7):
                gain = struct.unpack_from("<d", theta, j*8)[0]
                check(f"cell {u+4} gain {j-6} legal", gain >= 1e-8)
            nonzero_terms += sum(v[0] != 0.0 for v in struct.iter_unpack("<d", theta[8*8:]))
        frozen = [i for i in range(166) if i not in old_indices]
        check("exactly 134 fixed coordinates", len(set(old_indices)) == 32 and len(frozen) == 134)
        check("134 baseline/embedding/edited original coordinate bits",
              all(baseline[i*8:(i+1)*8] == embedded[i*8:(i+1)*8] == edited[i*8:(i+1)*8]
                  for i in frozen))
        check("embedding appended coefficients positive-zero bits", embedded[166*8:] == bytes(60*8))
        # Non-gain original upper values also retain the original numerical representation.
        check("embedding original non-gain bits",
              all(embedded[i*8:(i+1)*8] == baseline[i*8:(i+1)*8]
                  for i in range(166) if i not in range(36, 44)))

        roster_bytes = (source / "inputs/samples.u32le").read_bytes()
        roster = list(struct.iter_unpack("<II", roster_bytes))
        check("fixed roster", len(roster) == 32 and
              all(sample == (37*i+17) % 1000 and label < 10 for i, (sample, label) in enumerate(roster)))
        with (output / "PARITY.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        check("32 x 81 actual parity records", len(rows) == 2592)
        for i, row in enumerate(rows):
            position, tick = divmod(i, 81)
            check(f"parity record {i}",
                  int(row["position"]) == position and
                  int(row["sample"]) == roster[position][0] and
                  int(row["completed_tick"]) == tick and
                  row["initial_or_step_bits_equal"] == row["original_features_equal"] == "true")
        progress = [json.loads(x) for x in (output / "PROGRESS.jsonl").read_bytes().splitlines()]
        expected_progress = []
        for i in range(32):
            expected_progress += [("baseline_and_embedding_start", i),
                                  ("baseline_and_embedding_complete", i)]
        for i in range(32):
            expected_progress += [("edited_start", i), ("edited_complete_or_failed", i)]
        check("all parity before first edit and full prescribed call order",
              [(x.get("phase"), x.get("position")) for x in progress] == expected_progress)

        predictions = {"baseline": [], "edited": []}
        rows_out = []
        edited_steps = 0
        edited_initials = 0
        failures = 0
        lower_state_records = 0
        lower_control_records = 0
        clips = 0
        for position, (sample, label) in enumerate(roster):
            guard()
            base_dir = output / "baseline" / f"sample_{position:02}"
            edit_dir = output / "edited" / f"sample_{position:02}"
            base_state = raw(base_dir / "STATE.f64le", 81*8*50)
            base_control = raw(base_dir / "CONTROLS.f64le", 80*56)
            base_features = raw(base_dir / "UPPER_FEATURES.f64le", 80*4*23)
            base_dynamics = read_json(base_dir / "DYNAMICS.json")
            check(f"baseline {position}: observed counts",
                  base_dynamics["states_observed"] == 81 and base_dynamics["steps_observed"] == 80)
            status = read_json(edit_dir / "STATUS.json")
            n = status["completed_steps"]
            check(f"edited {position}: completed step integer", type(n) is int and 0 <= n <= 80)
            edit_state = raw(edit_dir / "STATE.f64le")
            edit_control = raw(edit_dir / "CONTROLS.f64le", n*56)
            edit_features = raw(edit_dir / "UPPER_FEATURES.f64le", n*4*23)
            edit_dynamics = read_json(edit_dir / "DYNAMICS.json")
            states = len(edit_state) // (8*50*8)
            check(f"edited {position}: state prefix shape",
                  len(edit_state) % (8*50*8) == 0 and
                  (states == n+1 or (states == n == 0)))
            check(f"edited {position}: observed prefix counts",
                  edit_dynamics["states_observed"] == states and edit_dynamics["steps_observed"] == n)
            check(f"edited {position}: successful status consistency",
                  status["status"] in ("complete", "failed") and
                  (status["status"] != "complete" or (n == 80 and states == 81)))
            if states:
                check(f"edited {position}: full initial bits",
                      edit_state[:8*50*8] == base_state[:8*50*8])
                edited_initials += 1
            check(f"edited {position}: lower state bits",
                  all(edit_state[t*3200:t*3200+1600] == base_state[t*3200:t*3200+1600]
                      for t in range(states)))
            lower_state_records += states
            offsets = [(0, 64)] + [(8*(16+8*k), 32) for k in range(5)]
            check(f"edited {position}: lower controls bits",
                  all(edit_control[t*448+start:t*448+start+length] ==
                      base_control[t*448+start:t*448+start+length]
                      for t in range(n) for start, length in offsets))
            lower_control_records += n
            check(f"edited {position}: full feature rows",
                  len(edit_features) == n*4*23*8 and len(base_features) == 80*4*23*8)
            edited_steps += n
            clips += edit_dynamics.get("p15_clipped_components", 0)
            pair = {"position": position, "sample": sample, "label": label,
                    "edited_status": status["status"], "edited_completed_steps": n}
            for group, directory, complete in (
                ("baseline", base_dir, True), ("edited", edit_dir, status["status"] == "complete")):
                if not complete:
                    failures += 1
                    check(f"edited {position}: no invented terminal",
                          not (directory / "PREDICTION.json").exists() and
                          not (directory / "FEATURES_AND_LOGITS.f64le").exists())
                    pair["edited_failure"] = status
                    continue
                pred = read_json(directory / "PREDICTION.json")
                values = raw(directory / "FEATURES_AND_LOGITS.f64le", 18)
                check(f"{group} {position}: final array bits",
                      values == bits(pred["features"] + pred["logits"]))
                check(f"{group} {position}: roster and profile",
                      pred["position"] == position and pred["sample"] == sample and
                      pred["label"] == label and
                      pred["profile"] == (NEW_PROFILE if group == "edited" else invocation["original_profile"]))
                check(f"{group} {position}: final dimensions",
                      len(pred["features"]) == 8 and len(pred["logits"]) == 10)
                best = 0
                for k in range(1, 10):
                    if pred["logits"][k] > pred["logits"][best]:
                        best = k
                check(f"{group} {position}: first-max correctness",
                      pred["correct"] is (best == label))
                check(f"{group} {position}: finite recorded CE", math.isfinite(pred["ce"]))
                if group == "edited":
                    check(f"edited {position}: status CE bits",
                          struct.pack("<d", status["ce"]) == struct.pack("<d", pred["ce"]))
                predictions[group].append(pred)
                pair[group + "_ce"] = pred["ce"]
                pair[group + "_correct"] = pred["correct"]
                pair[group + "_argmax"] = best
            if status["status"] == "complete":
                pair["edited_minus_baseline_ce"] = pair["edited_ce"] - pair["baseline_ce"]
            rows_out.append(pair)
        base_mean = left_sum(p["ce"] for p in predictions["baseline"]) / 32.0
        base_correct = sum(p["correct"] for p in predictions["baseline"])
        edited_count = len(predictions["edited"])
        edited_correct = sum(p["correct"] for p in predictions["edited"])
        check("recorded baseline mean/accuracy",
              base_mean == result["baseline_mean_ce"] and base_correct == result["baseline_correct"])
        check("all edit successes/failures retained",
              edited_count == result["edited_completed"] and failures == result["edited_failures"] and
              edited_count + failures == 32 and edited_correct == result["edited_correct"])
        if edited_count == 32:
            edit_mean = left_sum(p["ce"] for p in predictions["edited"]) / 32.0
            delta = edit_mean - base_mean
            positive = edit_mean < base_mean - 1e-10 and edited_correct >= base_correct
            check("complete mean/delta/predeclared classification",
                  result["status"] == "complete" and result["edited_mean_ce"] == edit_mean and
                  result["edited_minus_baseline_mean_ce"] == delta and
                  result["mean_ce_gate_and_nondecreasing_accuracy"] is positive)
        else:
            edit_mean = delta = None
            positive = False
            check("no survivors-only full-panel mean",
                  result["status"] == "complete_with_numerical_rejections" and
                  result["edited_mean_ce"] is None and result["edited_minus_baseline_mean_ce"] is None and
                  result["mean_ce_gate_and_nondecreasing_accuracy"] is False)
        ew, cw = result["embedding_work"], result["edited_work"]
        check("complete embedding work",
              ew == {"initial_attempts": 32, "initial_completed": 32, "step_attempts": 2560,
                     "steps_completed": 2560, "completed_feature_rows": 10240,
                     "completed_feature_products": 153600, "completed_extension_terms": 0})
        check("actual edited work and numerical-failure bounds",
              cw["initial_attempts"] == 32 and cw["initial_completed"] == edited_initials and
              cw["steps_completed"] == edited_steps and
              edited_steps <= cw["step_attempts"] <= edited_steps + failures and
              cw["completed_feature_rows"] == 4*edited_steps and
              cw["completed_feature_products"] == 60*edited_steps and
              cw["completed_extension_terms"] == nonzero_terms*edited_steps)
        check("source-defined counters",
              result["original_evidence_initial_states"] == 32 and
              result["baseline_feature_products"] == 153600 and
              result["lower_step_bit_checks"] == edited_steps and result["actual_p15_clip_count"] == clips)
        timings = read_json(output / "TIMING_SCOPES.json")
        check("timing scopes nonnegative",
              all(timings[k] >= 0.0 for k in timings if k.endswith("_seconds")))
        summary.update({
            "status": "passed", "native_status": result["status"],
            "baseline_mean_ce": base_mean, "baseline_correct": base_correct,
            "edited_mean_ce": edit_mean, "edited_minus_baseline_mean_ce": delta,
            "edited_correct": edited_correct, "edited_completed": edited_count,
            "edited_failures": failures, "predeclared_positive_observation": positive,
            "samples": rows_out,
            "saved_lower_state_bit_checks": lower_state_records,
            "saved_lower_control_bit_checks": lower_control_records,
            "actual_work": {
                "forward_attempts": 96, "forward_completed": 64+edited_count,
                "completed_network_steps": 5120+edited_steps,
                "initial_state_attempts_including_extra32": 128,
                "initial_states_completed_including_extra32": 96+edited_initials,
                "source_derived_completed_cell_law_updates": 8*(5120+edited_steps),
                "p15_feature_products_completed": 307200+60*edited_steps,
                "network_constructors": 3, "solver_calls": 0, "new_targets": 0,
                "body_vjp": 0, "body_jvp": 0,
                "failed_partial_step_internal_work": "unknown" if failures else "not applicable"},
            "inference_limit": "same exposed 32 samples; finite-horizon observation, no deployment or generalization claim"})
    except Exception as exc:
        summary["status"] = "failed"
        summary["error"] = type(exc).__name__ + ": " + str(exc)
    summary["checks"] = len(checks)
    summary["failed_checks"] = sum(not c["ok"] for c in checks)
    return {"summary": summary, "checks": checks}
