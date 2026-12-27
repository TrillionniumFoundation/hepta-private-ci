"""Actual E6 reconstruction and derivative qualification; no optimizer or TEST."""
import gzip, hashlib, io, json, math, os, resource, signal, stat, sys, time, traceback, types
from pathlib import Path

def need(value, message):
    if not value:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def file_pin(path):
    digest, size = hashlib.sha256(), 0
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
            size += len(block)
    return {"bytes": size, "sha256": digest.hexdigest()}

def checked(path, expected):
    path = Path(path)
    need(stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink(), "ordinary frozen input")
    raw = path.read_bytes()
    need(pin(raw) == expected, "input identity: " + str(path))
    return raw

def installed_files(site):
    """Observed source/cache and mapped libraries, without claiming a full OS audit."""
    found = set()
    for module in list(sys.modules.values()):
        for attr in ("__file__", "__cached__"):
            value = getattr(module, attr, None)
            if isinstance(value, str):
                path = Path(value)
                if path.is_file() and path.resolve().is_relative_to(site):
                    found.add(path.resolve())
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(None, 5)
        if len(fields) == 6 and fields[5].startswith("/") and not fields[5].endswith(" (deleted)"):
            path = Path(fields[5])
            if path.is_file() and path.resolve().is_relative_to(site):
                found.add(path.resolve())
    need(len(found) < 4096, "loaded environment extent")
    return {str(path): file_pin(path) for path in sorted(found)}

