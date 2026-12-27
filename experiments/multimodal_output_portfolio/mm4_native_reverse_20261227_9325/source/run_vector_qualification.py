"""Single isolated MM4 live-vector qualification; original studies are read-only.

Checks a declared smooth, target-free terminal. This is not hard media quality,
an optimization trial, or a foundation encoder run. Every perturbed point
regenerates its physical/output graph and obtains fresh native contexts.
"""
from pathlib import Path
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
import resource
import shutil
import sys
import time
import traceback
import zipfile

OLD_SOURCE_SHA = "128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0"
PUBLIC_BINDING_SHA = "170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d"
STEPS = (2.0 ** -12, 2.0 ** -13)
ABS_TOL, REL_TOL = 5e-9, 2e-4


def raw_pin(path, cap=16 << 20):
    path = Path(path)
    before = path.stat()
    if path.is_symlink() or not path.is_file() or before.st_nlink != 1 or before.st_size > cap:
        raise ValueError("Bounded regular single-link actual file")
    raw = path.read_bytes()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("Input changed during read")
    return raw, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def stream_pin(path, cap):
    path = Path(path)
    before = path.stat()
    if path.is_symlink() or not path.is_file() or before.st_nlink != 1 or before.st_size > cap:
        raise ValueError("Bounded regular single-link archive")
    count, digest = 0, hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            count += len(chunk)
            digest.update(chunk)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("Archive changed during streaming readback")
    if count != before.st_size:
        raise ValueError("Incomplete archive readback")
    return {"bytes": count, "sha256": digest.hexdigest()}


def save(path, value):
    raw = canonical(value)
    with Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if Path(path).read_bytes() != raw:
        raise ValueError("Complete original write/readback")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check_sources(root, expected):
    raw, pin = raw_pin(root / "SOURCE_MANIFEST.json")
    if pin["sha256"] != expected:
        raise ValueError("Frozen source manifest differs")
    value = json.loads(raw)
    for name, target in value["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Confined source member")
        if raw_pin(root / name)[1] != target:
            raise ValueError("Source member changed: " + name)
    return pin


