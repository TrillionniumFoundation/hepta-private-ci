#!/usr/bin/env python3
"""Encode eight fixed new images once; produce no generated output or quality."""
import argparse
import gc
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
from common import common_args, finite, guard, new_output, prepare, publish, read_json, save_npz, sha, verify_sources, write_json


def execute(args):
    started, cpu = time.perf_counter(), time.process_time()
    output = new_output(args, [args.asset_root.resolve(), args.prefix_root.resolve(),
                              args.finish_root.resolve(), args.images_root.resolve()])
    here = Path(__file__).resolve().parent
    result = {"schema": "muni-new8-encoding-v1", "complete": False, "failures": [],
              "generator_calls": 0, "quality_computed": False, "policy_fitted": False,
              "new_noise_draws": 0, "training_steps": 0, "fixed_images": 8}
    entered, completed = {"clip": 0, "encoder": 0}, {"clip": 0, "encoder": 0}
    handles, ctx, cm, em, clip, encoder = [], None, None, None, None, None
    targets, latent = {}, {}
    def alarm(signum, frame):
        raise TimeoutError("Frozen 300-second encoder phase limit")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(300)
    try:
        ctx = prepare(args, here)
        result["protocol_sha256"] = sha(here / "PROTOCOL.json")
        np, torch, Q = ctx["np"], ctx["torch"], ctx["Q"]
        from quality_components import import_exact
        old = import_exact(ctx["asset"] / "sources/run_quality.py", "new8_pinned_old_quality_helpers")
        config = ctx["admission"]["paths"]
        manifest = read_json(ctx["images"] / "MANIFEST.frozen.json")
        mean, std, stats = old.load_statistics(config["stats_root"])
        images, rows, prep_sha = old.load_images(ctx["images"] / "images", ctx["asset"] / "sources/upstream", manifest)
        if prep_sha != ctx["acquisition"]["official_preprocess_ast_sha256"]:
            raise AssertionError("Official preprocessing identity differs")
        for row, admitted in zip(rows, ctx["acquisition"]["rows"], strict=True):
            if any(row[name] != admitted[name] for name in ("name", "decoded_rgb_sha256", "preprocessed_sha256")):
                raise AssertionError("Acquired image or official transform bytes differ")
        targets.update(preprocessed_images=old.numpy_value(images),
                       original_mean=old.numpy_value(mean), original_std=old.numpy_value(std))
        result["images"] = rows
        result["preprocessing_ast_sha256"] = prep_sha
        result["statistics"] = stats
        def attach(model, name):
            def pre(module, values):
                guard(ctx, started, 300)
                if entered[name] != 0:
                    raise ValueError("Only one complete eight-image batch is admitted")
                entered[name] += 1
            def post(module, values, value):
                completed[name] += 1
                guard(ctx, started, 300)
            handles.extend((model.register_forward_pre_hook(pre), model.register_forward_hook(post)))
        clip, clip_binding = Q.load_clip_visual(config["clip_checkpoint"], ctx["asset"] / "sources/upstream", torch.device("cpu"))
        attach(clip, "clip")
        cm = Q.ClipMeter(clip)
        rng_clip = torch.get_rng_state().clone()
        raw = clip(images.to(dtype=clip.conv1.weight.dtype)).float()
        finite(raw, (8, 768))
        result["clip_ledger"] = cm.report()
        if result["clip_ledger"]["dense_mac"] != 648102150144:
            raise AssertionError("Actual frozen CLIP dense cost differs")
        after = Q.module_hashes(clip)
        before = {row["name"]: row["active_sha256"] for row in clip_binding["state_bindings"]}
        if after != before or not torch.equal(rng_clip, torch.get_rng_state()):
            raise AssertionError("CLIP weights or forward RNG changed")
        clip_binding["weights_unchanged"] = True
        write_json(output / "CLIP_BINDING.json", clip_binding)
        cm.close()
        cm = None
        for handle in handles:
            handle.remove()
        handles.clear()
        del clip, images
        clip = None
        gc.collect()
        target = (raw - mean) / std
        finite(target, (8, 768))
        targets.update(raw_clip_features=old.numpy_value(raw), standardized_target=old.numpy_value(target))
        models, space, definition = Q.load_muni(config, torch.device("cpu"))
        encoder = models["image_encoder_net"]
        del models
        gc.collect()
        before = Q.module_hashes(encoder)
        if len(before) != 28:
            raise AssertionError("All 28 actual encoder tensors must bind")
        attach(encoder, "encoder")
        em = Q.LinearMeter(encoder)
        rng_encoder = torch.get_rng_state().clone()
        encoded = encoder(target)
        finite(encoded, (8, 1, 1536))
        mu, logvar = space["split_posterior_features"](encoded, -2.)
        finite(mu, (8, 1, 768))
        finite(logvar, (8, 1, 768))
        latent.update(posterior_encoded=old.numpy_value(encoded), posterior_mean=old.numpy_value(mu),
                      posterior_logvar=old.numpy_value(logvar))
        if (em.calls, em.macs) != (1, 239075328):
            raise AssertionError("Actual encoder batch/cost differs")
        after = Q.module_hashes(encoder)
        if before != after or not torch.equal(rng_encoder, torch.get_rng_state()):
            raise AssertionError("Encoder weights or forward RNG changed")
        write_json(output / "ENCODER_BINDING.json", {"before": before, "after": after, "definition": definition})
        cohort_rows = []
        (output / "policy_inputs").mkdir()
        with np.load(ctx["original"] / "noises.npz", allow_pickle=False) as archive:
            for seed in (1011101, 1011102, 1011103):
                noise = torch.from_numpy(archive[f"seed{seed}__flow_noise"].copy())
                epsilon = torch.from_numpy(archive[f"seed{seed}__posterior_epsilon"].copy())
                finite(noise, (8, 1, 768))
                finite(epsilon, (8, 1, 768))
                latent[f"seed{seed}__posterior_epsilon"] = old.numpy_value(epsilon)
                for posterior in ("mean", "sampled"):
                    base = mu if posterior == "mean" else mu + torch.exp(logvar / 2) * epsilon
                    for condition in ("matched", "cyclic_shift_1"):
                        context = base if condition == "matched" else base[(torch.arange(8) + 1) % 8]
                        finite(context, (8, 1, 768))
                        identity = "cohort_" + str(len(cohort_rows)).zfill(3)
                        path = output / "policy_inputs" / (identity + ".npz")
                        save_npz(ctx, path, {"context_c": old.numpy_value(context), "initial_noise_z": old.numpy_value(noise)})
                        cohort_rows.append({"path_id": identity, "seed": seed, "posterior": posterior,
                                            "condition": condition, "input_file": str(path.relative_to(output)),
                                            "input_file_sha256": sha(path), "context_sha256": Q.tensor_sha(context),
                                            "initial_noise_sha256": Q.tensor_sha(noise)})
        save_npz(ctx, output / "EVALUATION_ONLY_TARGETS.npz", targets)
        save_npz(ctx, output / "ENCODER_AUDIT.npz", latent)
        write_json(output / "EVALUATION_ONLY_COHORTS.json", cohort_rows)
        write_json(output / "POLICY_INPUT_INDEX.json", [
            {name: row[name] for name in ("path_id", "input_file", "input_file_sha256", "context_sha256", "initial_noise_sha256")}
            for row in cohort_rows])
        result["encoder_ledger"] = em.report()
        verify_sources(ctx)
        guard(ctx, started, 300)
        result["complete"] = True
    except BaseException:
        result["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        for handle in handles:
            handle.remove()
        if cm is not None:
            result["partial_clip_events"] = cm.rows
            cm.close()
        if em is not None:
            result["encoder_ledger"] = em.report()
            em.close()
    result.update(entered_batches=entered, completed_batches=completed,
                  cpu_seconds=time.process_time() - cpu, wall_seconds=time.perf_counter() - started,
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    if result["complete"] and (entered != {"clip": 1, "encoder": 1} or completed != entered):
        result["complete"] = False
        result["failures"].append("Exact single-batch completed coverage differs")
    if result["wall_seconds"] > 300 or result["peak_rss_bytes"] > 4294967296:
        result["complete"] = False
        result["failures"].append("Final source resource bound exceeded")
    publish(output, result, started, 300)
    print(__import__("json").dumps({"complete": result["complete"], "entered": entered,
                                   "completed": completed, "quality_computed": False,
                                   "manifest_sha256": sha(output / "artifact-manifest.json")}), flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    common_args(parser)
    sys.exit(execute(parser.parse_args()))
