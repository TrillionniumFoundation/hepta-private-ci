"""Independent NumPy measurements for the frozen step-projection protocol.

No Torch import, pickle loading, scientific-source import, or model execution.
Float64 recomputation is compared with saved float32 measurements. Argmin
boundary differences are retained, not silently converted into exact agreement.
"""
import io
import itertools
import math
import zipfile
import numpy as np

DIMS = (32, 32, 36, 108)
ATOL, RTOL = 3e-6, 3e-5


class AuditError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise AuditError(message)


def close(actual, expected, message, atol=ATOL, rtol=RTOL):
    a, b = np.asarray(actual), np.asarray(expected)
    need(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), message + ": shape/nonfinite")
    need(np.allclose(a, b, atol=atol, rtol=rtol), message)
    return float(np.max(np.abs(a.astype("float64") - b.astype("float64")))) if a.size else 0.0


def exact(actual, expected, message):
    a, b = np.asarray(actual), np.asarray(expected)
    need(a.shape == b.shape and np.array_equal(a, b), message)


def safe_npz(raw):
    need(len(raw) <= 128 * 1024 * 1024, "compressed NPZ byte limit")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members = z.infolist()
        need(0 < len(members) <= 1024, "NPZ member count")
        names = [v.filename for v in members]
        need(len(set(names)) == len(names), "duplicate NPZ member")
        need(all(n.endswith(".npy") and "/" not in n and "\\" not in n for n in names), "unsafe NPZ name")
        need(sum(v.file_size for v in members) <= 128 * 1024 * 1024, "uncompressed NPZ byte limit")
        need(all(not v.flag_bits & 1 and v.file_size <= 128 * 1024 * 1024 for v in members),
             "encrypted or excessive NPZ member")
        for member in members:
            with z.open(member) as stream:
                version = np.lib.format.read_magic(stream)
                readers = {(1, 0): np.lib.format.read_array_header_1_0,
                           (2, 0): np.lib.format.read_array_header_2_0}
                need(version in readers, "unsupported NPY version")
                shape, fortran, dtype = readers[version](stream, max_header_size=8192)
                need(dtype.kind in "biuf" and not dtype.hasobject, "unsupported NPY dtype")
                need(all(type(v) is int and v >= 0 for v in shape), "invalid NPY shape")
                payload_bytes = math.prod(shape) * dtype.itemsize
                need(payload_bytes <= 128*1024*1024 and
                     stream.tell()+payload_bytes == member.file_size, "NPY shape byte bound")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        out = {name: z[name] for name in z.files}
    for name, value in out.items():
        need(value.dtype.kind in "biuf" and np.isfinite(value).all(), "unsupported/nonfinite NPZ array: " + name)
    return out


def subset(arrays, prefix):
    marker = prefix + "__"
    out = {k[len(marker):]: v for k, v in arrays.items() if k.startswith(marker)}
    need(bool(out), "missing NPZ prefix: " + prefix)
    return out


def dictionary_law():
    factors = np.asarray(list(itertools.product(range(4), repeat=3)), dtype="int64")
    a, b, c = factors.T
    amp, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], 1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amp[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    y, x = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amp[:, None, None] * np.exp(-((x - cx[:, None, None]) ** 2
                                        + (y - cy[:, None, None]) ** 2) / .25)
    video = np.stack([amp[:, None, None] * np.exp(
        -((x - cx[:, None, None] - .15 * k * (c[:, None, None] - 1.5)) ** 2
          + (y - cy[:, None, None]) ** 2) / .25) for k in range(3)], 1)
    return {"factors": factors, "tokens": tokens,
            **{"template_" + str(i): v.astype("float32")
               for i, v in enumerate((text, audio, image.reshape(64, -1), video.reshape(64, -1)))}}


def check_dictionary(value):
    expected = dictionary_law()
    need(set(value) == set(expected), "measurement dictionary keys")
    for name in expected:
        if name in ("tokens", "factors"):
            exact(value[name], expected[name], "dictionary law: " + name)
        else:
            close(value[name], expected[name], "dictionary law: " + name, atol=3e-7, rtol=2e-6)
    return value


def logsoftmax(value):
    a = np.asarray(value, dtype="float64")
    shifted = a - a.max(axis=-1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=-1, keepdims=True))


