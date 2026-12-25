"""Complete joint output laws after actual PNG roundtrips, with exact fees."""
import hashlib
import io
import zipfile

import numpy as np
from PIL import Image

import controlled_qvi as model
from physics import q
from static_training import ROUTES

PATHS = tuple(ROUTES.values())
PATH_NAMES = tuple(ROUTES)


def visible_path_weights(tree, mode, static_route=None):
    """Control law construction has no label, target or reward argument."""
    n = len(tree.observed)
    if mode == "sampled":
        result = np.stack([np.exp(tree.nodes[path].log_reach+tree.nodes[path].log_policy[:, 0])
                           for path in PATHS], axis=1)
    elif mode == "static":
        if tuple(static_route) not in PATHS:
            raise ValueError("undeclared static route")
        result = np.zeros((n, len(PATHS)))
        result[:, PATHS.index(tuple(static_route))] = 1.
    elif mode == "greedy":
        result = np.zeros((n, len(PATHS)))
        for i in range(n):
            path = ()
            for _ in range(2):
                action = int(np.argmax(tree.nodes[path].actor_logits[i]))
                if action == 0:
                    break
                path += (action,)
            result[i, PATHS.index(path)] = 1.
    else:
        raise ValueError("unknown declared control mode")
    if not np.allclose(result.sum(axis=1), 1., rtol=0, atol=2e-14):
        raise AssertionError("path law is not normalized")
    return result


def output_laws(tree, labels, targets, indices, png_archive):
    n = len(tree.observed)
    labels, targets, indices = np.asarray(labels), np.asarray(targets), np.asarray(indices)
    if (labels.shape != (n,) or labels.dtype.kind not in "iu" or np.any(labels < 0) or np.any(labels > 9)
            or targets.shape != (n, 64) or not np.isfinite(targets).all()
            or np.any(targets < 0) or np.any(targets > 1) or indices.shape != (n,)):
        raise ValueError("invalid offline output-law targets")
    probabilities, images, hashes, squared_errors, raw_outputs = [], [], [], [], []
    with zipfile.ZipFile(png_archive, "x", zipfile.ZIP_DEFLATED) as archive:
        for name, path in zip(PATH_NAMES, PATHS):
            outputs = tree.nodes[path].outputs
            token = model.log_softmax(outputs[:, :10])[1]
            image = tree.observed.copy()
            image[:, model.MISSING] = q.sigmoid(outputs[:, 10:])
            quantized = np.rint(image*255).astype(np.uint8)
            decoded, path_hashes = np.empty_like(quantized), []
            for i, index in enumerate(indices):
                buffer = io.BytesIO()
                Image.fromarray(quantized[i].reshape(8, 8)).save(buffer, format="PNG")
                raw = buffer.getvalue()
                with Image.open(io.BytesIO(raw)) as read:
                    if read.format != "PNG" or read.mode != "L" or read.size != (8, 8):
                        raise AssertionError("unexpected physical PNG format")
                    decoded[i] = np.asarray(read, dtype=np.uint8).ravel()
                archive.writestr(f"{name}/{int(index):04d}.png", raw)
                path_hashes.append(hashlib.sha256(raw).hexdigest())
            if not np.array_equal(decoded, quantized):
                raise AssertionError("physical PNG roundtrip changed the terminal image")
            probabilities.append(token)
            images.append(decoded)
            hashes.append(path_hashes)
            squared_errors.append(np.mean((decoded.astype(np.float64)/255-targets)**2, axis=1))
            raw_outputs.append(outputs)
    probabilities = np.stack(probabilities, axis=1)
    mse = np.stack(squared_errors, axis=1)
    correct = np.stack([probabilities[np.arange(n), j, labels] for j in range(len(PATHS))], axis=1)
    rewards = np.broadcast_to(.5*(1-mse)[:, :, None], probabilities.shape).copy()
    for i, label in enumerate(labels):
        rewards[i, :, label] += .5
    return {"token_probabilities": probabilities, "image_u8": np.stack(images, axis=1),
            "png_sha256": np.asarray(hashes).T, "mse": mse, "correct_probability": correct,
            "quality_reward_atoms": rewards, "outputs": np.stack(raw_outputs, axis=1),
            "labels": labels, "indices": indices}


