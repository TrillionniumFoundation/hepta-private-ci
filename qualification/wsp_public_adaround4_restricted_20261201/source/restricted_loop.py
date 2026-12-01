"""DRAFT numerical body for one fixed, stored-input AdaRound4 endpoint.

This is not a provider/ordinary-owner entry. Runtime admission, all input byte
authentication, durable sink implementation and final one-shot request remain
required before any call. The original full module and author run() are never
executed. There is no main(), automatic download, fallback, or alternate arm.
"""
import hashlib
from observed_loop import LAYERS, LoopObserver


def words(np, x):
    a = np.asarray(x)
    b = a.tobytes(order="C")
    return {"shape": list(a.shape), "dtype": a.dtype.str,
            "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}


def field_pins(np, layers):
    return {n: {k: words(np, a) for k, a in d.items()} for n, d in layers.items()}


def run(np, torch, F, namespace, fl, original_rtn, training_images,
        val_idx, budget, sink):
    if namespace.get("_restricted_ada_once_started"):
        raise ValueError("same numerical body cannot be replayed")
    namespace["_restricted_ada_once_started"] = True
    if (tuple(fl) != LAYERS or tuple(original_rtn) != LAYERS or
        training_images.shape != (50000, 3, 32, 32) or
        training_images.dtype != np.dtype("<f4") or val_idx.dtype != np.dtype("<i8") or
        val_idx.shape != (5000,) or len(np.unique(val_idx)) != 5000 or
        int(val_idx.min()) < 0 or int(val_idx.max()) >= 50000):
        raise ValueError("preauthenticated original shapes")
    if (not torch.cuda.is_available() or torch.cuda.device_count() != 1 or
        torch.cuda.get_device_name(0) != "Tesla T4"):
        raise ValueError("one predeclared T4; no CPU/device fallback")
    original = {"float": field_pins(np, fl), "rtn": field_pins(np, original_rtn),
                "val_idx": words(np, val_idx), "training_images": words(np, training_images)}
    sink("ORIGINAL_FIELD_IDENTITIES", original)
    budget()
    # Exact author selection order, with one public fixed seed. No test/label use.
    train_idx = np.setdiff1d(np.arange(50000), val_idx)
    rng = np.random.default_rng(0)
    selected = rng.choice(train_idx, 1024, replace=False)
    sink("CALIBRATION_INDICES", {"train_index_identity": words(np, train_idx),
                                "selected": selected, "seed": 0})
    calibration = namespace["normalize"](training_images[selected])
    sink("NORMALIZED_CALIBRATION", calibration)
    calib = torch.tensor(calibration, device="cuda:0")
    sink("CALIBRATION_DEVICE_COPY", {"shape": list(calib.shape), "dtype": str(calib.dtype),
                                     "device": str(calib.device)})
    budget()
    observer = LoopObserver(torch, budget, sink)
    # Existing compiled definitions share this exact dictionary. Substitution is
    # confined to transparent observation wrappers around original calls.
    namespace.update({"torch": observer.facade, "F": F, "DEV": "cuda:0",
                      "fl": fl, "calib": calib})
    namespace["layer_op"] = observer.wrap_layer_op(namespace["layer_op"])
    torch.manual_seed(0)
    sink("TRAINING_RNG_SEEDED", {"torch_manual_seed_calls": 1, "seed": 0})
    q = {n: {k: a.copy() for k, a in original_rtn[n].items()} for n in LAYERS}
    observer.phase = "TARGET"
    try:
        targets = namespace["float_targets"]()
        sink("RETURNED_FLOAT_TARGET_KEYS", {"type":type(targets).__name__, "keys":list(targets)})
        if tuple(targets) != LAYERS:
            raise ValueError("five original float targets")
        # Each returned target was already hashed/retained as an identity by
        # the layer wrapper, before its budget check. Full target arrays are
        # not promised as retained output under the cap.
        x = calib
        for n in LAYERS:
            budget()
            observer.begin_layer(n, fl[n]["weight"].size)
            T = namespace["T"]
            w, b, scale = T(fl[n]["weight"]), T(fl[n]["bias"]), T(q[n]["scale"])
            # All defaults/arguments match the original first 4-bit call.
            codes = namespace["adaround_layer"](n, x, targets[n], w, scale, b, 7)
            sink("RETURNED_LAYER_CODES", {"layer": n, "codes": codes})
            observer.end_layer(codes)
            if (not bool(torch.isfinite(codes).all()) or
                not bool((codes == torch.floor(codes)).all()) or
                not bool(((codes >= -7) & (codes <= 7)).all())):
                raise ValueError("finite integral 4-bit returned codes")
            q[n]["q"] = codes.cpu().numpy().astype(np.int32)
            observer.phase = "PREFIX"
            with torch.no_grad():
                shp = (-1,) + (1,) * (w.dim() - 1)
                x = namespace["post"](n, namespace["layer_op"](n, x, codes * scale.view(shp), b))
            sink("QUANTIZED_PREFIX_IDENTITY", {"layer": n, "tensor_identity_only": x})
            budget()
        c = dict(observer.counts)
        sink("FINAL_TRAINING_COUNTS", c)
        required = {"randint_attempted": 50000, "randint_returned": 50000,
            "sampled_indices_returned": 3200000,
            "adam_construct_attempted": 5, "adam_construct_returned": 5,
            "adam_step_attempted": 50000, "adam_step_returned": 50000,
            "zero_grad_attempted": 50000, "zero_grad_returned": 50000,
            "target_layer_forward_attempted": 5, "target_layer_forward_returned": 5,
            "optimization_layer_forward_attempted": 50000, "optimization_layer_forward_returned": 50000,
            "quantized_prefix_forward_attempted": 5, "quantized_prefix_forward_returned": 5,
            "fixed_checkpoints_retained": 50, "failure_checkpoints_retained": 0}
        if c != required:
            raise ValueError("fixed returned/retained census")
        if {"float": field_pins(np, fl), "rtn": field_pins(np, original_rtn),
            "val_idx": words(np, val_idx), "training_images": words(np, training_images)} != original:
            raise ValueError("original bytes changed")
        for n in LAYERS:
            for k in ("scale", "bias"):
                if words(np, q[n][k]) != original["rtn"][n][k]:
                    raise ValueError("scale/bias protection")
        sink("FINAL_QUANTIZED_ENDPOINT", q)
        endpoint = namespace["dequantize"](q)
        sink("ONE_NATIVE_DEQUANTIZED_ENDPOINT", endpoint)
        budget()
        return endpoint, {"status": "TRAINING_RETURNED", "counts": c,
            "recomputed_RTN_calls": 0, "new_editor_calls": 0,
            "completed_backwards_source_implied": 50000,
            "test_forwards_in_this_function": 0,
            "all_cuda_primitives_counted": False}
    except BaseException as exc:
        # Log the actual error/counters before optional remaining-state copying.
        try:
            sink("TRAINING_FAILED", {"type": type(exc).__name__, "message": str(exc),
                "counts": dict(observer.counts), "current_layer": observer.layer,
                "phase": observer.phase})
        finally:
            try:
                prefix = observer.failure_prefix()
                sink("TRAINING_FAILURE_PREFIX", prefix)
            except BaseException as tail:
                # The earlier sink acknowledgement is the last confirmed prefix.
                raise RuntimeError("training failed; failure-state retention also failed") from tail
        raise
