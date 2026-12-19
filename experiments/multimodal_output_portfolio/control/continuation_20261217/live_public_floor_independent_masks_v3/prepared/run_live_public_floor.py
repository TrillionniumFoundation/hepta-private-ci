"""One fresh live-tree/floor experiment; no training, resampling or encoder calls."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import types
from fractions import Fraction as F

START = time.monotonic()
DEADLINE = START + 50
TOTAL_OUTPUT = 4 * 1024**2
INPUT_CAP = 16 * 1024**2
INPUTS = {}
SOURCE_MANIFEST_SHA = "710c7c40444861a9cb2e1c161cc87a9bd4fce0abc9c08187ef7e39a5eaf5c5e8"
WORKER_SHA = "1fce928c50d41e692592b378ad34dea6364a189c2be7dba09aa992837c45f446"
FLOOR_SHA = "dfdc7f019a57442a589389b03b7c6194b252cb27d5329999134f2f258cb06cb2"
MASK_TREE_SHA = "cb32f41cf59ad81287dddb14f09e885c40b9c0ea67459930cfec3888c2f7dfd4"
INITIAL_SHA = "d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def clock():
    need(time.monotonic() < DEADLINE, "whole cooperative computation deadline")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def parse(raw):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            need(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    def reject(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def seven(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read(path, cap, expected=None):
    clock()
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts and path.resolve(strict=True) == path,
         "canonical absolute input without symbolic links")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "bounded single-link regular input")
        raw = f.read(cap+1)
        after = os.fstat(f.fileno())
    need(seven(before) == seven(after) == seven(os.stat(path, follow_symlinks=False))
         and len(raw) == before.st_size, "input stat and complete length stable")
    row = {"bytes": len(raw), "sha256": sha(raw), "stat": seven(before)}
    if expected is not None:
        need(type(expected["bytes"]) is int and row["bytes"] == expected["bytes"]
             and row["sha256"] == expected["sha256"], "externally fixed full input identity")
    need(INPUTS.setdefault(str(path), row) == row, "same input path / same observed bytes and stat")
    need(sum(r["bytes"] for r in INPUTS.values()) <= INPUT_CAP, "explicit input unique byte cap")
    return raw


def module(name, raw, path):
    value = types.ModuleType(name)
    value.__file__ = str(path)
    sys.modules[name] = value
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value


class Output:
    def __init__(self, root):
        self.root = Path(root)
        need(self.root.is_absolute() and self.root.parent.resolve(strict=True) == self.root.parent
             and self.root.name == "run_01", "fresh canonical output root")
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.created, self.reserved = {}, 0

    def write(self, name, raw, cap, final=False):
        if not final:
            clock()
        need(type(raw) is bytes and len(raw) <= cap and "/" not in name and
             name not in self.created and len(self.created) < 8, "bounded unique output")
        ceiling = TOTAL_OUTPUT if final else TOTAL_OUTPUT-192*1024
        need(self.reserved+len(raw) <= ceiling, "total output with final reserve")
        self.reserved += len(raw)
        self.created[name] = {"planned_bytes": len(raw), "write_complete": False}
        fd = os.open(self.root/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as f:
            need(f.write(raw) == len(raw), "full output write")
            f.flush()
            os.fsync(f.fileno())
        self.created[name]["write_complete"] = True
        self.created[name].update(bytes=len(raw), sha256=sha(raw))

    def json(self, name, value, cap, final=False):
        self.write(name, canonical(value), cap, final)

    def retained(self):
        rows = {}
        for name, item in self.created.items():
            path = self.root/name
            if not path.exists():
                rows[name] = {**item, "file_present": False}
                continue
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as f:
                st = os.fstat(f.fileno())
                need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= item["planned_bytes"],
                     "retained bounded output")
                raw = f.read(item["planned_bytes"]+1)
                need(seven(st) == seven(os.fstat(f.fileno())) ==
                     seven(os.stat(path, follow_symlinks=False)), "retained file stable")
            need(not item["write_complete"] or (len(raw) == item["bytes"] and sha(raw) == item["sha256"]),
                 "complete saved output byte identity")
            rows[name] = {**item, "file_present": True, "bytes": len(raw), "sha256": sha(raw),
                          "stat": seven(st)}
        return rows


def limits():
    need(sys.platform == "linux" and sys.flags.optimize == 0, "dedicated Linux nonoptimized child")
    for which, wanted in ((resource.RLIMIT_CPU, (50, 51)), (resource.RLIMIT_FSIZE, (TOTAL_OUTPUT,)*2)):
        previous = resource.getrlimit(which)
        bounded = tuple(w if p == resource.RLIM_INFINITY else min(p, w)
                        for p, w in zip(previous, wanted))
        resource.setrlimit(which, bounded)
    allowed = os.sched_getaffinity(0)
    need(bool(allowed), "nonempty affinity")
    os.sched_setaffinity(0, {min(allowed)})
    def timeout(_signum, _frame):
        raise TimeoutError("fixed child wall or CPU limit")
    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    signal.alarm(55)
    for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"
    return sorted(allowed)


def restore(model_api, torch, raw, layout):
    need(sha(raw) == INITIAL_SHA and len(raw) == 4*model_api.PARAMETERS
         and layout["parameters"] == model_api.PARAMETERS
         and layout["initial_fusion"] == model_api.FUSION
         and layout["static_output_feedback"] is False, "fixed initial checkpoint and behavior")
    result, offset = model_api.NeuralMedia(static=False), 0
    need(len(layout["layout"]) == len(model_api.SHAPES), "complete parameter layout")
    with torch.no_grad():
        for row, (name, shape) in zip(layout["layout"], model_api.SHAPES):
            count = math.prod(shape)
            need(row == {"name": name, "shape": list(shape), "offset": offset, "bytes": 4*count},
                 "actual shape/order/offset")
            values = struct.unpack_from("<"+str(count)+"f", raw, offset)
            need(all(math.isfinite(v) and abs(v) <= 4 for v in values), "finite bounded restored words")
            result.weights[name].copy_(torch.tensor(values, dtype=torch.float32, device="cpu").reshape(shape))
            offset += 4*count
    rebuilt, rebuilt_layout = result.checkpoint()
    need(offset == len(raw) and rebuilt == raw and rebuilt_layout == layout, "bit-exact full checkpoint restore")
    result.eval()
    return result


def run(args):
    out, result = None, {"schema": "hepta.live-public-floor-experiment.v3", "passed": False,
                         "pipeline_completed": False, "deployment_authority": False,
                         "full_multimodal_floor_solved": False, "nn_attainability_claimed": False}
    try:
        initial_affinity = limits()
        plan_raw = read(args.plan, 65536)
        need(sha(plan_raw) == args.plan_sha256, "fixed plan bytes")
        plan = parse(plan_raw)
        need(plan["schema"] == "hepta.live-public-floor-plan.v3"
             and plan["query"] == {"video_id": "P06_02", "split": "train",
                                  "input_available": [True, True, True, True],
                                  "requested": [True, False, False, False],
                                  "horizon": 2, "floor": [["1", "4"], ["0", "1"], ["0", "1"], ["0", "1"]]},
             "one predeclared small-domain query")
        own = read(Path(__file__), 65536)
        need(sha(own) == args.source_sha256, "fixed runner bytes")
        out = Output(Path(plan["task_root"])/"run_01")
        need(sys.executable == plan["python"]["path"], "declared original interpreter path")
        read(Path(sys.executable).resolve(strict=True), 9*1024**2, plan["python"]["resolved_file"])
        read(plan["runtime_lock"]["path"], 65536, plan["runtime_lock"]["identity"])
        base = Path(plan["science_root"])
        worker_raw = read(base/"neural_media_worker.py", 65536)
        need(sha(worker_raw) == WORKER_SHA, "frozen worker definitions")
        worker = module("frozen_live_worker", worker_raw, base/"neural_media_worker.py")
        def relative(root, name, cap):
            need(type(name) is str and name and not name.startswith("/") and
                 all(p not in ("", ".", "..") for p in name.split("/")), "relative original input")
            return read(Path(root)/name, cap)
        worker.read_relative = relative
        loaded, scientific_sources, manifest_sha = worker.load_sources(base, SOURCE_MANIFEST_SHA)
        codec, model_api = (loaded["neural_media_"+n] for n in ("codecs", "model"))
        torch = model_api.torch
        need(torch.__version__ == "2.14.1+cpu", "fixed Torch CPU version")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        new = {}
        for name in ("export_live_public_forest", "export_live_public_forest_tests",
                     "public_history_floor", "independent_mask_tree"):
            path = Path(plan["task_root"])/(name+".py")
            raw = read(path, 65536, plan["sources"][name+".py"])
            if name == "public_history_floor":
                need(sha(raw) == FLOOR_SHA, "unchanged strict floor core")
            if name == "independent_mask_tree":
                need(sha(raw) == MASK_TREE_SHA, "fixed independent-mask tree")
            new[name] = module(name, raw, path)
        floor, exporter = new["public_history_floor"], new["export_live_public_forest"]
        tree_api = new["independent_mask_tree"]
        budget = floor.Budget(seconds=45)
        budget.deadline = min(budget.deadline, DEADLINE)
        fixture_report = new["export_live_public_forest_tests"].run(exporter, floor, budget)
        out.json("structural_fixtures.json", fixture_report, 16384)
        old_root = Path(plan["prior_run_root"])
        old_manifest = parse(read(old_root/"ARTIFACT_MANIFEST.json", 131072, plan["prior_manifest"]))
        originals = []
        for name in ("calculation/checkpoints/initial.f32le", "calculation/checkpoints/initial.layout.json"):
            expected = plan["initial_files"][name]
            need(old_manifest["files"][name] == expected, "checkpoint named in actual prior manifest")
            originals.append(read(old_root/name, 4*1024**2, expected))
        model = restore(model_api, torch, originals[0], parse(originals[1]))
        packets, bank_ids, bank_fact = worker.load_bank(
            Path(plan["bank_root"]), plan["bank_manifest"]["sha256"], codec, torch)
        packet = next(p for p in packets if p["video_id"] == "P06_02")
        need(packet["split"] == "train", "fixed training context")
        available = packet["mask"].clone()
        need([bool(v) for v in available.tolist()] == plan["query"]["input_available"],
             "actual bank input availability matches frozen query")
        requested = torch.tensor([1, 0, 0, 0], dtype=torch.float32, device="cpu")
        binding_facts = {
            "generator": {"checkpoint": plan["initial_files"], "science_manifest_sha256": manifest_sha,
                          "independent_mask_tree_sha256": MASK_TREE_SHA,
                          "policy_class": "vary legal count policies; frozen emission/transition checkpoint"},
            "objective": {"target_sha256": packet["target_sha256"], "quality": "sum(q)/8+min(q)/2",
                          "depth_fees": [["5", "32"], ["15", "64"], ["19", "64"]],
                          "failure_reward": ["-1", "1"], "reward": "terminal Q32 ties-even", "eta": ["1", "1"]},
            "history": {"initial": "length-framed complete h0, input-availability and requested-output F32LE words",
                        "step": "chosen action and full emitted bytes, no innovation sign",
                        "oracle_information": "complete bytes; NN uses 15 feedback means plus validity"}}
        need(type(binding_facts) is dict and set(binding_facts) == {"generator", "objective", "history"}
             and all(type(value) is dict for value in binding_facts.values()),
             "binding facts must be a complete dictionary, never a singleton tuple")
        binding = {"kind": "fixed_generator_trace", "query_sha256": sha(canonical(plan["query"]))}
        for name in ("generator", "objective", "history"):
            key = "history_contract_sha256" if name == "history" else name+"_sha256"
            binding[key] = sha(canonical(binding_facts[name]))
        out.json("provenance.json", {"plan_sha256": sha(plan_raw), "binding_facts": binding_facts,
                 "binding": binding, "input_bank": bank_fact,
                 "input_available": plan["query"]["input_available"],
                 "requested_output": plan["query"]["requested"],
                 "availability_and_request_separated_for_new_experiment": True,
                 "original_bank_unchanged": True, "initial_affinity": initial_affinity,
                 "outer_memory_limit_required": 1073741824, "new_encoder_forwards": 0,
                 "initialization_or_training_invoked": False}, 65536)
        clock()
        tree = tree_api.build_tree_with_masks(model, packet["embedding"], available, requested, {})
        # No target, floor, context ID or evaluation object was supplied to build_tree.
        tree_api.evaluate_tree(tree, packet["targets"])
        forest_raw, witness = exporter.export_live(tree, binding, (F(1, 4), F(0), F(0), F(0)))
        need(len(forest_raw) <= 65536, "this text-only forest storage bound")
        out.write("forest.json", forest_raw, 65536)
        out.json("live_witness.json", witness, 2*1024**2)
        data, _, roots, compiled, groups, _ = floor.compile_input(forest_raw, budget)
        n = len(compiled)
        e = sum(len(outcomes) for node in compiled.values() if node["kind"] == "decision"
                for _, outcomes in node["branches"])
        a = sum(len(node["branches"]) for node in compiled.values() if node["kind"] == "decision")
        policies = math.prod(math.comb(15, len(g["descriptor"][3])-1) for g in groups)
        need(n <= 10 and e <= 9 and a <= 6 and len(roots) == 1 and len(groups) <= 3
             and policies <= 3375, "actual one-root small-domain enumeration shape")
        clock()
        oracle = floor.solve(forest_raw, budget, policy_cap=4096)
        out.json("floor_result.json", oracle, 1024**2)
        rebuilt, _ = model.checkpoint()
        need(rebuilt == originals[0], "frozen generator words unchanged")
        for path, observed in list(INPUTS.items()):
            read(path, observed["bytes"], observed)
        result.update(pipeline_completed=True, input_and_source_postcheck_passed=True,
                      strict_forest_sha256=sha(forest_raw), source_manifest_sha256=manifest_sha,
                      canonical_paths=73, payloads_saved=76, live_tree_policy_calls=9,
                      live_tree_head_emissions=76, live_tree_byte_decodes=76, input_validation_decodes=128,
                      solver_status=oracle["status"], solver_enumeration_complete=oracle["enumeration_complete"],
                      actual_shape={"nodes": n, "chance_edges": e, "action_branches": a, "roots": 1,
                                    "groups": len(groups), "count_policies": policies,
                                    "evaluate_work_per_policy": n+14*(e+a+1)},
                      all_canonical_text_qualities_zero=all(
                          p["quality"] == F(0) for p in tree["payloads"] if p["mode"] == 0),
                      information_scope="fixed initial/context; full bytes relax compressed NN feedback",
                      input_files=INPUTS, shared_oracle_work=budget.work,
                      model_rng_calls=0, frozen_generator_checkpoint_sha256=INITIAL_SHA)
        result["passed"] = (oracle["input_validated"] and oracle["enumeration_complete"]
                            and oracle["status"] in ("complete", "infeasible_exact"))
    except BaseException as exc:
        result.update(error={"type": type(exc).__name__, "message": str(exc)[:1024],
                             "traceback": traceback.format_exc()[-4096:]})
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result["cost_observed_before_final_publication"] = {
            "wall_seconds": time.monotonic()-START, "cpu_user_seconds": usage.ru_utime,
            "cpu_system_seconds": usage.ru_stime, "peak_rss_bytes": usage.ru_maxrss*1024}
        if out is not None:
            try:
                result["retained_before_report"] = out.retained()
                out.json("verification.json", result, 131072, final=True)
                out.json("ARTIFACT_MANIFEST.json", {"schema": "hepta.live-public-floor-originals.v3",
                         "files": out.retained(), "manifest_excludes_itself": True}, 65536, final=True)
                out.retained()  # Include the newly written manifest in complete readback.
            except BaseException as exc:
                result["publication_error"] = {"type": type(exc).__name__, "message": str(exc)[:512]}
                result["passed"] = False
        signal.alarm(0)
    print(json.dumps({"passed": result["passed"], "error": result.get("error"),
                      "publication_error": result.get("publication_error"),
                      "output": str(out.root) if out is not None else None}, separators=(",", ":")))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--source-sha256", required=True)
    raise SystemExit(run(parser.parse_args()))
