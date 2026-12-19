#!/usr/bin/env python3
"""Bounded train-only validation of the explicit surrogate text-state route."""
import gc
import hashlib
import importlib.metadata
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

SELF = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-memory-consistent-training-validate-20261218-v1.py")
OUT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-memory-consistent-training-validation-20261218-v1")
T0, C0 = time.monotonic(), time.process_time()
ONE, TOTAL = 4 << 20, 16 << 20
REPORT = {"schema": "hepta.memory-consistent-training-validation.v1", "complete": False,
          "scientific_acceptance_performed": False, "parameters_updated": False,
          "new_generator_candidate_created": False, "development_payloads_or_targets_read": False,
          "actual_serialized_CE_gradient_claimed": False, "actual_uniform_kernel_error": None}
SEEN, SAVED, INPUT_BYTES = {}, [], 0
OWNED_OUT = False
COUNTS = {"initial_entered": 0, "initial_returned": 0, "head_entered": 0,
          "head_returned": 0, "policy_entered": 0, "policy_returned": 0,
          "advance_entered": 0, "advance_returned": 0, "autograd_entered": 0,
          "autograd_returned": 0, "target_decodes": 0, "propose_sentry_entries": 0}

def need(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def unique(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "duplicate JSON key")
        value[key] = item
    return value

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def check(publication=False):
    need(time.monotonic() - T0 < (112 if publication else 100), "shared validation deadline")

def timeout(_signum, _frame):
    raise TimeoutError("validation wall or CPU signal")

def tighten(kind, soft, hard):
    old = resource.getrlimit(kind)
    new = tuple(min(a, b) if b != resource.RLIM_INFINITY else a
                for a, b in zip((soft, hard), old))
    resource.setrlimit(kind, new)
    return list(new)

def stamp(item):
    return [item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns,
            item.st_ctime_ns, item.st_mode, item.st_nlink]

def read_file(path, pin, retain=True, cap=ONE):
    global INPUT_BYTES
    check()
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and not path.is_relative_to(OUT),
         "canonical input outside independent output")
    need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap, "bounded exact input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == pin["bytes"], "ordinary exact input")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    current = path.lstat()
    need(stamp(before) == stamp(after) == stamp(current), "stable complete input")
    need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "input byte identity")
    if retain:
        key = str(path)
        if key not in SEEN:
            INPUT_BYTES += len(raw)
            need(INPUT_BYTES <= 16 << 20, "aggregate distinct input cap")
            SEEN[key] = {"pin": dict(pin), "stat": stamp(before)}
        else:
            need(SEEN[key]["stat"] == stamp(before), "repeated input version")
    return raw