def primitive_and_utility(predictions, targets):
    n = len(predictions[0])
    for m, dim in enumerate(DIMS):
        need(predictions[m].shape == targets[m].shape == (n, dim), "media prediction/target shape")
    ids = targets[0].reshape(n, 4, 8).argmax(-1)
    lp = logsoftmax(predictions[0].reshape(n, 4, 8))
    text = -np.take_along_axis(lp, ids[..., None], -1).squeeze(-1).mean(1) / math.log(8)
    losses = np.stack([text] + [
        np.square(predictions[m].astype("float64") - targets[m].astype("float64")).mean(1) /
        (1.0 if m == 1 else .25) for m in range(1, 4)], 1)
    q = np.exp(-losses)
    return losses, .55 * q.mean(1) + .45 * q.prod(1)


def scores_from_outputs(predictions, dictionary):
    n = len(predictions[0])
    lp = logsoftmax(predictions[0].reshape(n, 4, 8))
    tokens = dictionary["tokens"]
    text = -np.stack([lp[:, k, tokens[:, k]] for k in range(4)], 1).mean(1)
    scores = np.empty((n, 4, 64), dtype="float64")
    scores[:, 0] = text
    for m in range(1, 4):
        template = dictionary["template_" + str(m)].astype("float64")
        for begin in range(0, n, 256):
            v = predictions[m][begin:begin+256].astype("float64")
            scores[begin:begin+256, m] = np.square(v[:, None] - template[None]).mean(-1)
    return scores


def summarize(values):
    utility = values["utility"].astype("float64")
    out = {
        "requests": len(utility),
        "utility": float(utility.mean()),
        "losses": values["losses"].astype("float64").mean(0).tolist(),
        "modality_full_factor_correctness": values["modality_correct"].mean(0).tolist(),
        "modality_individual_factor_correctness": values["modality_factor_correct"].mean(0).tolist(),
        "all4correct": float(values["all4correct"].mean()),
        "all4agree": float(values["all4agree"].mean()),
    }
    if "aux_factor_correct" in values:
        out.update(auxiliary_factor_accuracy=values["aux_factor_correct"].mean(0).tolist(),
                   auxiliary_all3correct=float(values["aux_all3correct"].mean()),
                   auxiliary_ce=float(values["aux_ce"].astype("float64").mean()))
        aux_c = values["aux_factor_correct"][:, 2]
        media_c = values["modality_factor_correct"][:, :, 2]
        out.update(
            auxiliary_c_correct_requests=int(aux_c.sum()),
            media_c_given_auxiliary_c_correct=media_c[aux_c].mean(0).tolist() if aux_c.any() else None,
            media_c_given_auxiliary_c_incorrect=media_c[~aux_c].mean(0).tolist() if (~aux_c).any() else None,
            auxiliary_minus_media_c_accuracy=(aux_c[:, None].astype(float)-media_c).mean(0).tolist())
    return out


def compare_summary(stored, actual, label):
    need(set(actual) <= set(stored), label + ": missing summary fields")
    for key, value in actual.items():
        if value is None:
            need(stored[key] is None, label + ": " + key)
        else:
            close(stored[key], value, label + ": " + key, atol=1e-12, rtol=1e-12)


