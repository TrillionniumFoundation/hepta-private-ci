"""Independent recovery validation: actual authored tensors -> HIA patch -> HIA forward.
This does not recreate lost test evidence or claim task generalization.
"""
import argparse
from fractions import Fraction
import importlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import numpy as np

if __package__:
    from .native_bayes_q30 import Q16, Q30, encode_config, encode_state, identity
    from .native_f32_patch_adapter import pack_patch
else:
    from native_bayes_q30 import Q16, Q30, encode_config, encode_state, identity
    from native_f32_patch_adapter import pack_patch

OBSERVATIONS = [1, 1, 1, -1, -1, 1, -1, -1, -1, 1, 1, -1, 1, -1, 1, 1]


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n")


def sources(path):
    return {str(p.relative_to(path)): identity(p.read_bytes()) for p in sorted(path.rglob("*"))
            if p.is_file() and p.suffix in (".py", ".hepta", ".md")}


def exact_profile(model, flat):
    k = len(model.prior)
    ps, hs = [], []
    for i in range(k):
        p, h = float(model.emission[i, 1, 0]), float(model.transition[i, 0, 1])
        pq, hq = p*Q16, h*Q16
        if not pq.is_integer() or not hq.is_integer():
            raise ValueError("actual tensor is not exact Q16")
        pq, hq = int(pq), int(hq)
        if not 0 < pq < Q16 or not 0 <= hq <= Q16//2:
            raise ValueError("actual tensor is outside native probability profile")
        if not np.array_equal(model.transition[i], np.array([[1-h, h], [h, 1-h]], dtype="<f4")):
            raise ValueError("symmetric native transition required")
        if not np.array_equal(model.emission[i], np.array([[1-p, p], [p, 1-p]], dtype="<f4")):
            raise ValueError("symmetric native emission required")
        ps.append(pq)
        hs.append(hq)
    readout = np.zeros((2, 2*k), dtype="<f4")
    readout[0, ::2], readout[1, 1::2] = 1, 1
    if not np.array_equal(model.readout, readout):
        raise ValueError("canonical latent-sum readout required")
    priors = [Fraction(float(x)) for x in model.prior.ravel()]
    total = sum(priors)
    initial = [int(x*Q30//total) for x in priors]
    if sum(initial) <= 0:
        raise ValueError("prior vanished in Q30 conversion")
    config = encode_config(ps, hs)
    genesis = encode_state(initial[::2], initial[1::2])
    return dict(model_id=model.identity, flat_f32=identity(flat),
        derivation="exact Q16 actual tensor extraction; exact rational prior normalization then floor",
        p_q16=ps, h_q16=hs, p_tensor="emission[:,1,0]", h_tensor="transition[:,0,1]",
        config=identity(config), config_hex=config.hex(), genesis=identity(genesis), genesis_hex=genesis.hex(),
        genesis_mass_deficit_units=Q30-sum(initial), canonical_readout_verified=True)


def f64_trace(model):
    state, rows = model.initial(), []
    for observation in OBSERVATIONS:
        state, evidence = model.step(observation, state)
        rows.append(dict(cursor=state.cursor, joint=state.joint.ravel().tolist(),
                         outputs=model.outputs(state).tolist(), evidence=evidence))
    return rows


def stage(name, here, out, hepta, work):
    command = [sys.executable, "-B", str(here/"native_worker.py"), name,
               "--hepta-root", str(hepta), "--output", str(out), "--workdir", str(work)]
    result = subprocess.run(command, cwd=out, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                            text=True, capture_output=True)
    (out/(name+"_stdout.log")).write_text(result.stdout)
    (out/(name+"_stderr.log")).write_text(result.stderr)
    save(out/(name+"_process.json"), dict(command=command, cwd=str(out), returncode=result.returncode,
        import_policy="fresh subprocess plus explicit Hepta alias; no fallback"))
    if result.returncode:
        raise RuntimeError(name+" native stage failed; see "+str(out/(name+"_stderr.log")))
    return json.loads(result.stdout)


def main(args):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("explicit Linux x86-64 qualification only")
    here = Path(__file__).resolve().parent
    root = here.parents[2]
    hepta = Path(args.hepta_root).resolve(strict=True)
    frozen = root/"tools/hcsn/numeric_belief_20261231"
    before = sources(frozen)
    sys.path.insert(0, str(root))
    compiler = importlib.import_module("tools.hcsn.numeric_belief_20261231.compiler")
    if Path(compiler.__file__).resolve() != frozen/"compiler.py":
        raise RuntimeError("numeric compiler resolved outside declared project")
    from tools.hcsn.numeric_belief_20261231.model import Belief, RUNTIME_ID
    out, work = Path(args.output).resolve(), Path(args.workdir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(p.name != "kernel_qualification" for p in out.iterdir()):
        raise ValueError("integration output already contains an earlier attempt")
    work.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    base, authored = compiler.compile_bank()
    candidate, edits = base, []
    for index in (3, 7, 11):
        candidate, edit = compiler.replace_component(candidate, index, hazard=.25)
        edits.append(edit)
    old, wanted = compiler.flat_weights(base), compiler.flat_weights(candidate)
    if old.size != 168 or authored["f32_parameter_count"] != 168:
        raise AssertionError("expected 168 authored F32 parameters")
    ob, nb = old.view("<u4"), wanted.view("<u4")
    indices = np.flatnonzero(ob != nb).tolist()
    if indices != [36, 37, 38, 39, 52, 53, 54, 55, 68, 69, 70, 71]:
        raise AssertionError("unexpected edited word coordinates")
    records = [(i, int(ob[i]), int(nb[i])) for i in indices]
    (out/"base.f32").write_bytes(old.tobytes())
    (out/"expected_candidate.f32").write_bytes(wanted.tobytes())
    (out/"forward.p321").write_bytes(pack_patch(old.size, records))
    (out/"reverse.p321").write_bytes(pack_patch(old.size, [(i, b, a) for i, a, b in records]))
    protocol = dict(schema="hepta.native-recovery-integration-protocol.v2",
        word_count=168, hypothesis_count=12, edit_hypotheses=[3, 7, 11], new_hazard=.25,
        expected_changed_words=indices, expected_owned_patch_calls=3, expected_patch_statuses=[0, 13, 0],
        observations=OBSERVATIONS, expected_owned_q30_forward_calls=32,
        max_f64_abs_error_gate=1e-5, integer_reference_mismatches_allowed=0,
        checkpoint_policy="reject cross-model state; genesis or complete replay",
        prior_438_qualification_inherited=False, prior_35_run_recreated=False,
        training_calls=0, gpu_calls=0, scope="independent recovery arithmetic and custody validation; no task generalization")
    save(out/"PROTOCOL.json", protocol)
    manifest = dict(schema="hepta.native-recovery-integration-manifest.v2", repo_root=str(root),
        source_context="recovered source; original temporary files were lost",
        hepta_root=str(hepta), hepta_head=subprocess.run(["git", "-C", str(hepta), "rev-parse", "HEAD"],
            check=True, text=True, capture_output=True).stdout.strip(),
        platform=platform.platform(), python=sys.version, numpy=np.__version__,
        frozen_model_sources=before, integration_sources=sources(here),
        authored=authored, semantic_edits=edits, patch_records=records,
        base_model_id=base.identity, expected_candidate_model_id=candidate.identity,
        base_flat=identity(old.tobytes()), expected_candidate_flat=identity(wanted.tobytes()),
        f64_model_runtime_id=RUNTIME_ID, native_workdir=str(work),
        runtime_dependencies=["Python standard library", "NumPy F32 model validation and log-F64 reference",
            "jsonschema for HIA client validation", "explicit Hepta checkout service/direct encoder/client",
            "Linux x86-64 native runner"],
        evidence_retention="compact JSON/HIA/SO persisted; transient native journals and database remain in workdir")
    save(out/"MANIFEST.json", manifest)
    patch_summary = stage("patch", here, out, hepta, work)
    actual, restored = [(out/name).read_bytes() for name in ("actual_candidate.f32", "actual_restored.f32")]
    edited = compiler.from_flat(base, np.frombuffer(actual, dtype="<f4"))
    restored_model = compiler.from_flat(base, np.frombuffer(restored, dtype="<f4"))
    if edited.identity != candidate.identity or restored_model.identity != base.identity:
        raise AssertionError("native payload did not rebuild exact valid model identities")
    for name, model in (("base", base), ("candidate", edited)):
        (out/(name+".npz")).write_bytes(model.dumps())
        if Belief.loads((out/(name+".npz")).read_bytes()).identity != model.identity:
            raise AssertionError("actual tensor archive round trip failed")
    old_state = base.initial()
    for obs in OBSERVATIONS[:3]:
        old_state, _ = base.step(obs, old_state)
    checkpoint = base.checkpoint(old_state)
    (out/"base.f64.old-checkpoint.json").write_bytes(checkpoint)
    try:
        edited.restore(checkpoint)
    except ValueError as error:
        rejection = str(error)
    else:
        raise AssertionError("candidate accepted base checkpoint")
    inputs = dict(schema="hepta.native-recovery-actual-tensor-inputs.v2", observations=OBSERVATIONS,
        max_f64_abs_error_gate=protocol["max_f64_abs_error_gate"], models={})
    for name, model, tensor in (("base", base, old.tobytes()), ("candidate", edited, actual)):
        item = exact_profile(model, tensor)
        item["f64_trace"] = f64_trace(model)
        item["archive"] = identity((out/(name+".npz")).read_bytes())
        inputs["models"][name] = item
    save(out/"Q30_INPUTS.json", inputs)
    q_summary = stage("q30", here, out, hepta, work)
    if sources(frozen) != before:
        raise RuntimeError("owning model sources changed during validation")
    patch = json.loads((out/"PATCH_RESULT.json").read_text())
    q = json.loads((out/"Q30_RESULT.json").read_text())
    old_images = dict(patch="bb9d73732aeace7d4f32a3810a81fd4bcb88e6ff25518cfd2a10e45ac455d8eb",
                      q30="044ced0f5c9864ad1b9346f7bb4f7c814ffbc2e23a2d49d49b1d1080074a9305")
    result = dict(schema="hepta.native-recovery-integration-result.v2", status="passed",
        elapsed_seconds=time.perf_counter()-started, base_model_id=base.identity, candidate_model_id=edited.identity,
        base_flat=identity(old.tobytes()), actual_candidate_flat=identity(actual), actual_restored_flat=identity(restored),
        valid_f32_word_count=old.size, changed_word_count=len(records),
        native_p321_statuses=[x["status"] for x in patch["calls"]], reverse_byte_exact=restored == old.tobytes(),
        f64_old_checkpoint_rejection=rejection, q30_state_binding_rejections=q["state_binding_rejections"],
        owned_patch_calls=patch_summary["owned_patch_calls"], owned_q30_forward_calls=q_summary["owned_q30_forward_calls"],
        total_owned_native_calls=35, frozen_admission_cases=6, admission_cases_included_in_owned_count=False,
        integer_reference_mismatches=q_summary["integer_reference_mismatches"],
        max_f64_abs_error=q_summary["max_f64_abs_error"], max_f64_l1_error=q_summary["max_f64_l1_error"],
        max_mass_deficit_units=q_summary["max_mass_deficit_units"], sign_disagreements=q_summary["sign_disagreements"],
        max_base_candidate_output_difference=q["max_base_candidate_output_difference"],
        patch_kernel_source=patch["build"]["source"], patch_native_image=patch["build"]["native_image"],
        q30_kernel_source=q["build"]["source"], q30_native_image=q["build"]["native_image"],
        historical_patch_image_equal=patch["build"]["native_image"]["sha256"] == old_images["patch"],
        historical_q30_image_equal=q["build"]["native_image"]["sha256"] == old_images["q30"],
        q30_bound_runtime_id=q["runtime_id"], frozen_model_sources_unchanged=True,
        prior_438_qualification_inherited=False, prior_35_run_recreated=False,
        training_calls=0, gpu_calls=0, production_model_adopted=False,
        limitations=["recovery validation is not new task generalization",
            "Q30 floor arithmetic differs from F64/log filtering; tiny components can disappear",
            "no unlimited-horizon precision guarantee; native cursor is u32",
            "symmetric Q16 probabilities and canonical latent-sum readout only",
            "raw kernel has no model hash; wrapper binds full model/config/runtime identities",
            "Python hosts compilation and custody; numerical kernels execute native HIA",
            "changed outputs do not establish improved task quality"])
    save(out/"RESULT.json", result)
    save(out/"EVIDENCE_INDEX.json", {str(p.relative_to(out)): identity(p.read_bytes())
        for p in sorted(out.rglob("*")) if p.is_file() and p.name != "EVIDENCE_INDEX.json"})
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--workdir", required=True)
    main(parser.parse_args())