def main(args):
    started = time.monotonic()
    output = Path(args.output)
    output.mkdir(exist_ok=False)
    old = Path(args.parent_source)
    new = Path(__file__).resolve().parent
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (1150, 1200))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (3 << 30, 3 << 30))
    client = store = None
    error = result = None
    try:
        if shutil.disk_usage(output).free < 6 << 30:
            raise ValueError("Fixed 6 GiB free-disk admission")
        old_pin = check_sources(old, OLD_SOURCE_SHA)
        new_pin = check_sources(new, args.new_manifest)
        lock = json.loads((old / "bindings/ENVIRONMENT_LOCK.json").read_bytes())
        if raw_pin(lock["python"]["path"])[1] != {k: lock["python"][k] for k in ("bytes", "sha256")}:
            raise ValueError("Original Python binary differs")
        for value in lock["dependency_files"].values():
            if raw_pin(value["path"])[1] != {k: value[k] for k in ("bytes", "sha256")}:
                raise ValueError("Original selected numerical dependency differs")
        for name in ("vendor", "core", "research", "runner"):
            sys.path.insert(0, str(old / name))
        sys.path.insert(0, str(new))
        import numpy as np
        import modal_actuators as act
        import modal_execution as execution
        import modal_finite_table as table
        import modal_native_adapter as native
        import modal_path_budget as path_budget
        from modal_recording import Recorder, cost
        import modal_study as study
        import visible_modal_critic as critic
        import natural400_adaptive_actor_core as core
        from natural400_common import owned
        import text_block as text
        import mm4_inputs
        import mm4_restore
        import mm4_fees
        import qvi_batch as q
        import ndu_weighted_driver as driver
        from native_c0_client import NativeClient
        import mm4_live_reverse as live
        from vector_retention import Retention
        if np.__version__ != lock["numpy_version"] or sys.version.split()[0] != lock["version"]:
            raise ValueError("Pinned Python/NumPy version")
        binding_raw, binding_pin = raw_pin(args.input_binding)
        if binding_pin["sha256"] != PUBLIC_BINDING_SHA:
            raise ValueError("Actual development binding differs")
        binding = json.loads(binding_raw)
        admitted = mm4_inputs.admit_public_binding(binding, old)
        admitted_native = json.loads((old / "bindings/NATIVE_ORIGIN.json").read_bytes())["binding"]
        binary_pin = raw_pin(admitted_native["binary_path"])[1]
        if binary_pin != {"bytes": 593656, "sha256": admitted_native["binary_sha256"]}:
            raise ValueError("Exact original native executable")
        save(output / "ADMISSION.json", {"old_source": old_pin, "new_source": new_pin,
             "input_binding": binding_pin, "native": binary_pin, "episodes": ["P18_08", "P31_06"],
             "development_not_holdout": True, "targets_opened": 0,
             "source_and_input_admission_complete_before_science": True,
             "limits": {"wall_seconds": 1100, "cpu_soft_hard": [1150, 1200],
                        "memory_bytes": 2 << 30, "raw_evidence_bytes": 8 << 30,
                        "compressed_evidence_bytes": 2 << 30, "minimum_free_disk_bytes": 6 << 30}})
        store = Retention(output / "evidence")
        load_rec = Recorder(cost(decode=8), store.retain, max_calls=128)
        public = mm4_inputs.load_public(admitted, load_rec)
        original_base, kernel = mm4_restore.load(admitted, recorder=load_rec)
        store.snapshot("complete_original_input_load", {"public": public, "base": original_base,
                        "kernel": kernel, "ledger": load_rec.record()}, compare=True)
        source_id = args.new_manifest

        def pattern(shape, scale, offset):
            return owned(scale * np.sin(np.arange(math.prod(shape), dtype="<f8") + offset).reshape(shape))

        # Interior nonzero new controls exercise critic-to-state and actuator edges.
        probe = {
            "T_weight": pattern((4, 94, 16), .02, 1), "T_bias": pattern((4, 94), .02, 2),
            "numeric_weights": tuple(pattern((n, 18), .02, 3 + m) for m, n in enumerate((64, 256, 192))),
            "numeric_biases": tuple(pattern((n,), .02, 6 + m) for m, n in enumerate((64, 256, 192))),
            "drive": pattern((4, 5), .03, 9), "critic_weight": pattern((22, 5), .02, 10),
            "critic_bias": pattern((5,), .02, 11)}

        def direction(shape, offset):
            d = 1.0 + .5 * np.sin(np.arange(math.prod(shape), dtype="<f8") + offset).reshape(shape)
            return owned(d / np.linalg.norm(d))

        generator_direction = {
            "T_weight": direction(probe["T_weight"].shape, 12),
            "T_bias": direction(probe["T_bias"].shape, 13),
            "numeric_weights": tuple(direction(v.shape, 14 + m) for m, v in enumerate(probe["numeric_weights"])),
            "numeric_biases": tuple(direction(v.shape, 17 + m) for m, v in enumerate(probe["numeric_biases"]))}
        physical_direction = {"body": direction(original_base.body.shape, 20),
                              "drive": direction(probe["drive"].shape, 21)}
        critic_direction = {"weight": direction((22, 5), 22), "bias": direction((5,), 23)}
        embedding_direction = []
        for i, embedding in enumerate(public["embeddings"]):
            d = pattern(embedding.shape, 1., 24 + i)
            d = d - embedding * (np.sum(embedding * d, axis=2, keepdims=True)
                                 / np.sum(embedding * embedding, axis=2, keepdims=True))
            embedding_direction.append(owned(d / np.linalg.norm(d)))
        embedding_direction = tuple(embedding_direction)
        selection = []
        for packet in public["packets"]:
            modes = []
            positions = act.selected_positions(packet, 0, 0)
            modes.append(tuple(int(p) * 257 + c for p in positions for c in range(33, 127)))
            modes.extend(tuple(int(p) for p in act.selected_positions(packet, m, 0)) for m in (1, 2, 3))
            if any(not x for x in modes):
                raise ValueError("Four nonempty input-only output coordinate sets")
            selection.append(tuple(modes))
        terminal_definition = {"profile": "ndu.mm4.fixed-smooth-observed-coordinate-terminal.v1",
             "formula": "3/5 + (1/32) * sum_m mean(tanh(output_m[selected_missing_coordinates]))",
             "definition_not_hard_quality": True, "coefficient": "1/32", "offset": "3/5",
             "range_open_interval": ["19/40", "29/40"], "selection": selection,
             "selection_uses_only_observed_packet_masks": True,
             "never_reanchored_at_FD_points": True, "hard_targets_used": False}
        terminal_identity = hashlib.sha256(canonical(terminal_definition)).hexdigest()
        save(output / "PROTOCOL.json", {"terminal": terminal_definition, "terminal_identity": terminal_identity,
             "fd_steps": STEPS, "directions": ["generator", "physical", "critic", "embedding"],
             "absolute_tolerance": ABS_TOL, "relative_tolerance": REL_TOL,
             "nonzero_direction_threshold": 1e-11, "native_LINEARIZE_expected": 136,
             "native_VJP_expected": 8, "full_physical_graphs_expected": 17,
             "new_controls_are_declared_probe_not_saved_trained_B2": True,
             "original_base_23_blocks_at_centre": original_base.identity,
             "embedding_perturbations_are_fixed_tangent_directions_without_renormalization": True,
             "foundation_encoder_calls": 0, "hard_generation_calls": 0, "optimizer_steps": 0})
        store.snapshot("frozen_probe_and_all_directions", {"probe": probe,
                        "generator": generator_direction, "physical": physical_direction,
                        "critic": critic_direction, "embedding": embedding_direction}, compare=True)
        fee_source = hashlib.sha256((old / "bindings/ORIGINAL_T_FEE_CONTRACT.txt").read_bytes()).hexdigest()
        price = mm4_fees.policy(fee_source)
        fees = tuple(mm4_fees.per_row(p, price) for p in public["packets"])
        store.snapshot("fixed_original_fee_policy", {"price": price, "fees": fees})

        def terminal(i, key, frame):
            gradients, averages = [], []
            for m, row in enumerate(frame.output.rows):
                ids = np.asarray(selection[i][m], dtype=np.int64)
                t = np.tanh(row.reshape(-1)[ids])
                averages.append(float(np.mean(t)))
                bar = np.zeros(row.size, dtype="<f8")
                bar[ids] = (1.0 - t * t) / (32.0 * len(ids))
                gradients.append(owned(bar.reshape(row.shape)))
            value = F(3, 5) + sum((F.from_float(x) for x in averages), F()) / 32
            if not F(19, 40) < value < F(29, 40):
                raise ValueError("Declared bounded smooth terminal")
            return {"kind": "declared_smooth_terminal", "value": value,
                    "output_gradient": tuple(gradients), "output_identity": frame.output.identity,
                    "terminal_definition_identity": terminal_identity, "hard_gradient": False,
                    "real_expression_gradient_evaluated_in_F64": True}

        def make_owners(kind=None, delta=0.):
            base = original_base
            if kind == "physical":
                base = core.make_owner(base.input_weights, base.head_owner, base.initial_weights,
                    base.readout_weights, owned(base.body + delta * physical_direction["body"]),
                    base.adapter, base.driver_raw, base.actor_w, base.actor_b, actor_mass=base.actor_mass)
            get = lambda name: owned(probe[name] + (delta * generator_direction[name] if kind == "generator" else 0.))
            t = text.make_owner(base, get("T_weight"), get("T_bias"), beta=1., source_manifest_sha256=source_id)
            nw = tuple(owned(v + (delta * generator_direction["numeric_weights"][m] if kind == "generator" else 0.))
                       for m, v in enumerate(probe["numeric_weights"]))
            nb = tuple(owned(v + (delta * generator_direction["numeric_biases"][m] if kind == "generator" else 0.))
                       for m, v in enumerate(probe["numeric_biases"]))
            drive = owned(probe["drive"] + (delta * physical_direction["drive"] if kind == "physical" else 0.))
            owner = act.make_owner(base, t, nw, nb, drive, source_manifest_sha256=source_id, beta=1.)
            cw = owned(probe["critic_weight"] + (delta * critic_direction["weight"] if kind == "critic" else 0.))
            cb = owned(probe["critic_bias"] + (delta * critic_direction["bias"] if kind == "critic" else 0.))
            control = critic.make_owner(base, owner, cw, cb)
            embeds = tuple(owned(e + (delta * embedding_direction[i] if kind == "embedding" else 0.))
                           for i, e in enumerate(public["embeddings"]))
            return base, owner, control, embeds

        point_ledgers = []
        client = NativeClient(admitted_native, retain=store.native, before_compute=store.gate)
        adapter = native.ModalNativeAdapter(q, driver, client)

        def evaluate(label, kind=None, delta=0., reverse=False):
            base, owner, control, embeddings = make_owners(kind, delta)
            counts = tuple(len(act.selected_positions(p, 0, 0)) for p in public["packets"])
            expected = study.expected_work(counts)
            for name in ("serialize", "decode", "visible_check", "compose"):
                expected[name] = 0
            recorder = Recorder(expected, store.retain, max_calls=1024)
            store.snapshot(label + ".owners_and_inputs", {"base": base, "actuator": owner,
                           "critic": control, "embeddings": embeddings, "parameter_kind": kind,
                           "delta": delta, "expected_work": expected})
            rows = []
            for i, (embedding, packet) in enumerate(zip(embeddings, public["packets"])):
                before = dict(recorder.reserved)
                root = execution.prepare_root(base, owner, embedding, packet, recorder=recorder)
                common = execution.common_static(base, owner, packet, root, recorder=recorder)
                view = path_budget.view_from_actual_prefix(before, dict(recorder.reserved), counts[i])
                allowed = path_budget.allowed(view, counts[i])
                cr = recorder.call("vector.critic", cost(critic=1, scalar_multiply=115,
                    scalar_add=115, sigmoid=5), critic.forward, base, owner, control, packet, common["frame"], view)
                policy = recorder.call("vector.policy", cost(routing_policy=1), critic.soft_policy,
                                       cr, allowed, inverse_temperature=4.)
                statics = execution.static_subsets(base, owner, packet, common, recorder=recorder)
                frames = {("static", 15): statics[15]}
                for m in range(4):
                    for sign in (-1, 1):
                        frames[("paid", m, sign)] = execution.paid_branch(base, owner, packet,
                            common["frame"], kernel, m, sign, block_index=0, recorder=recorder)
                metadata = {"profile": "ndu.mm4.continuous-generated-row.v1", "point": label,
                    "row": i, "packet": packet.identity, "owner": owner.identity, "base": base.identity,
                    "critic": cr["identity"], "policy": policy["identity"], "root": root.identity,
                    "frames": [(list(k), v.identity) for k, v in frames.items()],
                    "hard_payloads_generated": False}
                rows.append({"packet": packet, "root": root, "common_static": common,
                    "frames": frames, "critic_return": cr, "policy_return": policy,
                    "identity": table._digest(metadata)})
            if recorder.failed or recorder.returned_work != expected or recorder.reserved != expected:
                raise ValueError("Exact actual continuous forward work matrix")
            tape = live.forward(base, owner, tuple(rows), fees, adapter, terminal,
                                terminal_definition_identity=terminal_identity, retain=store.live)
            bars = live.pullback(tape, retain=store.live) if reverse else None
            value = tape.context_value
            point = {"point": label, "kind": kind, "delta": delta, "objective": value,
                     "row_identities": [r["identity"] for r in rows], "base_identity": base.identity,
                     "actuator_identity": owner.identity, "critic_identity": control.identity,
                     "named_calls": len(recorder.rows), "work": recorder.returned_work,
                     "all_requests_returns_retained": all(r["return_retained"] for r in recorder.rows),
                     "native_LINEARIZE": 8, "native_VJP": 8 if reverse else 0}
            point_ledgers.append(point)
            store.snapshot(label + ".complete_point", {"point": point, "ledger": recorder.record()})
            save(output / (label + ".json"), point)
            print(json.dumps({"point": label, "objective": value, "elapsed": time.monotonic() - started}), flush=True)
            return value, bars

        centre, bars = evaluate("centre", reverse=True)
        p = bars["parameters"]
        dot = lambda a, b: float(np.sum(a * b))
        derivatives = {
            "generator": dot(p["text_weight"], generator_direction["T_weight"]) + dot(p["text_bias"], generator_direction["T_bias"])
                + sum(dot(p[k][m], generator_direction[k][m]) for k in ("numeric_weights", "numeric_biases") for m in range(3)),
            "physical": dot(p["body"], physical_direction["body"]) + dot(p["drive_raw"], physical_direction["drive"]),
            "critic": dot(p["critic_weight"], critic_direction["weight"]) + dot(p["critic_bias"], critic_direction["bias"]),
            "embedding": sum(dot(bars["rows"][i]["embedding"], embedding_direction[i]) for i in range(2))}
        save(output / "CENTRE_DERIVATIVES.json", {"derivatives": derivatives,
             "native_forward_calls": 8, "native_VJP_calls": 8,
             "terminal_definition_identity": terminal_identity})
        checks = []
        for kind in ("generator", "physical", "critic", "embedding"):
            for index, h in enumerate(STEPS):
                plus, _ = evaluate(kind + "_h%d_plus" % index, kind, h)
                minus, _ = evaluate(kind + "_h%d_minus" % index, kind, -h)
                fd = (plus - minus) / (2 * h)
                analytic = derivatives[kind]
                error_abs = abs(analytic - fd)
                tolerance = ABS_TOL + REL_TOL * max(abs(fd), abs(analytic))
                check = {"kind": kind, "h": h, "analytic": analytic, "finite_difference": fd,
                         "absolute_error": error_abs, "tolerance": tolerance,
                         "nonzero_analytic": abs(analytic) > 1e-11,
                         "passed": error_abs <= tolerance and abs(analytic) > 1e-11}
                checks.append(check)
                store.snapshot("finite_difference_check", check)
        client.close()
        if store.native_commands["LINEARIZE"] != 136 or store.native_commands["VJP"] != 8:
            raise ValueError("Exact fresh native call matrix")
        if store.native_commands != store.native_returns:
            raise ValueError("Every actual native request must return")
        if check_sources(old, OLD_SOURCE_SHA) != old_pin or check_sources(new, args.new_manifest) != new_pin:
            raise ValueError("Sources changed during run")
        result = {"schema": "ndu.mm4.live-vector-qualification.v1", "passed": all(x["passed"] for x in checks),
            "centre_objective": centre, "checks": checks, "fd_direction_count": 4,
            "fd_step_count_per_direction": 2, "perturbed_point_count": 16,
            "physical_graph_count": 17, "native_LINEARIZE": 136, "native_VJP": 8,
            "input_shape": [2, 4, 768], "original_base_parameter_words": 829287,
            "new_actuator_parameter_words": 16140, "new_critic_parameter_words": 115,
            "point_ledgers": point_ledgers, "terminal_identity": terminal_identity,
            "terminal_definition": terminal_definition,
            "scope": {"actual_original_development_inputs": True,
                "actual_original_base_owner_at_centre": True, "new_nonzero_controls_are_declared_probe": True,
                "every_FD_point_regenerates_full_graph": True, "native_handles_not_recovered_from_JSON": True,
                "fee_rules_and_positions_original": True, "old_continuation_box": [-.35, 1.],
                "new_terminal_gross_range": [.475, .725], "foundation_encoder_calls": 0,
                "foundation_encoder_weight_gradient_qualified": False, "hard_quality_gradient": False,
                "private_target_reads": 0, "new_hard_output_generation": 0,
                "unseen_generalization_claim": False, "global_optimality_claim": False,
                "optimizer_steps": 0, "automatic_adoption": False}}
        result["retention"] = store.finish()
        save(output / "RESULT.json", result)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        if client is not None and not client.closed:
            try:
                client.abort()
            except BaseException as abort_error:
                error["native_abort_error"] = repr(abort_error)
        if store is not None:
            try:
                error["retained_prefix"] = store.finish()
            except BaseException as retain_error:
                error["retention_final_error"] = repr(retain_error)
        save(output / "FAILED.json", error)
    passed = error is None and result is not None and result["passed"]
    status = {"passed": passed, "error": error, "wall_seconds": time.monotonic() - started,
              "resource_usage": list(resource.getrusage(resource.RUSAGE_SELF)),
              "no_automatic_retry": True, "old_outputs_untouched": True}
    save(output / "STATUS.json", status)
    archive_path = output.parent / (output.name + ".original.zip")
    members = []
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_STORED) as archive:
        for path in sorted(output.rglob("*")):
            if path.is_file():
                raw, pin = raw_pin(path, 3 << 30)
                name = str(path.relative_to(output))
                archive.writestr(name, raw)
                members.append({"name": name, **pin})
    with zipfile.ZipFile(archive_path) as archive:
        for item in members:
            raw = archive.read(item["name"])
            if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
                raise ValueError("Archive every-member readback")
    archive_pin = stream_pin(archive_path, 3 << 30)
    save(output.parent / (output.name + ".ARCHIVE_REPORT.json"),
         {"archive": {"path": str(archive_path), **archive_pin}, "members": members,
          "every_member_verified": True, "passed": passed})
    print(json.dumps({"passed": passed, "output": str(output), "archive": archive_pin,
                      "error": None if error is None else error["message"]}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--parent-source", required=True)
    parser.add_argument("--new-manifest", required=True)
    parser.add_argument("--input-binding", required=True)
    raise SystemExit(main(parser.parse_args()))