def audit_outputs(arrays, targets, factors, dictionary, *, auxiliary=True, full=True):
    n = len(factors)
    need(factors.shape == (n, 3) and factors.dtype.kind in "iu" and
         ((0 <= factors) & (factors <= 3)).all(), "factor label domain")
    need(arrays["root_z"].shape == (n, 12), "root latent shape")
    predictions = [arrays["prediction_" + str(m)] for m in range(4)]
    need(all(p.dtype == np.dtype("float32") for p in predictions), "frozen prediction dtype")
    losses, utility = primitive_and_utility(predictions, targets)
    errors = {
        "losses_max_abs": close(arrays["losses"], losses, "native primitive losses"),
        "utility_max_abs": close(arrays["utility"], utility, "native utility"),
    }
    scores = scores_from_outputs(predictions, dictionary)
    errors["semantic_scores_max_abs"] = close(arrays["semantic_scores"], scores, "semantic scores")
    ids = arrays["semantic_scores"].argmin(-1)
    independently_decoded = scores.argmin(-1)
    need(ids.shape == (n, 4), "semantic decode shape")
    exact(arrays["decoded_ids"], ids, "saved decoder is not argmin of saved scores")
    best = scores.min(-1)
    chosen = np.take_along_axis(scores, ids[..., None], -1).squeeze(-1)
    need(np.all(chosen-best <= ATOL + RTOL*np.abs(best)), "decoder winner outside float32 tolerance")
    sorted_scores = np.sort(scores, axis=-1)
    near = sorted_scores[..., 1]-sorted_scores[..., 0] <= ATOL+RTOL*np.abs(best)
    truth_id = 16*factors[:, 0]+4*factors[:, 1]+factors[:, 2]

    def correctness(decoded):
        decoded_factors = dictionary["factors"][decoded]
        correct = decoded == truth_id[:, None]
        return {
            "decoded_factors": decoded_factors,
            "modality_correct": correct,
            "modality_factor_correct": decoded_factors == factors[:, None],
            "all4correct": correct.all(1),
            "all4agree": (decoded == decoded[:, :1]).all(1),
        }

    flags = correctness(ids)
    for key, value in flags.items():
        if value.dtype.kind == "b":
            need(arrays[key].dtype.kind == "b", "correctness flags must be boolean")
        exact(arrays[key], value, "saved output correctness: " + key)
    if full:
        exact(arrays["target_factors"], factors, "heldout target factors")
        exact(arrays["target_id"], truth_id, "heldout target IDs")
    values = {"losses": arrays["losses"], "utility": arrays["utility"], **flags}
    independent_values = {"losses": losses, "utility": utility, **correctness(independently_decoded)}
    if auxiliary:
        logits = arrays["aux_logits"]
        need(logits.shape == (n, 3, 4) and logits.dtype == np.dtype("float32"), "auxiliary logits shape/dtype")
        decisions = logits.argmax(-1)
        ce = -np.take_along_axis(logsoftmax(logits), factors[..., None], -1).squeeze(-1).mean(1)
        aux_flags = {"aux_factor_correct": decisions == factors,
                     "aux_all3correct": (decisions == factors).all(1)}
        for key, value in aux_flags.items():
            exact(arrays[key], value, "saved auxiliary correctness: " + key)
        if full:
            exact(arrays["aux_decisions"], decisions, "auxiliary argmax")
        errors["auxiliary_ce_max_abs"] = close(arrays["aux_ce"], ce, "auxiliary CE")
        values.update(aux_flags, aux_ce=arrays["aux_ce"])
        independent_values.update(aux_flags, aux_ce=ce)
    recorded = summarize(values)
    independent = summarize(independent_values)
    report = {
        "saved_output_metrics_recomputed": recorded,
        "independent_float64_metrics": independent,
        "native_objective_one_minus_U": float(1-utility.mean()),
        "measurement_errors": errors,
        "decoder_float64_argmin_disagreements": int((ids != independently_decoded).sum()),
        "decoder_near_tie_modality_requests": int(near.sum()),
        "exact_decoder_agreement": bool(np.array_equal(ids, independently_decoded)),
    }
    return report, values


def check_data(arrays, dictionary, split, n):
    need(set(arrays) == {"factors"} | {kind+"_"+str(m) for kind in ("input", "target") for m in range(4)},
         "data NPZ fields")
    factors = arrays["factors"]
    need(factors.shape == (n, 3) and factors.dtype.kind in "iu" and
         ((factors >= 0) & (factors < 4)).all(), "data factors")
    hole = (factors[:, 0] == 3) & (factors[:, 1] == 3)
    need(bool(hole.all()) if split == "ood" else not bool(hole.any()), "data support")
    ids = 16*factors[:, 0]+4*factors[:, 1]+factors[:, 2]
    for m, dim in enumerate(DIMS):
        need(arrays["input_"+str(m)].shape == (n, dim), "input modality shape")
        exact(arrays["target_"+str(m)], dictionary["template_"+str(m)][ids], "target dictionary law")
    return [arrays["target_"+str(m)] for m in range(4)], factors
