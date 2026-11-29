"""A bounded NumPy replay of the actual six-layer lookup AVText text path.

This is a numerical implementation qualification against an existing frozen
pre-projection reference. It does not fit weights or score audiovisual labels.
"""
import os
for _key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"

import argparse
import datetime as dt
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import resource
import signal
import stat
import tarfile
import time

import numpy as np
from scipy.special import erf

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent.parent
SENTENCES = ("DFA", "IEO", "IOM", "ITH", "ITS", "IWL", "IWW", "MTI", "TAI", "TIE", "TSI", "WSI")
EMOTIONS = ("anger", "disgust", "fear", "happy", "neutral", "sad")
F = np.float32
COUNTS = dict(input_file_bytes=0, restricted_checkpoint_deserializations=0,
              complete_text_encoder_attempts=0, complete_text_encoder_completed=0,
              text_sequence_presentations=0, complete_av_encoder_forwards=0,
              temporal_layer_steps=0, group_state_updates=0, linear_matrix_products=0,
              reference_projection_products=0, scientific_optimization_steps=0,
              neural_parameter_gradient_steps=0, network_requests=0,
              tensor_word_hash_passes=0, tensor_word_bytes_hashed=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stable_read(path, expected_bytes=None, expected_sha=None, cap=8_000_000):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "noncanonical input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "input type/size")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
        after = os.fstat(fd)
        key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(key(before) == key(after) and len(raw) == before.st_size, "input changed")
    finally:
        os.close(fd)
    COUNTS["input_file_bytes"] += len(raw)
    require(expected_bytes is None or len(raw) == expected_bytes, "input bytes mismatch")
    require(expected_sha is None or sha(raw) == expected_sha, "input SHA mismatch")
    return raw


def write_json_once(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": Path(path).name, "bytes": len(raw), "sha256": sha(raw)}


def save_arrays_once(path, **arrays):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    raw = Path(path).read_bytes()
    return {"path": Path(path).name, "bytes": len(raw), "sha256": sha(raw)}


def tokens_from_readme(raw):
    text = raw.decode("utf-8").replace("’", "'")
    labels = {}
    for sentence in SENTENCES:
        match = re.search(r"(?m)^\s*[-*]\s*(.+?)\s*\(" + sentence + r"\)", text)
        require(match is not None, "missing original sentence")
        labels[sentence] = re.findall(r"[a-z]+(?:'[a-z]+)?", match.group(1).lower())
    phrases = [labels[sentence] + [emotion] for sentence in SENTENCES for emotion in EMOTIONS]
    vocab = ["<PAD>", "<END>"] + sorted({word for phrase in phrases for word in phrase})
    index = {word: i for i, word in enumerate(vocab)}
    tokens = np.zeros((72, 12), dtype=np.int64)
    for row, phrase in enumerate(phrases):
        require(len(phrase) + 1 <= 12, "original phrase exceeds fixed clock")
        tokens[row, :len(phrase)] = [index[word] for word in phrase]
        tokens[row, -1] = 1
    require(len(vocab) == 60 and tokens.max() == 59, "original vocabulary identity")
    return tokens, vocab, labels


def expected_shapes():
    shapes = {
        "position": (12, 96), "type_code": (2, 96), "word.weight": (60, 96),
        "sound.weight": (96, 64), "sound.bias": (96,),
        "face.weight": (96, 784), "face.bias": (96,),
        "out.0.weight": (96,), "out.0.bias": (96,), "out.1.weight": (256, 96),
        "law.grid": (4,), "law.reset": (4,), "law.kernel": (4097, 4, 5),
        "law.pmid": (4, 2), "law.pd": (4, 2), "law.center": (2,),
        "law.slope": (2,), "law.du": (2,), "law.kappa": (),
    }
    for layer in range(6):
        for name in ("n1", "n2"):
            for kind in ("weight", "bias"):
                shapes[f"{name}.{layer}.{kind}"] = (96,)
        for suffix, shape in {"0.weight": (384, 96), "0.bias": (384,),
                              "2.weight": (96, 384), "2.bias": (96,)}.items():
            shapes[f"ff.{layer}.{suffix}"] = shape
        for suffix, shape in {
            "drive.weight": (16, 96), "drive.bias": (16,),
            "recurrent.weight": (16, 16), "value.weight": (96, 96), "value.bias": (96,),
            "output.weight": (96, 96), "output.bias": (96,),
            "read.weight": (96, 80), "feedback": (16, 2),
        }.items():
            shapes[f"mixer.{layer}.{suffix}"] = shape
        if layer:
            shapes[f"mixer.{layer}.wire.weight"] = (16, 16)
    return shapes


def validate_tensors(weights):
    shapes = expected_shapes()
    require(set(weights) == set(shapes) and len(weights) == 126, "complete tensor-key profile")
    for name, shape in shapes.items():
        a = weights[name]
        require(isinstance(a, np.ndarray) and a.dtype == np.dtype("<f4")
                and a.shape == shape and np.isfinite(a).all(), "tensor profile: " + name)
    require(sum(a.size for a in weights.values()) == 813139, "all tensor words")


def tensor_word_digest(weights):
    """Hash the actual current arrays, including names, dtype and shape."""
    digest = hashlib.sha256(b"hepta.actual-tensor-words.v1\0")
    count = 0
    for name in sorted(weights):
        array = weights[name]
        header = json.dumps({"name": name, "dtype": array.dtype.str, "shape": list(array.shape)},
                            sort_keys=True, separators=(",", ":")).encode()
        raw = np.ascontiguousarray(array).tobytes()
        digest.update(len(header).to_bytes(8, "little"))
        digest.update(header)
        digest.update(len(raw).to_bytes(8, "little"))
        digest.update(raw)
        count += len(raw)
    COUNTS["tensor_word_hash_passes"] += 1
    COUNTS["tensor_word_bytes_hashed"] += count
    return {"sha256": digest.hexdigest(), "tensors": len(weights), "tensor_bytes": count}


def linear(x, weights, name, bias=True):
    COUNTS["linear_matrix_products"] += 1
    out = x @ weights[name + ".weight"].T
    if bias:
        out = out + weights[name + ".bias"]
    require(out.dtype == F and np.isfinite(out).all(), "nonfinite/incorrect linear dtype")
    return out


def norm(x, weights, name):
    # Torch LayerNorm uses biased variance and eps=1e-5. Reduction and FMA
    # order are backend dependent, so the protocol qualifies a tolerance.
    centered = x - x.mean(axis=-1, keepdims=True, dtype=F)
    variance = (centered * centered).mean(axis=-1, keepdims=True, dtype=F)
    return (centered / np.sqrt(variance + F(1e-5))) * weights[name + ".weight"] + weights[name + ".bias"]


def unit(x):
    denominator = np.maximum(np.sqrt((x * x).sum(axis=-1, keepdims=True, dtype=F)), F(1e-12))
    return x / denominator


def gelu(x):
    # nn.GELU() default exact-erf formula, not its optional tanh approximation.
    return (F(.5) * x) * (F(1) + erf(x * F(2 ** -.5)))


def transition(weights, shift):
    grid = (np.clip(shift, F(-.8), F(.8)) + F(.8)) * F(4096 / 1.6)
    lo = np.minimum(grid.astype(np.int64), 4095)
    fraction = (grid - lo.astype(F))[..., None, None]
    a, b = weights["law.kernel"][lo], weights["law.kernel"][lo + 1]
    return a + (b - a) * fraction


def forward_text(weights, tokens, replace_active=False, keep_trace=False):
    validate_tensors(weights)
    require(tokens.shape == (72, 12) and tokens.dtype == np.int64, "fixed text cohort")
    COUNTS["complete_text_encoder_attempts"] += 1
    COUNTS["text_sequence_presentations"] += len(tokens)
    h = weights["word.weight"][tokens] + weights["position"] + weights["type_code"][1]
    lower = None
    trace = {}
    summaries = []
    k0_hit = weights["law.kernel"][2048, :, 4]
    for layer in range(6):
        base = f"mixer.{layer}"
        x = norm(h, weights, f"n1.{layer}")
        drive = linear(x, weights, base + ".drive")
        values = linear(x, weights, base + ".value").reshape(72, 12, 16, 6)
        if layer:
            drive = drive + linear(lower, weights, base + ".wire", False)
        ref = np.zeros((72, 16), dtype=F)
        oldb = np.zeros_like(ref)
        prices = np.zeros((72, 16, 2), dtype=F)
        mass = np.broadcast_to(weights["law.reset"], (72, 16, 4)).copy()
        memory = np.zeros((72, 16, 6), dtype=F)
        signals, marks, content, states = [], [], [], []
        for tick in range(12):
            COUNTS["temporal_layer_steps"] += 1
            COUNTS["group_state_updates"] += 72 * 16
            drive_t = drive[:, tick] + linear(oldb, weights, base + ".recurrent", False)
            drive_t = drive_t + (np.tanh(prices) * weights[base + ".feedback"]).sum(-1, dtype=F)
            u = np.tanh(drive_t)
            mark = np.log1p(weights["law.kappa"] * u)
            transport = transition(weights, oldb - mark)
            flow = (mass * transport[..., -1]).sum(-1, dtype=F)
            next_mass = (mass[..., None] * transport[..., :-1]).sum(-2, dtype=F)
            next_mass = next_mass + ref[..., None] * weights["law.reset"]
            mass, ref, oldb = next_mass, flow, mark
            active = mass.sum(-1, dtype=F)
            prices = (mass[..., None] * (weights["law.pmid"] + u[..., None, None] * weights["law.pd"])).sum(-2, dtype=F)
            predictive = (mass * k0_hit).sum(-1, dtype=F)
            third = predictive if replace_active else active
            signal_row = np.stack((mark, flow, third, prices[..., 0], prices[..., 1]), -1)
            memory = memory + (values[:, tick] - memory) * flow[..., None]
            signals.append(signal_row)
            marks.append(mark)
            content.append(memory.copy())
            states.append(np.concatenate((mass, ref[..., None], active[..., None],
                                          mark[..., None], prices, predictive[..., None]), -1))
        features = np.stack(signals, 1).reshape(72, 12, 80)
        y = linear(np.stack(content, 1).reshape(72, 12, 96), weights, base + ".output")
        y = y + linear(features, weights, base + ".read", False)
        h = h + y
        ff = linear(norm(h, weights, f"n2.{layer}"), weights, f"ff.{layer}.0")
        h = h + linear(gelu(ff), weights, f"ff.{layer}.2")
        lower = np.stack(marks, 1)
        state = np.stack(states, 1)
        require(np.isfinite(h).all() and np.isfinite(state).all(), "nonfinite recurrent state")
        summaries.append({
            "layer": layer, "state_shape": list(state.shape),
            "max_abs_active_plus_ref_minus_one": float(np.max(np.abs(state[..., 5] + state[..., 4] - F(1)))),
            "mass_min": float(state[..., :4].min()), "mass_max": float(state[..., :4].max()),
            "mark_min": float(lower.min()), "mark_max": float(lower.max()),
            "hidden_max_abs": float(np.abs(h).max()),
        })
        if keep_trace:
            trace[f"layer{layer}_state"] = state
            trace[f"layer{layer}_hidden"] = h.copy()
    pre = norm(h[:, -1], weights, "out.0")
    embedding = unit(linear(pre, weights, "out.1", False))
    require(np.isfinite(embedding).all() and embedding.dtype == F, "final output")
    COUNTS["complete_text_encoder_completed"] += 1
    return pre, embedding, trace, summaries


def reparameterize(parent, negative=None):
    result = dict(parent)
    changed = []
    for layer in range(6):
        read_name, bias_name = f"mixer.{layer}.read.weight", f"mixer.{layer}.output.bias"
        old = parent[read_name].reshape(96, 16, 5)
        new = old.copy()
        # Exact binary F32 inputs -> F64 arithmetic -> one RN32 conversion.
        # This is the audited ideal conservation fold; F32 state/matmul effects
        # are measured by the complete encoder, not claimed to be exactly zero.
        sign = 1 if negative == "wrong_flow_sign" else -1
        new[..., 1] = (old[..., 1].astype(np.float64) + sign * old[..., 2].astype(np.float64)).astype(F)
        new[..., 2] = F(0)
        shift = old[..., 2].astype(np.float64).sum(axis=1)
        if negative == "missing_bias_shift":
            bias = parent[bias_name].copy()
        else:
            bias = (parent[bias_name].astype(np.float64) + shift).astype(F)
        result[read_name] = new.reshape(96, 80)
        result[bias_name] = bias
        for name in (read_name, bias_name):
            count = int(np.count_nonzero(parent[name].view(np.uint32) != result[name].view(np.uint32)))
            changed.append({"tensor": name, "changed_f32_words": count})
    return result, changed


def controls():
    start = time.perf_counter()
    cases = []
    def check(name, assertion):
        require(bool(assertion), name)
        cases.append({"name": name, "passed": True})
    check("complete_tensor_schema", len(expected_shapes()) == 126 and sum(int(np.prod(s)) for s in expected_shapes().values()) == 813139)
    check("zero_normalization_finite", np.array_equal(unit(np.zeros((2, 4), dtype=F)), np.zeros((2, 4), dtype=F)))
    check("gelu_zero_and_odd_difference", gelu(np.array([0], F))[0] == 0 and abs(float(gelu(np.array([1], F))[0] - gelu(np.array([-1], F))[0]) - 1) < 2e-7)
    kernel = np.array([[.5, 0, 0, 0, .5], [0, .75, 0, 0, .25],
                       [0, 0, 1, 0, 0], [0, 0, 0, 1, 0]], dtype=F)
    reset = np.array([1, 0, 0, 0], dtype=F)
    mass, ref = reset.copy(), F(0)
    states = []
    for _ in range(2):
        flow = (mass * kernel[:, -1]).sum(dtype=F)
        mass = (mass[:, None] * kernel[:, :-1]).sum(0, dtype=F) + ref * reset
        ref = flow
        states.append((mass.copy(), ref))
    check("first_hit_goes_to_refractory", states[0][0][0] == F(.5) and states[0][1] == F(.5))
    check("reset_has_one_tick_delay", states[1][0][0] == F(.75) and states[1][1] == F(.25))
    check("exact_toy_conservation", all(m.sum() + r == F(1) for m, r in states))
    flow, active, wf, wa, bias = .25, .75, -.5, .75, .125
    check("ideal_readout_fold", wf * flow + wa * active + bias == (wf - wa) * flow + bias + wa)
    raw = stable_read(ROOT / "CREMAD_README.md")
    tokens, vocab, _ = tokens_from_readme(raw)
    check("source_tokenizer_72_by_12_vocab60", tokens.shape == (72, 12) and len(vocab) == 60 and np.all(tokens[:, -1] == 1))
    sample = {"b": np.array([1, 2], F), "a": np.array([3], F)}
    first_hash = tensor_word_digest(sample)
    reordered = tensor_word_digest({"a": sample["a"], "b": sample["b"]})
    sample["b"][0] = F(1.25)
    changed_hash = tensor_word_digest(sample)
    check("actual_word_hash_order_invariant_and_mutation_sensitive",
          first_hash == reordered and first_hash["sha256"] != changed_hash["sha256"])
    return {"schema": "hepta.actual-six-layer-forward.pure-controls.v1", "status": "PASS_PURE_CONTROLS",
            "cases": cases, "counts": dict(COUNTS), "wall_seconds": time.perf_counter() - start}


def run(protocol):
    require(protocol["status"] == "SEALED_FOR_SINGLE_EXECUTION", "draft cannot execute")
    require(protocol["source_sha256"] == sha(stable_read(Path(__file__).resolve())), "source changed after seal")
    checked = []
    for pin in protocol["inputs"]:
        path = WORK / pin["path"]
        stable_read(path, pin["bytes"], pin["sha256"])
        checked.append(pin)
    spec = importlib.util.spec_from_file_location("hepta_restricted_reader",
        WORK / "research_repro/hepta_nov28_update/restricted_checkpoint_reader.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    archive = WORK / protocol["parent_archive"]
    # Source pins are separately charged above; this body read is a second
    # actual read and is deliberately included in the byte counter.
    with tarfile.open(fileobj=io.BytesIO(stable_read(archive)), mode="r:") as tar:
        require(set(tar.getnames()) == {"basis.json", "basis.npz", "held.json", "held.npz", "parent.pt"}, "fixed archive members")
        parent_raw = tar.extractfile("parent.pt").read()
        require(sha(parent_raw) == protocol["parent_pt_sha256"], "actual parent SHA")
        COUNTS["restricted_checkpoint_deserializations"] += 1
        parent = module.load_checkpoint(parent_raw)
        validate_tensors(parent)
        basis_raw = tar.extractfile("basis.npz").read()
        require(sha(basis_raw) == protocol["basis_npz_sha256"], "frozen reference SHA")
        with np.load(io.BytesIO(basis_raw), allow_pickle=False) as arrays:
            reference = arrays["text"].copy()
            w0 = arrays["W0"].copy()
    require(reference.shape == (72, 96) and np.array_equal(w0, parent["out.1.weight"].T), "reference output binding")
    raw_readme = stable_read(ROOT / "CREMAD_README.md")
    tokens, vocab, sentences = tokens_from_readme(raw_readme)
    out = ROOT / "results"
    out.mkdir(mode=0o700, exist_ok=False)
    write_json_once(out / "INPUT_SEAL.json", {"protocol": protocol,
        "token_sha256": sha(tokens.astype("<i8").tobytes()), "vocabulary": vocab, "sentences": sentences,
        "reference_is_archived_out_1_prehook": True, "task_label_arrays_decoded_or_used": False,
        "archive_bytes_including_label_members_read_for_identity": True})
    result = {"schema": "hepta.actual-six-layer-forward.result.v1", "status": "INCOMPLETE",
              "scope": "Actual parent complete six-layer text path, 72 original fixed prompts; no audiovisual task assessment.",
              "baseline_tolerance_fixed_before_execution": protocol["tolerances"],
              "graph_kind": "lookup_literal_four_atom_phys5",
              "backend": {"numpy": np.__version__, "gelu": "scipy.special.erf on F32", "precision": "F32 arrays; backend reduction order not Torch bit parity"},
              "artifacts": [], "variants": []}
    actual_parent_words_before = tensor_word_digest(parent)
    pre, embedding, trace, states = forward_text(parent, tokens, keep_trace=True)
    COUNTS["reference_projection_products"] += 1
    reference_embedding = unit(reference @ w0)
    baseline_error = float(np.abs(pre - reference).max())
    embedding_error = float(np.abs(embedding - reference_embedding).max())
    result["baseline"] = {"preprojection_max_abs_error": baseline_error,
                         "embedding_max_abs_error": embedding_error, "layer_diagnostics": states}
    write_json_once(out / "BASELINE_COMPARISON.json", result["baseline"])
    result["artifacts"].append(save_arrays_once(out / "BASELINE_TRACE.npz", tokens=tokens, pre=pre,
        embedding=embedding, reference_pre=reference, reference_embedding=reference_embedding, **trace))
    require(baseline_error <= protocol["tolerances"]["reference_preprojection_max_abs"]
            and embedding_error <= protocol["tolerances"]["reference_embedding_max_abs"], "baseline reference qualification failed")
    for name, negative in (("predictive_zero_reparameterization", None),
                           ("negative_missing_bias_shift", "missing_bias_shift"),
                           ("negative_wrong_flow_sign", "wrong_flow_sign")):
        edited, changed = reparameterize(parent, negative)
        cp, ce, _, diagnostics = forward_text(edited, tokens, replace_active=True)
        dp, de = float(np.max(np.abs(cp - pre))), float(np.max(np.abs(ce - embedding)))
        same = dp <= protocol["tolerances"]["fold_preprojection_max_abs"] and de <= protocol["tolerances"]["fold_embedding_max_abs"]
        item = {"name": name, "preprojection_max_abs_delta": dp, "embedding_max_abs_delta": de,
                "preservation_gate_passed": same, "changed_words": changed,
                "changed_f32_words_total": sum(c["changed_f32_words"] for c in changed),
                "layer_diagnostics": diagnostics, "fit_steps": 0,
                "predictive_column_zero": all(np.all(edited[f"mixer.{i}.read.weight"].reshape(96, 16, 5)[..., 2] == 0) for i in range(6))}
        result["variants"].append(item)
        write_json_once(out / (name + "_COMPARISON.json"), item)
        result["artifacts"].append(save_arrays_once(out / (name + "_OUTPUT.npz"), pre=cp, embedding=ce))
        if negative is None:
            result["artifacts"].append(save_arrays_once(out / "REPARAMETERIZED_TENSORS.npz",
                **{c["tensor"]: edited[c["tensor"]] for c in changed}))
            require(same, "algebraic reparameterization full-text preservation failed")
        else:
            require(not same and de >= protocol["tolerances"]["negative_min_embedding_delta"], "negative control failed to detect semantic defect")
    # Fresh reconstruction from unchanged parent arrays, not reuse of saved output.
    restored_pre, restored_embedding, _, _ = forward_text(parent, tokens)
    actual_parent_words_after = tensor_word_digest(parent)
    result["rollback"] = {"parent_checkpoint_raw_bytes_unchanged": sha(parent_raw) == protocol["parent_pt_sha256"],
        "actual_parent_tensor_words_unchanged": actual_parent_words_before == actual_parent_words_after,
        "actual_parent_words_before": actual_parent_words_before,
        "actual_parent_words_after": actual_parent_words_after,
        "preprojection_bit_equal": np.array_equal(pre.view(np.uint32), restored_pre.view(np.uint32)),
        "embedding_bit_equal": np.array_equal(embedding.view(np.uint32), restored_embedding.view(np.uint32)),
        "scope": "In-process original model/graph re-evaluation only; not native crash recovery."}
    require(result["rollback"]["actual_parent_tensor_words_unchanged"]
            and result["rollback"]["preprojection_bit_equal"]
            and result["rollback"]["embedding_bit_equal"], "restore re-evaluation differs")
    result["status"] = "PASS_ARCHIVED_TEXT_REFERENCE_AND_FULL_TEXT_REPARAMETERIZATION"
    result["limitations"] = [
        "No original audiovisual raw inputs were reconstructed or scored.",
        "No gradient fitting, hyperparameter search or capability improvement is asserted.",
        "The predictive feature has zero read weight and therefore adds no learned ability.",
        "F32 conservation and matmul are not exact; finite-cohort numeric preservation is not a universal equivalence theorem.",
        "Native Rust full-profile evaluation and native atomic multi-tensor commit remain separate work.",
        "The 72 prompts and cached representations have already appeared in this research."]
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--protocol", type=Path, default=ROOT / "PROTOCOL_DRAFT.json")
    args = parser.parse_args()
    start = time.perf_counter()
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("90 second bounded qualification")))
    signal.alarm(90)
    result = None
    error = None
    try:
        if args.controls:
            result = controls()
            destination = ROOT / "CONTROL_RESULT.json"
        else:
            protocol = json.loads(stable_read(args.protocol.resolve(), cap=65536))
            result = run(protocol)
            destination = ROOT / "RESULT.json"
    except BaseException as exc:
        error = exc
        result = {"schema": "hepta.actual-six-layer-forward.failure.v1", "status": "FAILED",
                  "error_type": type(exc).__name__, "error_message": str(exc)}
        destination = ROOT / ("CONTROL_FAILURE.json" if args.controls else "FAILURE.json")
    finally:
        signal.alarm(0)
        result["wall_seconds_from_main"] = time.perf_counter() - start
        result["time_scope"] = "Main-phase cooperative90s alarm; excludes Python/scientific imports and final receipt fsync. Not an external process supervisor."
        result["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["counts"] = dict(COUNTS)
        receipt = write_json_once(destination, result)
        print(json.dumps({"status": result["status"], "receipt": receipt, "counts": COUNTS,
                          "wall_seconds": result["wall_seconds_from_main"]}, ensure_ascii=False))
    if error:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