def main():
    need(len(sys.argv) == 3 and sys.flags.isolated and sys.flags.dont_write_bytecode,
         "isolated normal startup and protocol digest required")
    here = Path(__file__).resolve().parent
    protocol_raw = (here / sys.argv[1]).read_bytes()
    need(hashlib.sha256(protocol_raw).hexdigest() == sys.argv[2], "frozen protocol")
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "hepta.e6-core-gauge-bridge.v2", "protocol schema")
    os.umask(0o077)
    lim = protocol["resources"]
    resource.setrlimit(resource.RLIMIT_CPU, tuple(lim["cpu_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS, (lim["as_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (lim["file_bytes"],) * 2)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("bridge alarm")))
    signal.alarm(lim["alarm_seconds"])
    out = here / "q1"
    out.mkdir(exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    counts = dict(numpy_predict_attempts=0, numpy_predict_returns=0,
                  torch_batch_attempts=0, torch_batch_returns=0,
                  torch_row_attempts=0, torch_row_returns=0,
                  matrix_exp_attempts=0, matrix_exp_returns=0,
                  backward_attempts=0, backward_returns=0,
                  jvp_attempts=0, jvp_returns=0, finite_difference_perturbations=0,
                  finite_scale_probes=0, optimizer_steps=0, TEST_reads=0, new_PMFs=0,
                  quality_evaluations=0, parent_file_writes=0)
    result = {"schema": "hepta.e6-core-gauge-bridge-result.v2", "passed": False,
              "phase": "preflight", "counts": counts, "protocol": pin(protocol_raw),
              "quality_admitted": False, "production_adoption": False}
    frozen, env_before, model, saved_parameters, old_matrix_exp = {}, {}, None, None, None
    parameter_bytes, initial_parameter_pin = None, None
    def save(name, value):
        raw = value if isinstance(value, bytes) else (
            json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        need(len(raw) <= lim["file_bytes"], "output file bound")
        with (out / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return pin(raw)
    try:
        for name, expected in protocol["inputs"].items():
            frozen[name] = checked(here / name, expected)
        need(file_pin(Path(sys.executable).resolve()) == protocol["interpreter"], "Python identity")
        need(list(sys.version_info[:3]) == [3, 11, 15], "Python version")
        need(not sys.flags.no_site, "normal site startup retained")
        need(all(os.environ.get(k) == "1" for k in protocol["thread_env"]), "requested threads")
        startup = {}
        for name in ("sitecustomize", "usercustomize"):
            module = sys.modules.get(name)
            if module is not None:
                filename = getattr(module, "__file__", None)
                need(isinstance(filename, str), "startup module source")
                startup[name] = {"path": filename, "identity": file_pin(filename)}
        for record in protocol["distribution_metadata"]:
            need(file_pin(record["path"]) == record["identity"], "distribution metadata")
        import numpy as np
        import torch
        need(np.__version__ == "2.3.5" and torch.__version__ == "2.9.1+cpu", "installed versions")
        site = Path(protocol["site"]).resolve()
        need(Path(np.__file__).resolve().is_relative_to(site)
             and Path(torch.__file__).resolve().is_relative_to(site), "environment prefix")
        need(file_pin(np._core._multiarray_umath.__file__) == protocol["numpy_core"], "NumPy binary")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        env_before = installed_files(site)
        save("ENVIRONMENT_BEFORE.private.json", env_before)
        save("ENVIRONMENT_CONTEXT.private.json", {
            "python": sys.version, "prefix": sys.prefix, "numpy": np.__version__,
            "torch": torch.__version__, "startup_modules": startup,
            "torch_threads": torch.get_num_threads(),
            "torch_interop_threads": torch.get_num_interop_threads(),
            "numpy_threadpool_count_measured": False})
        loader = types.ModuleType("e6_original_loader")
        exec(compile(frozen["original_loader.py"], "original_loader.py", "exec"), loader.__dict__)
        raw_sources = {Path(name).name: raw for name, raw in frozen.items() if name.startswith("source/")}
        Actor, Policy, kernel = loader.load_original(np, torch, raw_sources)
        artifact = json.loads(gzip.decompress(frozen["inputs/checkpoint.json.gz"]))
        world = json.loads(gzip.decompress(frozen["inputs/train_world0000.json.gz"]))
        need(artifact["family"] == "renewal" and artifact["parameter_count"] == 4332
             and artifact["head_dimensions"] == [85, 48, 4], "original E6 architecture")
        states, public, masks = world["states"], world["public"], world["masks"]
        need(len(states) == protocol["world_states"] and "/train/iid/0" in public["id"], "fixed TRAIN")
        with np.load(io.BytesIO(frozen["inputs/train_world0000.npz"]), allow_pickle=False) as archive:
            parent4, parent_actions = archive["parent4"].copy(), archive["e6_actions"].copy()
        need(parent4.shape == (len(states), 4) and parent_actions.shape == (len(states),), "cache shape")
        actor, model = Actor(artifact), Policy("renewal", artifact["fit"], artifact["confusion"], n_grid=31)
        with torch.no_grad():
            for layer, weight, bias in ((model.head1, "w1", "b1"), (model.head2, "w2", "b2")):
                layer.weight.copy_(torch.tensor(artifact["network"][weight], dtype=torch.float64))
                layer.bias.copy_(torch.tensor(artifact["network"][bias], dtype=torch.float64))
            model.core.raw.copy_(torch.tensor(artifact["core"]["raw"], dtype=torch.float64))
        need(sum(p.numel() for p in model.parameters()) == 4332, "complete parameters")
        saved_parameters = {name: value.detach().clone() for name, value in model.named_parameters()}
        parameter_bytes = lambda: b"".join(value.detach().numpy().astype("<f8").tobytes()
                                           for _, value in model.named_parameters())
        initial_parameter_pin = pin(parameter_bytes())
        result["restored_parameters"] = initial_parameter_pin
        old_matrix_exp = torch.matrix_exp
        def observed_exp(*args, **kwargs):
            counts["matrix_exp_attempts"] += 1
            value = old_matrix_exp(*args, **kwargs)
            counts["matrix_exp_returns"] += 1
            return value
        torch.matrix_exp = observed_exp
        def forward(rows):
            counts["torch_batch_attempts"] += 1
            counts["torch_row_attempts"] += len(rows)
            value = model.forward_rows(rows)
            counts["torch_batch_returns"] += 1
            counts["torch_row_returns"] += len(rows)
            return value
        rows_all = [{"public": public, "state": state} for state in states]
        selected_indices = [(i * (len(states) - 1)) // 15 for i in range(16)]
        rows = [rows_all[i] for i in selected_indices]
        save("PROBE_INDICES.json", selected_indices)
        result["phase"] = "reconstruct_original"
        table_errors, generator_errors = [], []
        with torch.no_grad():
            for drive in (-1, 0, 1):
                actual = model.core.generator(drive, 1.).numpy()
                reference = np.asarray(artifact["core"]["generators"][str(drive)])
                generator_errors.append(float(np.max(np.abs(actual-reference))))
            for table in artifact["core"]["tables"]:
                actual = model.core.transition(table["dt"], table["drive"], 1.).numpy()
                table_errors.append(float(np.max(np.abs(actual-np.asarray(table["matrix"])))))
            original = []
            for state in states:
                counts["numpy_predict_attempts"] += 1
                original.append(actor.predict(public, state))
                counts["numpy_predict_returns"] += 1
            full = forward(rows_all)
        nq = np.asarray([x["q"] for x in original], dtype="<f8")
        no = np.asarray([[*x["q"][1:4], x["logit"]] for x in original], dtype="<f8")
        tq = full["q"].detach().numpy()
        to = np.column_stack((tq[:, 1:4], full["logit"].detach().numpy()))
        legal = np.asarray(masks, dtype=bool)
        na, ta = (np.argmax(np.where(legal, value, -np.inf), axis=1) for value in (nq, tq))
        comparison = {
            "states": len(states),
            "numpy_parent_output_word_differences": int(np.count_nonzero(no.view("<u8") != parent4.view("<u8"))),
            "numpy_parent_action_differences": int(np.count_nonzero(na != parent_actions)),
            "torch_parent_action_differences": int(np.count_nonzero(ta != parent_actions)),
            "generator_max_abs": max(generator_errors), "table_max_abs": max(table_errors),
            "scores_max_abs": float(np.max(np.abs(tq-nq))),
            "output4_max_abs": float(np.max(np.abs(to-no))),
            "mass_max_abs": float(np.max(np.abs(full["mass"].numpy()-np.asarray([x["mass"] for x in original])))),
            "bank_max_abs": float(np.max(np.abs(full["bank"].numpy()-np.asarray([x["bank"] for x in original])))),
            "not_a_global_float_equivalence_proof": True}
        save("RECONSTRUCTION.json", comparison)
        arrays = io.BytesIO()
        np.savez_compressed(arrays, numpy_q=nq, torch_q=tq, numpy_output4=no, torch_output4=to,
                            numpy_actions=na, torch_actions=ta)
        save("RECONSTRUCTION.npz", arrays.getvalue())
        need(comparison["numpy_parent_output_word_differences"] == 0
             and comparison["numpy_parent_action_differences"] == 0
             and comparison["torch_parent_action_differences"] == 0, "parent execution identity")
        need(all(comparison[k] <= protocol["reconstruction_abs_tolerance"] for k in
                 ("generator_max_abs", "table_max_abs", "scores_max_abs", "output4_max_abs", "mass_max_abs", "bank_max_abs")),
             "frozen reconstruction tolerance")
        qweights = torch.tensor([0., 1/7, -2/7, 3/7, 4/7, -5/7], dtype=torch.float64)
        mweights = torch.arange(33, dtype=torch.float64).square()/1024
        bweights = torch.arange(1, 10, dtype=torch.float64)/16
        def scalar_probe():
            outputs = forward(rows)
            return ((outputs["q"]*qweights).sum(-1)
                    + .125*(outputs["mass"]*mweights).sum(-1)
                    + .0625*(outputs["bank"]*bweights).sum(-1)
                    + .03125*outputs["logit"]).mean()
        result["phase"] = "complete_chain_derivatives"
        model.zero_grad(set_to_none=True)
        value = scalar_probe()
        counts["backward_attempts"] += 1
        value.backward()
        counts["backward_returns"] += 1
        need(all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in model.parameters()),
             "finite complete parameter gradients")
        params = dict(model.named_parameters())
        coordinates = [("core.raw", i) for i in range(8)] + [
            ("head1.weight", 0), ("head1.bias", 0), ("head2.weight", 0), ("head2.bias", 3)]
        derivative_records = []
        for name, index in coordinates:
            parameter = params[name]
            old = saved_parameters[name].reshape(-1)[index]
            analytic = float(parameter.grad.reshape(-1)[index])
            for step in protocol["difference_steps"]:
                answers = []
                for sign in (1, -1):
                    with torch.no_grad():
                        parameter.reshape(-1)[index].copy_(old+sign*step)
                        counts["finite_difference_perturbations"] += 1
                        answers.append(float(scalar_probe()))
                        parameter.reshape(-1)[index].copy_(old)
                difference = (answers[0]-answers[1])/(2*step)
                bound = protocol["derivative_abs_tolerance"]+protocol["derivative_rel_tolerance"]*abs(analytic)
                derivative_records.append({"parameter": name, "index": index, "step": step,
                    "analytic": analytic, "central_difference": difference,
                    "abs_error": abs(analytic-difference), "bound": bound,
                    "passed": abs(analytic-difference) <= bound})
        save("DERIVATIVES.json", derivative_records)
        need(len(derivative_records) == 24 and all(x["passed"] for x in derivative_records),
             "frozen finite-difference checks")
        with torch.no_grad():
            raw = model.core.raw.detach().clone()
            physics = model.core.physical()
            b, diffusion, gain, bias = [float(physics[k]) for k in ("boundary", "diffusion", "gain", "drift_bias")]
            sig0, sig1 = float(torch.sigmoid(raw[0])), float(torch.sigmoid(raw[1]))
            db, ds = .4*sig0*(1-sig0), .45*sig1*(1-sig1)
            dg, dd = .9*(1-math.tanh(float(raw[2]))**2), .2*(1-math.tanh(float(raw[3]))**2)
            tangent = torch.tensor([1., diffusion*db/(b*ds), gain*db/(b*dg),
                                    bias*db/(b*dd), 0., 0., 0., 0.], dtype=torch.float64)
        def generator_stack(raw_value):
            physics = kernel["physical_from_raw"](raw_value)
            values = []
            for drive in (-1, 0, 1):
                law = dict(physics)
                law["drift"] = physics["drift_bias"]+physics["gain"]*drive
                values.append(kernel["generator_from_physical"](law, 31))
            return torch.stack(values)
        counts["jvp_attempts"] += 1
        _, jvp = torch.autograd.functional.jvp(generator_stack, raw, tangent, create_graph=False, strict=True)
        counts["jvp_returns"] += 1
        derivative_dot = float((model.core.raw.grad*tangent).sum())
        gauge = {"tangent": tangent.tolist(), "generator_jvp_max_abs": float(jvp.abs().max()),
                 "scalar_probe_directional_derivative": derivative_dot,
                 "jvp_internal_reverse_passes_not_independently_counted": True,
                 "finite_scale_checks": []}
        need(gauge["generator_jvp_max_abs"] <= protocol["gauge_jvp_abs_tolerance"]
             and abs(derivative_dot) <= protocol["gauge_score_derivative_abs_tolerance"],
             "gauge directional identity")
        baseline_q = tq[selected_indices]
        for scale in protocol["finite_scales"]:
            vals = ((scale*b-.8)/.4, (scale*diffusion-.35)/.45, scale*gain/.9, scale*bias/.2)
            need(0 < vals[0] < 1 and 0 < vals[1] < 1
                 and -1 < vals[2] < 1 and -1 < vals[3] < 1, "fixed gauge probe in original chart")
            changed = raw.clone()
            changed[:4] = torch.tensor([math.log(vals[0])-math.log1p(-vals[0]),
                math.log(vals[1])-math.log1p(-vals[1]), math.atanh(vals[2]), math.atanh(vals[3])],
                dtype=torch.float64)
            with torch.no_grad():
                model.core.raw.copy_(changed)
                counts["finite_scale_probes"] += 1
                q = forward(rows)["q"].numpy()
                model.core.raw.copy_(raw)
            actions = np.argmax(np.where(legal[selected_indices], q, -np.inf), axis=1)
            gauge["finite_scale_checks"].append({
                "scale": scale, "score_max_abs": float(np.max(np.abs(q-baseline_q))),
                "action_differences": int(np.count_nonzero(actions != ta[selected_indices])),
                "changed_raw_words": int(np.count_nonzero(changed.numpy().view("<u8") != raw.numpy().view("<u8")))})
        save("GAUGE.json", gauge)
        need(all(x["score_max_abs"] <= protocol["reconstruction_abs_tolerance"]
                 and x["action_differences"] == 0 for x in gauge["finite_scale_checks"]),
             "finite gauge probes")
        need(pin(parameter_bytes()) == initial_parameter_pin, "probe parameter words restored")
        completed_counts = {
            "numpy_original_predict": counts["numpy_predict_returns"],
            "torch_batch": counts["torch_batch_returns"],
            "torch_rows": counts["torch_row_returns"],
            "matrix_exp": counts["matrix_exp_returns"],
            "direct_backward": counts["backward_returns"],
            "jvp_API": counts["jvp_returns"],
            "jvp_internal_reverse_passes": "not independently counted",
            "finite_difference_perturbations": counts["finite_difference_perturbations"],
            "derivative_comparisons": len(derivative_records),
            "finite_gauge_probes": counts["finite_scale_probes"],
            "optimizer_steps": counts["optimizer_steps"],
            "TEST_reads": counts["TEST_reads"], "new_PMFs": counts["new_PMFs"]}
        need(completed_counts == protocol["planned_completed_counts"], "complete fixed operation menu")
        need(all(counts[prefix+"_attempts"] == counts[prefix+"_returns"] for prefix in
                 ("numpy_predict", "torch_batch", "torch_row", "matrix_exp", "backward", "jvp")),
             "all attempted functional operations returned")
        result.update(parameter_words_restored=True, completed_counts=completed_counts,
                      phase="complete", passed=True)
    except BaseException as error:
        result.update(passed=False, error_type=type(error).__name__, error=str(error))
        save("FAILURE.txt", traceback.format_exc().encode())
    finally:
        try:
            if model is not None and saved_parameters is not None:
                with torch.no_grad():
                    for name, value in model.named_parameters():
                        value.copy_(saved_parameters[name])
                need(parameter_bytes is not None and initial_parameter_pin is not None,
                     "saved parameter identity initialized")
                restored = pin(parameter_bytes()) == initial_parameter_pin
                result["parameter_words_restored_after_finally"] = restored
                need(restored, "final restoration identity")
        except BaseException as error:
            result.update(passed=False, restoration_error=type(error).__name__+": "+str(error))
        finally:
            if old_matrix_exp is not None:
                torch.matrix_exp = old_matrix_exp
        try:
            need((here/sys.argv[1]).read_bytes() == protocol_raw, "protocol after")
            for name, raw in frozen.items():
                need((here/name).read_bytes() == raw, "source/input after: "+name)
            for path, expected in env_before.items():
                need(file_pin(path) == expected, "loaded environment after: "+path)
            if env_before:
                env_after = installed_files(site)
                save("ENVIRONMENT_AFTER.private.json", env_after)
                result["new_late_imported_files_recorded"] = len(set(env_after)-set(env_before))
            need(file_pin(Path(sys.executable).resolve()) == protocol["interpreter"], "Python after")
            for record in protocol["distribution_metadata"]:
                need(file_pin(record["path"]) == record["identity"], "distribution metadata after")
            result["all_frozen_inputs_and_before_loaded_files_unchanged"] = True
        except BaseException as error:
            result.update(passed=False, after_error=type(error).__name__+": "+str(error))
        result["wall_seconds_before_final_write"] = time.monotonic()-start
        result["CPU_seconds_before_final_write"] = time.process_time()-cpu
        result["peak_rss_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["limits"] = {name: list(resource.getrlimit(number)) for name, number in
                            (("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS), ("FSIZE", resource.RLIMIT_FSIZE))}
        signal.alarm(0)
        save("RESULT.json", result)
    print(json.dumps({"passed": result["passed"], "phase": result["phase"],
                      "result": file_pin(out/"RESULT.json"), "counts": counts}, sort_keys=True))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
