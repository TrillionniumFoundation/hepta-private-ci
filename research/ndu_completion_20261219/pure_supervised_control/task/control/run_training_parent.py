"""One paired pure-supervised S32 persistent-candidate child; no staging, retry or online inference."""
import time
START = time.monotonic()
import argparse
import hashlib
import json
import math
import struct
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import types

TOTAL, PARENT_RESERVE = 96 << 20, 512 << 10
CHILD_END, END = START+576, START+600
ADMISSION_SHA = "8601146ee176d9e10f1d0ea5ab32ba539a1c34241ca2c68382a66b37efa73b1d"
PHASE_SHA = "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71"
MANIFEST_SHA = "ed446e42f3248fa8b874be4c07ea3417b0cfe2fdffb598dfc3118822bfe6215a"
PROPOSAL_PROTOCOL = "ndu-paired-pure-supervised-s32-v1"
EXPECTED_WORK = {'cache_actual_head_emissions': 512, 'cache_actual_byte_decodes': 512, 'supervised_local_initial_calls': 64, 'supervised_local_flow_advances': 512, 'supervised_head_updates': 256, 'supervised_head_loss_graphs': 256, 'supervised_head_example_predictions': 155648, 'original_ndu_steps_completed': 0, 'supervised_intermediate_checkpoint_bytes_hashed': 26467936, 'evaluation_tree_head_emissions': 8512, 'evaluation_tree_byte_decodes': 8512, 'actual_head_emissions': 9024, 'actual_byte_decodes': 9024, 'proposal_surrogate_graphs': 8, 'full_supervised_local_initial_calls': 64, 'full_supervised_local_flow_advances': 512, 'full_supervised_soft_head_forwards': 4864, 'full_supervised_direct_loss_terms': 4864, 'full_supervised_loss_graphs': 8, 'full_supervised_steps_completed': 8}
ARMS = ("supervised_gated", "supervised_ungated")
LIMITS = {"whole_seconds": 600, "child_absolute_offset_seconds": 576, "cleanup_seconds": 2,
          "cpu_soft_seconds": 480, "cpu_hard_seconds": 481, "memory_bytes": 1 << 30,
          "cpus": 1, "output_bytes": TOTAL, "parent_reserve_bytes": PARENT_RESERVE,
          "log_bytes_per_stream": 32768, "online_included": False}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "bounded regular parent input")
        raw = stream.read(cap+1)
        after = os.fstat(stream.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(len(raw) == before.st_size <= cap and fields(before) == fields(after), "stable parent input")
    return raw


def encoded(value, cap=65536):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    need(len(raw) <= cap, "bounded parent record")
    return raw


def put(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def alarm(_signal, _frame):
    raise TimeoutError("absolute parent deadline")


def resource_state():
    groups = [x[3:] for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::/")]
    need(len(groups) == 1 and ".." not in Path(groups[0]).parts, "cgroup v2 identity")
    cg = Path("/sys/fs/cgroup")/groups[0].lstrip("/")
    memory, cpu = (cg/"memory.max").read_text().strip(), (cg/"cpu.max").read_text().split()
    need(memory.isdecimal() and 0 < int(memory) <= 1 << 30, "finite cgroup MemoryMax <=1 GiB")
    need(len(cpu) == 2 and all(x.isdecimal() for x in cpu) and 0 < int(cpu[0]) <= int(cpu[1]), "one CPU quota")
    need(os.nice(0) <= 15, "nice cannot be raised")
    os.nice(15-os.nice(0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (480, 481))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    return {"memory_max_bytes": int(memory), "cpu_max": cpu, "affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.nice(0), "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)), "file_limit_bytes": 4 << 20}


def load_module(name, path, expected):
    raw = read(path, 65536)
    need(ident(raw)["sha256"] == expected, "fixed helper byte identity")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module, raw


def output_schedule():
    caps = {"initialization.json": 65536, "checkpoints/initial.f32le": 3308492,
            "checkpoints/initial.layout.json": 16384, "verification.json": 262144,
            "ARTIFACT_MANIFEST.json": 262144}
    for arm in ARMS:
        batches = [arm+"/train_initial", arm+"/eval_initial", arm+"/eval_final"]
        for number in range(1, 5):
            prefix = f"{arm}/round_{number:02d}"
            caps[prefix+"/proposal.json"], caps[prefix+"/decision.json"] = 32768, 16384
            name = f"checkpoints/{arm}_proposal_{number:02d}"
            caps[name+".f32le"], caps[name+".layout.json"] = 3308492, 16384
            batches.append(prefix+"/actual")
        for prefix in batches:
            for i in range(8):
                caps[f"{prefix}/tree_{i:02d}.json"] = 131072
            caps[prefix+"/interval_input.json"], caps[prefix+"/interval.json"] = 196608, 65536
        caps[arm+"/fixed_generator_oracle.json"], caps[arm+"/representatives.json"] = 262144, 65536
        for i in range(8):
            for name in ("text.txt", "image.png", "audio.wav", "video.avi"):
                caps[f"{arm}/representatives/packet_{i:02d}/{name}"] = 32768
    need(len(caps) == 245 and sum(caps.values()) == 52009516
         and sum(caps.values())+PARENT_RESERVE <= TOTAL, "unchanged finite output schedule")
    return caps


def inspect_pure_proposals(A, v, raw_files):
    """Check fixed work and both checkpoint lineages without scoring new outputs."""
    need(v["proposal_protocol"] == PROPOSAL_PROTOCOL
         and all(type(v[k]) is int and v[k] == expected
                 for k, expected in EXPECTED_WORK.items()), "fixed paired pure-supervised work counters")
    initial_name = "checkpoints/initial.f32le"
    initial = {"name": initial_name, **ident(raw_files[initial_name])}
    need(initial["bytes"] == 3308492 and v["initial_checkpoint"] == initial,
         "actual initial checkpoint bytes")
    selected = {arm: initial["sha256"] for arm in ARMS}
    selected_name = {arm: initial_name for arm in ARMS}
    candidate = dict(selected)

    def digest(value):
        return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)

    def number(word):
        need(type(word) is str and len(word) == 16
             and all(c in "0123456789abcdef" for c in word), "canonical trace F64 word")
        value = struct.unpack(">d", bytes.fromhex(word))[0]
        need(math.isfinite(value), "finite trace F64 value")
        return value

    for row in v["rounds"]:
        arm, round_number = row["arm"], row["round"]
        prefix = f"{arm}/round_{round_number:02d}"
        proposal = A.parse(raw_files[prefix+"/proposal.json"])
        name = f"checkpoints/{arm}_proposal_{round_number:02d}.f32le"
        proposed = {"name": name, **ident(raw_files[name])}
        need(proposed["bytes"] == 3308492
             and row["proposed_checkpoint_sha256"] == proposed["sha256"]
             and proposal["candidate_checkpoint_sha256"] == proposed["sha256"],
             "actual candidate checkpoint bytes")
        need(row["old_checkpoint_sha256"] == row["selection_reference_sha256"] == selected[arm]
             and proposal["old_checkpoint_sha256"] == proposal["selection_reference_sha256"] == selected[arm]
             and row["source_candidate_sha256"] == proposal["source_candidate_sha256"] == candidate[arm]
             and row["candidate_persists_after_hold"] is True,
             "independent persistent candidate and selected checkpoint chains")
        need(proposal["proposal_protocol"] == PROPOSAL_PROTOCOL
             and digest(proposal["full_supervised_gradient_source_checkpoint_sha256"])
             and proposal["full_supervised_gradient_source_checkpoint_separately_saved"] is False,
             "fixed proposal protocol and declared intermediate checkpoint commitment")
        # SHAPES places policy_w/b at these byte offsets in the fixed 827123-parameter model.
        need(raw_files[name][57088:57548] == raw_files[initial_name][57088:57548],
             "actual policy weight and bias bytes are unchanged")
        need(proposal["objective"] == "fixed-mu-full-soft-state-direct-supervised-reconstruction"
             and proposal["policy_forward_calls"] == 0 and proposal["policy_dummy_work"] is False
             and proposal["policy_parameters_preserved"] is True
             and proposal["policy_gradient_blocks_exactly_zero"] == ["policy_w", "policy_b"]
             and proposal["autograd_parameters"] == 827008,
             "fixed direct supervision without policy optimization")
        blocks = {b["name"]: b for b in proposal["gradient_blocks"]}
        for block_name, size in (("policy_w", 440), ("policy_b", 20)):
            block = blocks[block_name]
            need(block["gradient_bytes"] == size
                 and block["gradient_sha256"] == hashlib.sha256(bytes(size)).hexdigest()
                 and block["gradient_source"] == "objective-independent; exact-zero; no-autograd-call",
                 "declared exact-zero policy derivatives without dummy work")
        need(proposal["full_supervised_work"] == {
             "graphs": 1, "contexts": 8, "local_initial_calls": 8, "local_flow_advances": 64,
             "soft_head_forwards": 608, "direct_loss_terms": 608, "policy_calls": 0, "codec_emissions": 0},
             "one fixed-mu full-state supervised graph")
        need(proposal["full_state_gradient"] == {
             "adapter": True, "flow": True, "heads": True, "soft_output_feedback": True,
             "targets_construct_states": False, "policy": False},
             "declared full-state supervised derivative scope")
        supervised = proposal["supervised_heads"]
        need(supervised["steps"] == 32
             and supervised["loss"] == "text-CE-plus-mean-three-normalized-MSE-over-4"
             and supervised["step"] == "1/8" and supervised["global_head_norm_cap"] == "1/1"
             and supervised["parameter_clip"] == ["-4", "4"]
             and supervised["trainable_blocks"] == [f"head{mode}_{suffix}" for mode in range(4)
                                                       for suffix in ("w", "b")]
             and supervised["text_maximum_supervised_length"] == 25
             and supervised["head_example_predictions"] == 19456
             and supervised["additional_original_ndu_steps"] == 0
             and supervised["additional_full_supervised_steps"] == 1
             and supervised["foundation_encoder_forward_calls"] == 0
             and all(supervised[k] is False for k in ("head_gradient_arrays_saved",
                 "evaluation_used", "cached_surrogate_is_actual_byte_gradient")),
             "one fixed S32 head proposal plus one full-state supervised step")
        cache = supervised["cache"]
        need(cache["actual_head_emissions"] == cache["actual_byte_decodes"] == 64
             and cache["local_initial_calls"] == cache["contexts"] == 8
             and cache["local_flow_advances"] == 64 and cache["paths_per_context"] == 73
             and cache["head_location_multiplicities"] == [43, 7, 7]+[1]*16
             and cache["targets_used_to_construct_states"] is False
             and cache["state_cache_fixed_for_inner_steps"] is True
             and digest(cache["features_f32_sha256"]) and digest(cache["actual_emissions_sha256"]),
             "target-free fixed-mu cache work and commitments")
        trace = supervised["trace"]
        need(type(trace) is list and len(trace) == 32, "exact thirty-two head update records")
        for step, record in enumerate(trace, 1):
            need(set(record) == {"step", "loss_f64_bits", "gradient_l2_f64_bits", "scale_f64_bits"}
                 and type(record["step"]) is int and record["step"] == step, "ordered fixed trace")
            loss, norm, scale = (number(record[k]) for k in
                                ("loss_f64_bits", "gradient_l2_f64_bits", "scale_f64_bits"))
            need(loss >= 0 and norm >= 0 and 0 < scale <= 0.125
                 and scale == 0.125/max(1.0, norm), "actual logged head norm cap and step")
        candidate[arm] = proposed["sha256"]
        if row["committed"]:
            selected[arm], selected_name[arm] = proposed["sha256"], name
        need(row["retained_checkpoint_sha256"] == selected[arm], "selection retention chain")
    for arm in ARMS:
        name = selected_name[arm]
        need(v["final_checkpoints"][arm] == {"name": name, **ident(raw_files[name])}
             and v["final_checkpoints"][arm]["sha256"] == selected[arm],
             "final selected checkpoint uses the accepted chain")


def inspect_child(A, calculation, bank_sha):
    caps = output_schedule()
    raw_files = A.inventory(calculation, 245, TOTAL-PARENT_RESERVE, 4 << 20)
    need(set(raw_files) == set(caps) and all(len(raw_files[n]) <= caps[n] for n in caps), "exact complete output namespace")
    v, manifest = A.parse(raw_files["verification.json"]), A.parse(raw_files["ARTIFACT_MANIFEST.json"])
    expected = {n: {"name": n, **ident(b)} for n, b in raw_files.items() if n != "ARTIFACT_MANIFEST.json"}
    listed = {item["name"]: item for item in manifest["files"]}
    need(len(listed) == len(manifest["files"]) and listed == expected
         and manifest["schema"] == "neural-media-artifact-manifest-pure-supervised-s32-v1"
         and manifest["verification_sha256"] == ident(raw_files["verification.json"])["sha256"]
         and manifest["total_before_manifest"] == sum(x["bytes"] for x in listed.values())
         and manifest["output_cap"] == TOTAL, "complete original child artifact manifest")
    need(v["schema"] == "natural-neural-media-finite-pure-supervised-s32-v1" and v["completed"] is True
         and v["input_and_source_postcheck_passed"] is True and v["all_proposals_saved"] is True
         and v["trainable_parameters"] == 827123 and v["source_manifest_sha256"] == MANIFEST_SHA
         and v["input_bank"]["manifest_sha256"] == bank_sha and v["torch_version"] == "2.14.1+cpu"
         and v["torch_threads"] == 1
         and v["initial_fusion"] == "typed-text-image-audio-video-4x768-to-4x4-v2"
         and v["proposal_count_completed"] == 8 and v["actual_tree_count"] == 112
         and v["strict_batch_count"] == 14 and v["oracle_count"] == 2 and v["full_checkpoint_count"] == 9
         and v["full_checkpoint_bytes"] == 29776428 and v["representative_payloads_saved"] == 64
         and v["actual_head_emissions"] == v["actual_byte_decodes"] == 9024
         and v["actual_policy_calls"] == 1008 and v["exact_leaf_scores"] == 8176
         and v["trajectory_sampling_rng_calls"] == v["large_encoder_new_forward_calls_in_worker"] == 0,
         "complete fixed training work")
    need(all(v[k] is False for k in ("foundation_encoder_trained", "pretrained_decoder_used",
         "natural_population_improvement_established", "full_neural_global_optimality_established",
         "deployment_accepted")), "preserved scientific scope")
    need([(r["arm"], r["round"]) for r in v["rounds"]] == [(a, i) for a in ARMS for i in range(1, 5)],
         "all eight original decisions preserved")
    need(v["generation_contract"] == "target-free-UTF8-legal-menu-completion-v1"
         and v["utf8_language_is_not_semantic_quality"] is True
         and v["proxy_gradient_is_not_actual_byte_gradient"] is True
         and v["content_gate_scope"] == "supervised_gated_only"
         and v["strict_per_modality_content_gain_required"] is True
         and v["fixed_mu_contexts"] == 8 and v["fixed_mu_paths_per_context"] == 73
         and v["failure_net_reward"] == ["-1", "1"] and v["zero_mass_paths_preserved"] is True
         and v["content_summary_count"] == 14 and v["content_gate_count"] == 8
         and type(v["strict_positive_atoms"]) is int and 14 <= v["strict_positive_atoms"] <= 8176,
         "complete constrained-generation and fixed-mu work")
    train_ids = ["P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105"]
    for row in v["rounds"]:
        decision = A.parse(raw_files[row["arm"]+"/round_%02d/decision.json" % row["round"]])
        content = row["content_gate"]
        need(decision == row and content["schema"] == "actual-completion-and-content-gate-v1"
             and content["mu_denominator"] == 584 and content["context_ids"] == train_ids
             and content["strict_per_modality_threshold"] == ["0", "1"]
             and content["selection_uses_evaluation_targets"] is False
             and row["selection_used_evaluation_targets"] is False,
             "original decision and fixed train-only content gate")
        flags = [row["gate"]["strictly_accepted"], content["content_gate_passed"],
                 content["all_candidate_paths_complete"], content["all_modalities_strictly_improved"],
                 row["ndu_and_content_passed"], row["committed"], row["ungated_control"]]
        need(all(type(x) is bool for x in flags)
             and flags[1] == (flags[2] and flags[3]) and flags[4] == (flags[0] and flags[1])
             and flags[6] == (row["arm"] == "supervised_ungated") and flags[5] == (flags[6] or flags[4]),
             "one gated intersection and one unconditional control")
        need(row["retained_checkpoint_sha256"] == row[
             "proposed_checkpoint_sha256" if row["committed"] else "old_checkpoint_sha256"],
             "hold/commit checkpoint identity")
    inspect_pure_proposals(A, v, raw_files)
    return {"proposal_protocol": PROPOSAL_PROTOCOL, "candidate_and_selection_chains_verified": True,
            "fixed_proposal_work_verified": EXPECTED_WORK,
            "verification": ident(raw_files["verification.json"]), "child_files": len(raw_files),
            "child_output_bytes": sum(map(len, raw_files.values())), "round_decisions": 8,
            "scientific_positive_gain_required_for_execution_pass": False}


def inventory_output(out):
    found, issues, total = {}, [], 0
    for p in out.rglob("*"):
        if p.is_symlink() or (not p.is_dir() and not p.is_file()):
            issues.append(str(p.relative_to(out)))
            continue
        if p.is_dir():
            continue
        name = p.relative_to(out).as_posix()
        if len(found) >= 512:
            issues.append("file-count overflow; raw namespace retained")
            break
        size = p.stat().st_size
        total += size
        item = {"bytes": size, "sha256": None}
        try:
            item = ident(read(p, 4 << 20))
        except BaseException as exc:
            if isinstance(exc, TimeoutError):
                raise
            item["read_error"] = type(exc).__name__+": "+str(exc)[:256]
            issues.append(name)
        found[name] = item
    return found, issues, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--plan-sha256", required=True)
    ap.add_argument("--source-sha256", required=True)
    args = ap.parse_args()
    source_path = Path(__file__)
    need(source_path.is_absolute() and source_path.resolve() == source_path
         and source_path.name == "run_training_parent.py", "canonical staged parent")
    source_raw = read(source_path, 65536)
    need(ident(source_raw)["sha256"] == args.source_sha256, "externally bound parent source")
    need(sys.platform == "linux" and sys.version_info[:3] == (3, 12, 3) and sys.flags.isolated
         and sys.dont_write_bytecode and not sys.flags.optimize
         and sys.orig_argv[1:5] == ["-I", "-B", "-u", str(source_path)], "fixed isolated file invocation")
    control, task = source_path.parent, source_path.parent.parent
    need(control.name == "control" and task.resolve() == task and Path(args.plan) == task/"RUN_BOUND.json",
         "fixed owned stage layout")
    out = task/"run_01"
    need(not out.exists() and not out.is_symlink(), "fresh single run, no retry")
    os.umask(0o077)
    out.mkdir(mode=0o700)
    report = {"schema": "hepta.neural-media.pure-supervised-s32.parent.v1", "passed": False,
              "deployment_accepted": False, "automatic_retries": 0, "child_started": False,
              "group_absent": None, "limits": LIMITS, "source_identity": ident(source_raw),
              "outer_terminal_exit_zero_required": True, "online_included": False,
              "proposal_protocol": PROPOSAL_PROTOCOL,
              "strict_per_modality_content_gate_is_experiment_specific": True,
              "compute_matched_baseline_claimed": False,
              "pure_supervision_applies_to_proposals_only": True,
              "gated_arm_still_uses_ndu_acceptance": True}
    A, snapshot, phase_row = None, {}, None
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, CHILD_END-time.monotonic()))
    try:
        report["observed_resources"] = resource_state()
        A, admission_raw = load_module("typed_v2_input_admission", control/"admit_training_inputs.py", ADMISSION_SHA)
        phase, phase_raw = load_module("typed_v2_frozen_phase", control/"frozen_phase.py", PHASE_SHA)
        plan_raw = read(task/"RUN_BOUND.json", 65536)
        need(ident(plan_raw)["sha256"] == args.plan_sha256, "ROOT frozen exact input plan")
        plan = A.parse(plan_raw)
        need(set(plan) == {"schema", "task_root", "python", "runtime_lock", "bank_root", "bank_manifest",
                          "bank_result", "producer_source_manifest", "producer_sources", "origin_originals", "runtime_restoration", "limits",
                          "proposal_protocol", "expected_work"}
             and plan["schema"] == "hepta.neural-media.pure-supervised-s32.training-plan.v1"
             and plan["task_root"] == str(task) and plan["limits"] == LIMITS
             and plan["proposal_protocol"] == PROPOSAL_PROTOCOL and plan["expected_work"] == EXPECTED_WORK,
             "exact plan, fixed S32 protocol and unchanged limits")
        report["plan_identity"] = ident(plan_raw)
        manifest_raw = read(task/"sources/SOURCE_MANIFEST.json", 65536)
        need(ident(manifest_raw)["sha256"] == MANIFEST_SHA, "fixed S32 source manifest")
        source_manifest = A.parse(manifest_raw)
        need(source_manifest["schema"] == "neural-media-source-manifest-pure-supervised-s32-v1",
             "fixed S32 source manifest schema")
        source_spec = source_manifest["files"]
        original_bytes = {"control/run_training_parent.py": source_raw,
                          "control/admit_training_inputs.py": admission_raw, "control/frozen_phase.py": phase_raw,
                          "RUN_BOUND.json": plan_raw, "sources/SOURCE_MANIFEST.json": manifest_raw}
        for name, item in source_spec.items():
            body = A.read(A.child(task/"sources", name), 65536)
            need(A.identity(body) == {k: item[k] for k in ("bytes", "sha256", "git_blob")}, "frozen worker byte identity")
            original_bytes["sources/"+name] = body
        paths = tuple(p for p in task.rglob("*") if not p.is_relative_to(out))
        need(not any(p.is_symlink() for p in paths)
             and {p.relative_to(task).as_posix() for p in paths if p.is_file()} == set(original_bytes),
             "exact pre-materialized source/plan namespace")
        bank_root, snapshot, admission = A.admit(plan)
        need(not bank_root.is_relative_to(task) and not task.is_relative_to(bank_root)
             and all(not Path(p).is_relative_to(task) for p in snapshot), "read-only external originals")
        report["admission"] = admission
        snapshot.update({str(task/n): ident(b) for n, b in original_bytes.items()})
        remaining = CHILD_END-time.monotonic()
        need(0 < remaining <= 576, "remaining shared stage-plus-child duration")
        argv = [sys.executable, "-I", "-B", "-u", str(task/"sources/neural_media_worker.py"),
                "--bank-root", str(bank_root), "--bank-manifest-sha256", plan["bank_manifest"]["sha256"],
                "--source-manifest-sha256", MANIFEST_SHA, "--output", str(out/"calculation"),
                "--remaining-seconds", repr(remaining)]
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
                           TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
        for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                     "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS"):
            environment[name] = "1"
        os.chdir(task)
        signal.setitimer(signal.ITIMER_REAL, 0)
        phase_row = phase.run_phase(argv, environment=environment,
            logs={"stdout": out/"child.stdout", "stderr": out/"child.stderr"}, deadline=CHILD_END, cap=32768)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, END-time.monotonic()))
        report.update(child_started="pid" in phase_row, group_absent=phase_row.get("group_absent"))
        put(out/"child_phase.json", encoded(phase_row))
        need(phase_row["complete"] and phase_row.get("group_absent") is True, "child lifecycle/resource failure")
        report["child_result"] = inspect_child(A, out/"calculation", plan["bank_manifest"]["sha256"])
        report["passed"] = True
    except BaseException as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    finally:
        signal.setitimer(signal.ITIMER_REAL, max(0.001, END-time.monotonic()))
        if A is not None and snapshot:
            try:
                A.unchanged(snapshot)
                report["all_admitted_originals_after_verified"] = True
            except BaseException as exc:
                if isinstance(exc, TimeoutError):
                    raise
                report.update(passed=False, original_postcheck_error={"type": type(exc).__name__, "message": str(exc)[:1000]})
    artifacts, issues, total = inventory_output(out)
    if issues:
        report.update(passed=False, inventory_issues=issues)
    allowed = {"child.stdout", "child.stderr", "child_phase.json"} | {"calculation/"+n for n in output_schedule()}
    if not set(artifacts) <= allowed:
        report.update(passed=False, unexpected_output_namespace=True)
    if total > TOTAL-131072:
        report.update(passed=False, output_cap_exceeded=True)
    if time.monotonic() >= END:
        report.update(passed=False, absolute_deadline_exceeded=True)
    usage = {n: resource.getrusage(k) for n, k in (("self", resource.RUSAGE_SELF), ("reaped_children", resource.RUSAGE_CHILDREN))}
    report["usage_before_publication"] = {n: {"user_cpu_seconds": u.ru_utime, "system_cpu_seconds": u.ru_stime,
        "cpu_seconds": u.ru_utime+u.ru_stime, "maxrss_bytes": u.ru_maxrss*1024} for n, u in usage.items()}
    report.update(aggregate_cpu_seconds=sum(u.ru_utime+u.ru_stime for u in usage.values()),
                  cpu_limit_scope="per process 480/481; no aggregate 480-second CPU claim",
                  peak_RSS_values_not_additive=True, elapsed_before_publication=time.monotonic()-START,
                  output_bytes_before_parent_records=total, external_collection_reserve_bytes=131072,
                  normal_error_prefix_retained=True, hard_kill_may_prevent_final_receipt=True)
    receipt = encoded(report)
    index = encoded({"schema": "hepta.neural-media.pure-supervised-s32.parent-artifacts.v1",
                     "files": dict(artifacts, **{"parent_receipt.json": ident(receipt)}),
                     "manifest_excludes_itself": True, "external_input_and_source_originals_excluded": True}, 131072)
    need(total+len(receipt)+len(index)+131072 <= TOTAL, "whole output including external receipt reserve")
    put(out/"parent_receipt.json", receipt)
    put(out/"ARTIFACT_MANIFEST.json", index)
    passed = report["passed"] and time.monotonic() < END
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"passed": passed, "deployment_accepted": False, "task": str(task),
                      "parent_receipt": ident(receipt), "artifact_manifest": ident(index)}), flush=True)
    return 0 if passed and time.monotonic() < END else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({"parent_failed": type(error).__name__, "reason": str(error)[:1000],
                          "raw_prefix_preserved": True, "automatic_retries": 0}), flush=True)
        raise SystemExit(1)
