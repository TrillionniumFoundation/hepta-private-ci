"""Controlled any-subset inputs and canonical four-modal synthetic targets.

This task has structured class tokens, not natural language. All visible
continuous values are reconstructed from the actual output quantization lattice.
The four independent factors specify a task distribution, not an observer of
real-world semantics. Existing restoration datasets and studies are unchanged.
"""

import hashlib
import json
import math
import re

import numpy as np

from .observable_codec_v3 import quantize_sample, validate_observation


PROFILE = "hepta.conditional-mechanism.integer-observable.v4"
MODALITIES = ("image", "audio", "video", "text")
SUBSETS = tuple(range(1, 16))
SHAPE_PRIOR = (.55, .25, .15, .05)
TONE_PRIOR = (.4, .3, .2, .1)


def array_identity(values):
    """Identity of a numeric observation/public map, with no pickle metadata."""
    h = hashlib.sha256()
    for key in sorted(values):
        value = np.asarray(values[key])
        if value.dtype.hasobject:
            raise ValueError("Object arrays cannot define an observable identity")
        h.update(json.dumps([key, value.dtype.str, list(value.shape)], separators=(",", ":")).encode())
        h.update(np.ascontiguousarray(value).tobytes())
    return h.hexdigest()


def observation_from_factors(shape, tone, cx, cy, phase):
    if (type(shape) is not int or type(tone) is not int or shape not in range(4) or tone not in range(4)
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in (cx, cy, phase))
            or not 5. <= cx <= 10. or not 5. <= cy <= 10. or not -.1 <= phase <= .1):
        raise ValueError("Synthetic latent factors are outside the declared task")
    yy, xx = np.mgrid[:16, :16]
    colour = np.eye(3)[shape % 3] * .7 + .15
    frames = []
    for step in range(4):
        dx, dy = xx - cx - .6 * step, yy - cy
        if shape == 0:
            mask = dx * dx + dy * dy < 13
        elif shape == 1:
            mask = (np.abs(dx) < 3.5) & (np.abs(dy) < 3.5)
        elif shape == 2:
            mask = np.abs(dx) + np.abs(dy) < 5
        else:
            mask = (np.abs(dx) < 1.8) | (np.abs(dy) < 1.8)
        frame = np.full((3, 16, 16), .04, dtype=np.float64)
        frame[:, mask] = colour[:, None]
        frames.append(frame)
    video = np.stack(frames)
    audio = .5 * np.sin(2 * np.pi * (tone + 2) * np.arange(1024) / 128 + phase)
    return quantize_sample({"image": video[2].copy(), "audio": audio, "video": video,
                            "text": np.array([shape, tone], dtype=np.int64)})


def source(source_id, namespace):
    if (type(source_id) is not int or not 0 <= source_id < 2 ** 31 or type(namespace) is not str
            or re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,159}", namespace) is None):
        raise ValueError("A bounded source identity and explicit data namespace are required")
    key = f"{PROFILE}:{namespace}:{source_id}"
    seed = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "little")
    rng = np.random.Generator(np.random.PCG64(seed))
    shape = int(rng.choice(4, p=SHAPE_PRIOR))
    tone = int(rng.choice(4, p=TONE_PRIOR))
    cx, cy = (float(x) for x in rng.uniform(5., 10., 2))
    phase = float(rng.uniform(-.1, .1))
    observation = observation_from_factors(shape, tone, cx, cy, phase)
    return observation, {"profile": PROFILE, "namespace": namespace, "source_id": source_id,
        "seed": seed, "factors": {"shape": shape, "tone": tone, "cx": cx, "cy": cy, "phase": phase},
        "observation_sha256": array_identity(observation), "numpy_version": np.__version__,
        "real_language_or_natural_media": False, "finite_prng_independence_certified": False}


def public_input(observation, subset):
    """The task constructor may expose specified factors; the model sees only x.

    Text presence means a literal structured class instruction. Absent media
    have both zero values and zero masks. The namespace/id/private factors are
    deliberately excluded from the model input schema.
    """
    observation = validate_observation(observation)
    if type(subset) is not int or subset not in SUBSETS:
        raise ValueError("Select one of the fifteen nonempty modality subsets")
    public = {}
    for bit, name in enumerate(MODALITIES[:3]):
        value = observation[name].astype(np.float64) / (32767. if name == "audio" else 255.)
        mask = np.ones_like(value)
        if name == "image":
            mask[:, :, 6:10] = 0.
        elif name == "audio":
            mask[256:768] = 0.
        else:
            mask[1:3] = 0.
        if not (subset & (1 << bit)):
            mask[:] = 0.
        # Multiplication by a zero mask leaves IEEE negative-zero sign bits
        # which still encode a hidden audio waveform. Erase absent values at
        # the byte level, including holes in a partially observed modality.
        public[name], public[name + "_mask"] = np.where(mask != 0., value, np.zeros_like(value)), mask
    shape, tone = (int(x) for x in observation["text"])
    if shape >= 4 or tone >= 4:
        raise ValueError("The synthetic task's instruction vocabulary has four classes per factor")
    public["tokens"] = np.array([1, 2 + shape, 6 + tone] if subset & 8 else [0, 0, 0], dtype=np.int64)
    return public


def oracle_text_laws(observation, subset):
    """Return only conditional label laws justified by the independent factors.

    Partial image/video pixels are not assumed to identify their shape. The
    sound prior is exact when neither audio nor a text instruction is present;
    the shape prior is exact for audio-only input. Other unknown laws are None.
    """
    public_input(observation, subset)
    if subset & 8:
        shape, tone = (int(x) for x in observation["text"])
        return {"shape": tuple(float(i == shape) for i in range(4)),
                "tone": tuple(float(i == tone) for i in range(4))}
    return {"shape": SHAPE_PRIOR if subset == 2 else None,
            "tone": TONE_PRIOR if not (subset & 2) else None}


def tensor_task(observation, subset):
    import torch

    observation = validate_observation(observation)
    public = {k: torch.from_numpy(v.copy()).unsqueeze(0) for k, v in public_input(observation, subset).items()}
    target = {name: torch.from_numpy(value.astype(np.float64) / (32767. if name == "audio" else 255.)).unsqueeze(0)
              for name, value in observation.items() if name != "text"}
    target["text"] = torch.from_numpy(observation["text"].copy()).unsqueeze(0)
    return public, target