def put(name, raw, cap, publication=False):
    check(publication)
    need(type(raw) is bytes and len(raw) <= cap <= ONE, "single output cap")
    need(name and not name.startswith("/") and ".." not in name.split("/"), "fixed output name")
    path = OUT / name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    need(path.parent.resolve() == path.parent, "ordinary output parents")
    need(sum(x["bytes"] for x in SAVED) + len(raw) <= TOTAL, "complete output aggregate cap")
    with open(path, "xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        item = os.fstat(stream.fileno())
        got = stream.read(cap + 1)
        need(stat.S_ISREG(item.st_mode) and item.st_nlink == 1 and
             stamp(item) == stamp(os.fstat(stream.fileno())) == stamp(path.lstat()),
             "stable completed output")
    need(got == raw, "complete output readback")
    row = {"name": name, "bytes": len(raw), "sha256": digest(raw)}
    SAVED.append(row)
    return row

def module(name, raw, path):
    value = types.ModuleType(name)
    value.__file__ = str(path)
    sys.modules[name] = value
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value

def reference_memory(module_value, model, packets):
    """Independent H=2 expansion, with the same unchanged smooth quality helpers."""
    import torch
    def terminal(q, depth):
        words = torch.stack(q)
        return torch.exp(float(module_value.codec.fee(depth)) -
                         (words.mean() + words.min()) / 2)
    values = []
    for packet in packets:
        c = model.initial(packet["embedding"], packet["mask"])
        q0 = [module_value.soft_quality(m, model.head(c, m), packet["targets"][m])
              for m in range(4)]
        p0 = model.policy(c, 2, packet["mask"])
        total = p0[4] * terminal(q0, 0)
        for a in range(4):
            for s in (-1, 1):
                first = model.head(c, a, s)
                q1 = list(q0)
                q1[a] = module_value.soft_quality(a, first, packet["targets"][a])
                h1 = model.advance(c, a, module_value.soft_feedback(a, first), 1, packet["mask"])
                p1 = model.policy(h1, 1, packet["mask"])
                conditional = p1[4] * terminal(q1, 1)
                for b in range(4):
                    for t in (-1, 1):
                        last = model.head(c if b == 0 else h1, b, t)
                        q2 = list(q1)
                        q2[b] = module_value.soft_quality(b, last, packet["targets"][b])
                        conditional = conditional + p1[b] * terminal(q2, 2) / 2
                total = total + p0[a] * conditional / 2
        values.append(total)
    return torch.stack(values).mean()

class TracedModel:
    def __init__(self, model_value, tensor_words, trees=None):
        self.base, self.words, self.trees = model_value, tensor_words, trees
        self.initials, self.calls = [], []
        self.context, self.head_index = -1, 0

    def __getattr__(self, name):
        return getattr(self.base, name)

    def initial(self, embedding, mask):
        check()
        COUNTS["initial_entered"] += 1
        value = self.base.initial(embedding, mask)
        COUNTS["initial_returned"] += 1
        self.context += 1
        self.head_index = 0
        self.initials.append(value)
        self.calls.append(["I", self.context, self.words(value).hex()])
        if self.trees is not None:
            need(self.words(value).hex() == self.trees[self.context]["encoder_memory"]["f32_hex"],
                 "fresh initial words match frozen Q3 train memory")
        return value

    def head(self, state, mode, innovation=0):
        check()
        COUNTS["head_entered"] += 1
        value = self.base.head(state, mode, innovation)
        COUNTS["head_returned"] += 1
        body_sha = digest(self.words(value)) if mode == 0 else None
        self.calls.append(["H", self.context, self.head_index, mode, innovation,
                           self.words(state).hex(), body_sha])
        if self.trees is not None and mode == 0:
            saved = self.trees[self.context]["payloads"][self.head_index]
            need(state is self.initials[self.context],
                 "memory text receives the original initial tensor, not a detach")
            need(saved["mode"] == "text" and saved["head_f32_sha256"] == body_sha and
                 saved["model_head_argument_state_f32_hex"] == self.words(state).hex(),
                 "all actual memory text heads match Q3 saved F32 words")
        self.head_index += 1
        return value

    def policy(self, state, remaining, mask):
        check()
        COUNTS["policy_entered"] += 1
        value = self.base.policy(state, remaining, mask)
        COUNTS["policy_returned"] += 1
        self.calls.append(["P", self.context, remaining, self.words(state).hex()])
        return value

    def advance(self, state, action, observation, remaining, mask):
        check()
        COUNTS["advance_entered"] += 1
        value = self.base.advance(state, action, observation, remaining, mask)
        COUNTS["advance_returned"] += 1
        self.calls.append(["A", self.context, action, remaining, self.words(state).hex(),
                           self.words(observation).hex(), self.words(value).hex()])
        return value

def evaluate_loss(label, implementation, module_value, model_value, packets,
                  route=None, factorized=False, gradient=False, trees=None):
    import torch
    trace = TracedModel(model_value, module_value.tensor_words, trees)
    before = dict(COUNTS)
    with (torch.enable_grad() if gradient else torch.no_grad()):
        if implementation == "reference":
            loss = reference_memory(module_value, trace, packets)
        elif route is None:
            loss = module_value.soft_partition(trace, packets, factorized)
        else:
            loss = module_value.soft_partition(trace, packets, factorized, text_route=route)
        need(loss.numel() == 1 and bool(torch.isfinite(loss)), "finite surrogate scalar")
        scalar = module_value.tensor_words(loss)
        gradients_raw, layout = b"", []
        if gradient:
            parameters = [model_value.weights[name] for name, _ in module_value.GENERATOR_SHAPES]
            need(len(trace.initials) == 8 and all(x.requires_grad for x in trace.initials),
                 "eight attached initial-state graphs")
            COUNTS["autograd_entered"] += 1
            gradients = torch.autograd.grad(loss, parameters + trace.initials, create_graph=False)
            COUNTS["autograd_returned"] += 1
            blocks, offset = [], 0
            names = [name for name, _ in module_value.GENERATOR_SHAPES] + [
                "initial_c_%02d" % i for i in range(8)]
            for name, value in zip(names, gradients):
                need(bool(torch.isfinite(value).all()), "finite actual gradient")
                raw = module_value.tensor_words(value)
                layout.append({"name": name, "shape": list(value.shape),
                               "offset": offset, "bytes": len(raw)})
                offset += len(raw)
                blocks.append(raw)
            gradients_raw = b"".join(blocks)
            need(len(gradients_raw) == 3308544, "14 generator blocks plus eight c gradients")
            put("gradients/" + label + ".f32le", gradients_raw, 3308544)
            del gradients, blocks, parameters
    del loss
    calls = trace.calls
    need(trace.context == 7 and trace.head_index == 76, "all eight complete soft trees")
    need(COUNTS["head_returned"] - before["head_returned"] == 608 and
         COUNTS["policy_returned"] - before["policy_returned"] == 72 and
         COUNTS["advance_returned"] - before["advance_returned"] == 64,
         "fixed H2 surrogate schedule")
    answer = {"label": label, "surrogate_f32_hex": scalar.hex(),
              "surrogate_value": struct.unpack("<f", scalar)[0],
              "gradient_bytes": len(gradients_raw),
              "gradient_sha256": digest(gradients_raw) if gradient else None,
              "calls_sha256": digest(encode(calls)),
              "call_attempt_and_return_delta": {k: COUNTS[k]-before[k] for k in COUNTS}}
    trace.initials.clear()
    del trace
    gc.collect()
    check()
    return answer, gradients_raw, calls, layout

def forwarding_sentries(module_value, model_value, packets):
    original = module_value.soft_partition
    seen = []
    class Reached(Exception):
        pass
    def intercept(*args, **kwargs):
        need(args[0] is model_value and args[1] is packets and args[2] is False,
             "propose forwards the exact model and training packets")
        seen.append(kwargs)
        raise Reached()
    module_value.soft_partition = intercept
    try:
        for route in (None, "current-h-v1", "text-initial-memory-v1"):
            COUNTS["propose_sentry_entries"] += 1
            try:
                if route is None:
                    module_value.propose(model_value, packets, check=check, generator_only=True)
                else:
                    module_value.propose(model_value, packets, check=check, generator_only=True,
                                         text_route=route)
            except Reached:
                pass
            else:
                raise ValueError("sentry did not stop before loss/backprop/proposal")
        need(seen == [{"text_route": "current-h-v1"}, {"text_route": "current-h-v1"},
                      {"text_route": "text-initial-memory-v1"}], "actual propose caller routing")
    finally:
        module_value.soft_partition = original
    need(module_value.soft_partition is original, "original function restored after sentry")
    return {"routes": seen, "scope": "entry/forwarding only; stopped before loss and candidate"}

def analytic_initial_chain(module_value, model_value, packets):
    """Fixed single-logit formula at actual train c, all three innovations."""
    import torch
    rows, witnessed = [], False
    weight = model_value.weights["head0_w"][0]
    w = list(struct.unpack("<16f", module_value.tensor_words(weight)))
    for context, packet in enumerate(packets):
        check()
        COUNTS["initial_entered"] += 1
        c = model_value.initial(packet["embedding"], packet["mask"])
        COUNTS["initial_returned"] += 1
        need(bool(torch.all(packet["mask"] == 1)), "fixed full-input training mask")
        cw = list(struct.unpack("<16f", module_value.tensor_words(c)))
        for sigma in (0, -1, 1):
            check()
            COUNTS["head_entered"] += 1
            value = model_value.head(c, 0, sigma)
            COUNTS["head_returned"] += 1
            COUNTS["autograd_entered"] += 1
            gradient = torch.autograd.grad(value[0, 0], model_value.weights["adapter_b"],
                                           retain_graph=sigma != 1)[0]
            COUNTS["autograd_returned"] += 1
            delta = c.new_tensor([(2*i - 15) / 240 for i in range(16)])
            private = c if sigma == 0 else torch.tanh(c + sigma * delta)
            pw = list(struct.unpack("<16f", module_value.tensor_words(private)))
            got = list(struct.unpack("<16f", module_value.tensor_words(gradient)))
            expected = [w[j] * (1-cw[j]*cw[j]) *
                        (1 if sigma == 0 else (1-pw[j]*pw[j])) for j in range(16)]
            tolerance = [64 * 2**-24 * max(1.0, abs(w[j])) for j in range(16)]
            errors = [abs(got[j]-expected[j]) for j in range(16)]
            need(all(math.isfinite(x) for x in got + expected) and
                 all(errors[j] <= tolerance[j] for j in range(16)),
                 "fixed-scale analytic initial-chain derivative")
            witnessed |= any(abs(expected[j]) > 4*tolerance[j] for j in range(16))
            rows.append({"context": context, "video_id": packet["video_id"], "sigma": sigma,
                         "selected_logit": [0, 0], "initial_c_f32_hex": module_value.tensor_words(c).hex(),
                         "private_f32_hex": module_value.tensor_words(private).hex(),
                         "head_weight_row_f32_hex": module_value.tensor_words(weight).hex(),
                         "adapter_b_gradient_f32_hex": module_value.tensor_words(gradient).hex(),
                         "expected_formula_f64": expected, "absolute_tolerance": tolerance,
                         "maximum_absolute_error": max(errors)})
            del value, gradient, private
        del c
    need(len(rows) == 24 and witnessed, "24 fixed analytic probes and nontrivial derivative")
    return {"rows": rows, "nontrivial_derivative_observed": witnessed,
            "formula": "W_j*(1-c_j^2)*(1 for sigma0 else 1-private_j^2)",
            "scope": "observed autograd comparison; not a uniform backend error theorem"}

def main():
    global OWNED_OUT
    need(len(sys.argv) == 3 and sys.flags.isolated == 1 and sys.dont_write_bytecode
         and sys.flags.optimize == 0, "isolated ordinary interpreter invocation")
    source = read_file(SELF, {"bytes": SELF.stat().st_size, "sha256": sys.argv[1]}, cap=65536)
    supplied = sys.stdin.buffer.read(262145)
    need(len(supplied) <= 262144 and digest(supplied) == sys.argv[2], "exact bounded stdin")
    plan = parse(supplied)
    need(plan["schema"] == "hepta.memory-consistent-training-validation-input.v1" and
         plan["output_root"] == str(OUT) and plan["context_count"] == 8 and
         plan["source_sha256"] == sys.argv[1], "fixed validation plan")
    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    signal.alarm(112)
    REPORT["self_limits"] = {
        "cpu": tighten(resource.RLIMIT_CPU, 100, 101),
        "fsize": tighten(resource.RLIMIT_FSIZE, ONE, ONE),
        "core": tighten(resource.RLIMIT_CORE, 0, 0)}
    need(sys.version.split()[0] == "3.12.3" and sys.executable == plan["python"]["path"],
         "fixed interpreter version and executable")
    executable = Path(sys.executable).resolve()
    read_file(executable, plan["python"]["resolved_file"], cap=16 << 20)
    originals = {role: read_file(item["path"], item["identity"])
                 for role, item in plan["originals"].items()}
    need(len(originals) == 59, "fixed original-input count")
    lock = parse(originals["runtime_lock"])
    versions = {}
    for distribution in importlib.metadata.distributions():
        name = distribution.metadata.get("Name")
        if name:
            name = name.lower().replace("_", "-").replace(".", "-")
            need(name not in versions, "unambiguous installed distribution")
            versions[name] = distribution.version
    need(lock["schema"] == "hepta.encoder.environment-lock.v1" and
         lock["python"] == "3.12.3" and lock["python_executable"] == sys.executable and
         versions == lock["packages"] and versions["torch"] == "2.14.1+cpu",
         "complete frozen distribution-version map")
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch
    need(torch.__version__ == "2.14.1+cpu" and torch.version.cuda is None, "fixed CPU Torch")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    rng_before = bytes(torch.get_rng_state().tolist())
    codec = module("neural_media_codecs", originals["codec"], plan["originals"]["codec"]["path"])
    legacy = module("memory_validation_legacy", originals["legacy_model"],
                    plan["originals"]["legacy_model"]["path"])
    updated = module("memory_validation_updated", originals["updated_model"],
                     plan["originals"]["updated_model"]["path"])
    bank, outer = parse(originals["bank_manifest"]), parse(originals["q3_outer_manifest"])
    functional, terminal = parse(originals["functional_models"]), parse(originals["q3_terminal"])
    need(len(bank["packets"]) == 16 and terminal["state"] == "succeeded" and
         terminal["exit_code"] == 0 and terminal["automatic_retry"] is False and
         terminal["timed_out"] is False and terminal["cancelled"] is False and
         terminal["output_complete"] is True and terminal["output_durable"] is True and
         terminal["terminal_publication_confirmed"] is True, "actual Q3 normal terminal")
    need(functional["retained"] == functional["candidate"] and
         functional["retained"]["identity_sha256"] == plan["q3_functional_identity"] and
         functional["retained"]["route"] == "text-initial-memory-v1" and
         functional["retained"]["checkpoint_sha256"] == digest(originals["checkpoint"]) and
         functional["retained"]["model_source_sha256"] == digest(originals["legacy_model"]) and
         functional["retained"]["tree_route_source_sha256"] == digest(originals["tree"]) and
         functional["retained"]["codec_source_sha256"] == digest(originals["codec"]),
         "actual retained Q3 functional closure")
    for role, name in (("checkpoint", "calculation/checkpoints/seed.f32le"),
                       ("layout", "calculation/checkpoints/seed.layout.json"),
                       ("functional_models", "calculation/functional_models.json")):
        need(outer["files"][name] == {"bytes": len(originals[role]), "sha256": digest(originals[role])},
             "Q3 outer manifest binds actual source material")
    model_value = updated.from_checkpoint(originals["checkpoint"], parse(originals["layout"]))
    checkpoint_before, layout_before = model_value.checkpoint()
    policy_before = legacy.policy_words(model_value)
    need(legacy.SHAPES == updated.SHAPES and legacy.GENERATOR_SHAPES == updated.GENERATOR_SHAPES,
         "unchanged model parameter interface")
    packets, trees = [], []
    expected_ids = ("P06_02", "P09_01", "P14_03", "P08_25",
                    "P15_11", "P16_02", "P12_05", "P22_105")
    for i, spec in enumerate(plan["training"]):
        need(spec["bank_index"] == i + 8, "train-only fixed bank positions")
        packet = bank["packets"][i + 8]
        need(packet["split"] == "train" and packet["video_id"] == expected_ids[i] == spec["video_id"]
             and packet["mask"] == [1, 1, 1, 1], "fixed eight training contexts")
        embedding_raw = originals[spec["embedding_role"]]
        need(packet["embedding"]["bytes"] == len(embedding_raw) == 12288 and
             packet["embedding"]["sha256"] == digest(embedding_raw), "frozen typed embedding")
        embedding = struct.unpack("<3072f", embedding_raw)
        need(all(math.isfinite(x) for x in embedding), "finite saved F32 embedding")
        targets = []
        for mode, role in enumerate(spec["target_roles"]):
            raw, item = originals[role], packet["targets"][mode]
            need(item["bytes"] == len(raw) and item["sha256"] == digest(raw), "frozen train target")
            targets.append(codec.decode(mode, raw))
            COUNTS["target_decodes"] += 1
            need(codec.output_complete(mode, targets[-1]), "valid actual train target")
        tree = parse(originals[spec["tree_role"]])
        name = "calculation/candidate_train/tree_%02d.json" % i
        need(outer["files"][name] == {"bytes": len(originals[spec["tree_role"]]),
                                     "sha256": digest(originals[spec["tree_role"]])},
             "Q3 complete saved training-tree identity")
        need(tree["schema"] == "neural-media-complete-tree-payload-v1" and
             tree["video_id"] == packet["video_id"] and len(tree["payloads"]) == 76 and
             tree["decoder_route"] == "text-initial-memory-v1", "actual memory tree interface")
        packets.append({"video_id": packet["video_id"], "embedding": torch.tensor(
            embedding, dtype=torch.float32).reshape(4, 768), "mask": torch.ones(4),
                        "targets": targets})
        trees.append(tree)
    need(len(packets) == 8 and COUNTS["target_decodes"] == 32, "fixed input-only decode schedule")
    OUT.mkdir(mode=0o700)
    OWNED_OUT = True
    for name, raw, cap in (
            ("source.original.py", source, 65536), ("input.original.json", supplied, 65536),
            ("legacy_model.original.py", originals["legacy_model"], 65536),
            ("updated_model.original.py", originals["updated_model"], 65536),
            ("codec.original.py", originals["codec"], 16384),
            ("tree.original.py", originals["tree"], 32768),
            ("runtime_lock.original.json", originals["runtime_lock"], 4096)):
        put(name, raw, cap)
    REPORT.update({"input_sha256": digest(supplied), "source_sha256": digest(source),
                   "q3_retained_functional_identity": plan["q3_functional_identity"],
                   "validation_updated_model_sha256": digest(originals["updated_model"]),
                   "runtime": {"python": sys.version, "executable": sys.executable,
                               "torch": torch.__version__, "packages": versions,
                               "version_map_is_not_binary_integrity_proof": True,
                               "fp32_backend_precision_modes_changed": False},
                   "tree_source_scope": "identity only; tree module is not executed",
                   "bank_manifest_scope": "all identity rows; only train payloads read"})

    REPORT["propose_forwarding"] = forwarding_sentries(updated, model_value, packets)
    old, old_grad, old_calls, layout = evaluate_loss(
        "legacy_current", "source", legacy, model_value, packets, gradient=True)
    REPORT["legacy_current"] = old
    put("gradient_layout.json", encode(layout), 16384)
    put("traces/legacy_current.json", encode(old_calls), 262144)
    new, new_grad, new_calls, new_layout = evaluate_loss(
        "updated_default", "source", updated, model_value, packets, gradient=True)
    REPORT["updated_default"] = new
    need(old["surrogate_f32_hex"] == new["surrogate_f32_hex"] and old_grad == new_grad and
         old_calls == new_calls and layout == new_layout,
         "old/default scalar, full gradient and recorded call words are identical")
    REPORT["default_compatibility_passed"] = True
    del old_grad, new_grad, new_layout
    explicit, unused, explicit_calls, _ = evaluate_loss(
        "updated_explicit_current", "source", updated, model_value, packets, route="current-h-v1")
    REPORT["updated_explicit_current"] = explicit
    need(explicit["surrogate_f32_hex"] == old["surrogate_f32_hex"] and explicit_calls == old_calls,
         "explicit legacy route matches the preserved default")
    del explicit_calls, old_calls, new_calls, unused
    old_factor, unused, old_factor_calls, _ = evaluate_loss(
        "legacy_factorized", "source", legacy, model_value, packets, factorized=True)
    new_factor, unused, new_factor_calls, _ = evaluate_loss(
        "updated_factorized", "source", updated, model_value, packets, factorized=True)
    REPORT["legacy_factorized"], REPORT["updated_factorized"] = old_factor, new_factor
    need(old_factor["surrogate_f32_hex"] == new_factor["surrogate_f32_hex"] and
         old_factor_calls == new_factor_calls, "factorized default compatibility")
    del old_factor_calls, new_factor_calls, unused
    memory, memory_grad, memory_calls, memory_layout = evaluate_loss(
        "updated_memory", "source", updated, model_value, packets,
        route="text-initial-memory-v1", gradient=True, trees=trees)
    REPORT["updated_memory"] = memory
    put("traces/updated_memory.json", encode(memory_calls), 262144)
    reference, reference_grad, reference_calls, reference_layout = evaluate_loss(
        "unrolled_memory", "reference", legacy, model_value, packets, gradient=True, trees=trees)
    REPORT["unrolled_memory"] = reference
    put("traces/unrolled_memory.json", encode(reference_calls), 262144)
    need(memory["surrogate_f32_hex"] == reference["surrogate_f32_hex"] and
         memory_grad == reference_grad and memory_calls == reference_calls and
         layout == memory_layout == reference_layout,
         "independent H2 memory expansion matches scalar, full gradients and recorded calls")
    REPORT["memory_expansion_passed"] = True
    REPORT["memory_text_heads_matching_saved_Q3_per_implementation"] = 152
    REPORT["attached_initial_tensors_per_gradient_cohort"] = 8
    del memory_grad, reference_grad, memory_calls, reference_calls, memory_layout, reference_layout
    analytic = analytic_initial_chain(updated, model_value, packets)
    put("analytic_initial_chain.json", encode(analytic), 65536)
    REPORT["analytic_initial_chain"] = {
        "passed": True, "probes": len(analytic["rows"]),
        "maximum_absolute_error": max(x["maximum_absolute_error"] for x in analytic["rows"]),
        "comparison_scope": analytic["scope"], "fixed_tolerance_multiplier": 64}
    checkpoint_after, layout_after = model_value.checkpoint()
    need(checkpoint_after == checkpoint_before == originals["checkpoint"] and
         layout_after == layout_before == parse(originals["layout"]) and
         legacy.policy_words(model_value) == policy_before and len(policy_before) == 460 and
         bytes(torch.get_rng_state().tolist()) == rng_before,
         "full parameters, frozen policy, layout and RNG unchanged")
    expected_counts = {"initial_entered": 64, "initial_returned": 64,
                       "head_entered": 4280, "head_returned": 4280,
                       "policy_entered": 504, "policy_returned": 504,
                       "advance_entered": 448, "advance_returned": 448,
                       "autograd_entered": 28, "autograd_returned": 28,
                       "target_decodes": 32, "propose_sentry_entries": 3}
    need(COUNTS == expected_counts, "complete fixed validation-work schedule")
    for path, item in SEEN.items():
        raw = read_file(path, item["pin"], retain=False, cap=16 << 20)
        need(stamp(Path(path).lstat()) == item["stat"], "all admitted originals remain unchanged")
        del raw
    put("input_versions.json", encode(SEEN), 65536)
    REPORT.update({"complete": True, "passed": True, "full_checkpoint_unchanged": True,
                   "policy_bytes_unchanged": True, "rng_unchanged": True,
                   "input_originals_after_verified": True, "fixed_call_schedule_passed": True,
                   "full_gradient_arrays_saved": True,
                   "actual_CE_or_quality_acceptance": None,
                   "source_route_fix_does_not_remove_soft_quality_feedback_policy_mismatch": True})

if __name__ == "__main__":
    code = 1
    try:
        main()
        code = 0
    except BaseException as error:
        REPORT["complete"], REPORT["passed"] = False, False
        REPORT["failure"] = {"type": type(error).__name__, "message": str(error)[:2048],
                             "traceback": traceback.format_exc(limit=10)[-8192:]}
    finally:
        REPORT.update({"counts": dict(COUNTS), "distinct_input_bytes": INPUT_BYTES,
                       "distinct_input_files": len(SEEN),
                       "wall_seconds": time.monotonic()-T0, "cpu_seconds": time.process_time()-C0,
                       "max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                       "completed_files": list(SAVED),
                       "completed_bytes_excluding_result": sum(x["bytes"] for x in SAVED),
                       "attempt_counters_need_not_equal_successful_return_counters": True,
                       "normal_terminal_and_complete_readback_required": True})
        if OWNED_OUT:
            try:
                put("RESULT.json", encode(REPORT), 65536, publication=True)
            except BaseException as publication_error:
                code = 2
                print(encode({"complete": False, "publication_error":
                              type(publication_error).__name__ + ":" + str(publication_error)[:512]}).decode(),
                      end="", flush=True)
        print(encode({"schema": "hepta.memory-consistent-training-validation.stdout.v1",
                      "complete": bool(code == 0 and REPORT["complete"]),
                      "output_root": str(OUT), "completed_files": len(SAVED),
                      "completed_bytes": sum(x["bytes"] for x in SAVED)}).decode(), end="", flush=True)
        signal.alarm(0)
    raise SystemExit(code)