def candidate_law(laws, path_weights, *, dynamic):
    probabilities = laws["token_probabilities"]
    if (path_weights.shape != probabilities.shape[:2] or not np.isfinite(path_weights).all()
            or np.any(path_weights < 0)
            or not np.allclose(path_weights.sum(axis=1), 1., rtol=0, atol=2e-14)):
        raise ValueError("invalid candidate path distribution")
    work = np.asarray([model.work(len(path), dynamic=dynamic) for path in PATHS], dtype=np.int64)
    calls = np.asarray([len(path)+1 if dynamic else 0 for path in PATHS], dtype=np.int64)
    atom_probability = path_weights[:, :, None]*probabilities
    atom_reward = laws["quality_reward_atoms"]-model.PRICE*work[None, :, None]
    moments = np.sum(atom_probability*np.exp(-model.ETA*atom_reward), axis=(1, 2))
    if (not np.isfinite(moments).all() or np.any(moments <= 0)
            or not np.allclose(atom_probability.sum(axis=(1, 2)), 1., rtol=0, atol=2e-14)):
        raise FloatingPointError("invalid complete joint terminal law")
    metrics = {"root_ce_eta4": float(-np.log(moments.mean())/model.ETA),
               "mean_conditional_ce_eta4": float(-np.log(moments).mean()/model.ETA),
               "mean_net_reward": float(np.sum(atom_probability*atom_reward, axis=(1, 2)).mean()),
               "mean_token_correct_probability": float(np.sum(path_weights*laws["correct_probability"], axis=1).mean()),
               "mean_png_image_mse": float(np.sum(path_weights*laws["mse"], axis=1).mean()),
               "mean_work": float((path_weights @ work).mean()),
               "mean_controller_calls": float((path_weights @ calls).mean()),
               "maximum_work_on_evaluated_contexts": int(work[np.any(path_weights > 0, axis=0)].max()),
               "contexts": len(path_weights), "png_roundtrip_exact": True}
    arrays = {"atom_probability": atom_probability, "atom_reward": atom_reward,
              "conditional_moment": moments, "path_weights": path_weights,
              "work_per_path": work, "controller_calls_per_path": calls}
    return metrics, arrays


def execution_law(execution, labels, targets, indices, png_archive):
    """Ten-atom law from outputs of an actual static/greedy lazy execution."""
    probabilities = execution["token_probabilities"]
    images = execution["image_u8"]
    n = len(images)
    if (labels.shape != (n,) or labels.dtype.kind not in "iu" or targets.shape != (n, 64)
            or indices.shape != (n,) or np.any(labels < 0) or np.any(labels > 9)
            or not np.isfinite(targets).all() or np.any(targets < 0) or np.any(targets > 1)):
        raise ValueError("invalid offline terminal targets")
    decoded, hashes = np.empty_like(images), []
    with zipfile.ZipFile(png_archive, "x", zipfile.ZIP_DEFLATED) as archive:
        for i, index in enumerate(indices):
            buffer = io.BytesIO()
            Image.fromarray(images[i].reshape(8, 8)).save(buffer, format="PNG")
            raw = buffer.getvalue()
            with Image.open(io.BytesIO(raw)) as read:
                if read.format != "PNG" or read.mode != "L" or read.size != (8, 8):
                    raise AssertionError("unexpected terminal PNG format")
                decoded[i] = np.asarray(read, dtype=np.uint8).ravel()
            archive.writestr(f"{int(index):04d}.png", raw)
            hashes.append(hashlib.sha256(raw).hexdigest())
    if not np.array_equal(decoded, images):
        raise AssertionError("terminal PNG roundtrip changed pixels")
    mse = np.mean((decoded.astype(np.float64)/255-targets)**2, axis=1)
    rewards = np.broadcast_to((.5*(1-mse)-model.PRICE*execution["charged_work"])[:, None], probabilities.shape).copy()
    rewards[np.arange(n), labels] += .5
    moment = np.sum(probabilities*np.exp(-model.ETA*rewards), axis=1)
    if (not np.isfinite(moment).all() or np.any(moment <= 0)
            or not np.allclose(probabilities.sum(axis=1), 1., rtol=0, atol=2e-14)):
        raise FloatingPointError("invalid executed joint terminal law")
    metrics = {"root_ce_eta4": float(-np.log(moment.mean())/model.ETA),
               "mean_conditional_ce_eta4": float(-np.log(moment).mean()/model.ETA),
               "mean_net_reward": float(np.sum(probabilities*rewards, axis=1).mean()),
               "mean_token_correct_probability": float(probabilities[np.arange(n), labels].mean()),
               "mean_png_image_mse": float(mse.mean()),
               "mean_work": float(execution["charged_work"].mean()),
               "mean_controller_calls": float(execution["controller_calls"].mean()),
               "maximum_work_on_evaluated_contexts": int(execution["charged_work"].max()),
               "contexts": n, "png_roundtrip_exact": True}
    arrays = {"atom_probability": probabilities, "atom_reward": rewards, "conditional_moment": moment,
              "image_u8": decoded, "png_sha256": np.asarray(hashes), "labels": labels, "indices": indices,
              "mse": mse, "outputs": execution["outputs"], "sampled_tokens": execution["sampled_tokens"],
              "routes": execution["routes"], "generations": execution["generations"],
              "charged_work": execution["charged_work"], "controller_calls": execution["controller_calls"]}
    return metrics, arrays
