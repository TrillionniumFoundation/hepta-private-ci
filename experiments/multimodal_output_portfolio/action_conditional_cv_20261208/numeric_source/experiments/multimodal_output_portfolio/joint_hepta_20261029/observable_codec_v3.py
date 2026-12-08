"""Separate lossless observable profile for a proper four-modality likelihood.

PNG, the existing signed PCM lattice, lossless timed RGB APNG and two literal
ontology labels define the observable alphabet. This does not change any old
GIF execution profile, frozen study, or semantic qualification threshold.
"""

import hashlib
from pathlib import Path
import re
import wave

import numpy as np
from PIL import Image


PROFILE = "hepta.four-modal-observable.lossless-apng.v3"
SHAPES = {"image": (3, 16, 16), "audio": (1024,), "video": (4, 3, 16, 16), "text": (2,)}
FILES = {"image": "image.png", "audio": "audio.wav", "video": "video.apng", "text": "text.txt"}
AUDIO_RATE = 2048
FRAME_MS = 120


def validate_observation(observation):
    """Copy a complete integer observation; no clipping, palette repair or fill."""
    if type(observation) is not dict or set(observation) != set(SHAPES):
        raise ValueError("All four declared observable modalities are required")
    result = {}
    for modality, shape in SHAPES.items():
        array = np.asarray(observation[modality])
        if array.shape != shape or not np.issubdtype(array.dtype, np.integer):
            raise ValueError("Observable values must have the declared integer shape")
        low, high = (-32767, 32767) if modality == "audio" else (0, 255)
        if modality == "text":
            if not (0 <= array[0] < 63 and 0 <= array[1] < 17):
                raise ValueError("Text is outside the declared two-label ontology")
        elif np.any(array < low) or np.any(array > high):
            raise ValueError("Observable value is outside the registered quantizer support")
        dtype = "<i2" if modality == "audio" else np.int64 if modality == "text" else np.uint8
        result[modality] = np.array(array, dtype=dtype, copy=True, order="C")
    return result


def quantize_sample(sample):
    """Nearest-even quantization; real continuous-law ties have zero mass.

    The mathematical likelihood is for ideal Gaussian draws and real-valued
    transforms, not an assertion that a finite PRNG has a continuous density.
    """
    if type(sample) is not dict or set(sample) != set(SHAPES):
        raise ValueError("A complete four-modal pre-codec sample is required")
    result = {}
    for modality, shape in SHAPES.items():
        value = np.asarray(sample[modality])
        if value.shape != shape:
            raise ValueError("Pre-codec shape changed")
        if modality == "text":
            result[modality] = value.copy()
            continue
        lower = -1. if modality == "audio" else 0.
        if (not np.issubdtype(value.dtype, np.floating) or not np.isfinite(value).all()
                or np.any(value < lower) or np.any(value > 1.)):
            raise ValueError("Pre-codec values are nonfinite or outside the transform range")
        scale = 32767 if modality == "audio" else 255
        result[modality] = np.rint(value.astype(np.float64) * scale).astype(np.int64)
    return validate_observation(result)


def read_observation(directory):
    directory = Path(directory)
    if {p.name for p in directory.iterdir()} != set(FILES.values()):
        raise ValueError("Observable bundle has missing or undeclared files")
    if any((directory / name).is_symlink() for name in FILES.values()):
        raise ValueError("Observable bundle cannot refer to mutable symbolic links")
    with Image.open(directory / FILES["image"]) as handle:
        if handle.format != "PNG" or handle.mode != "RGB" or getattr(handle, "n_frames", 1) != 1:
            raise ValueError("Static RGB PNG contract changed")
        image = np.asarray(handle).copy().transpose(2, 0, 1)
    with wave.open(str(directory / FILES["audio"]), "rb") as handle:
        if (handle.getnchannels(), handle.getsampwidth(), handle.getframerate(), handle.getcomptype(), handle.getnframes()) != (1, 2, AUDIO_RATE, "NONE", 1024):
            raise ValueError("PCM shape/clock contract changed")
        audio = np.frombuffer(handle.readframes(1024), dtype="<i2").copy()
    with Image.open(directory / FILES["video"]) as handle:
        if handle.format != "PNG" or handle.info.get("default_image", False):
            raise ValueError("APNG must contain only the four timed frames")
        frames = []
        for index in range(getattr(handle, "n_frames", 1)):
            handle.seek(index)
            duration = handle.info.get("duration")
            if (type(duration) not in (int, float) or not np.isfinite(duration)
                    or duration <= 0 or duration % FRAME_MS or duration > 4 * FRAME_MS):
                raise ValueError("APNG clock changed")
            array = np.asarray(handle.convert("RGB")).copy().transpose(2, 0, 1)
            frames.extend([array] * int(duration / FRAME_MS))
    if len(frames) != 4:
        raise ValueError("APNG did not preserve the complete four-frame clock")
    text = (directory / FILES["text"]).read_text(encoding="utf-8")
    match = re.fullmatch(r"action=(0|[1-9][0-9]*);sound=(0|[1-9][0-9]*)\n", text)
    if match is None:
        raise ValueError("Text is not the canonical observable syntax")
    observation = validate_observation({"image": image, "audio": audio,
                                        "video": np.stack(frames), "text": np.array([int(x) for x in match.groups()])})
    hashes = {name: hashlib.sha256((directory / file).read_bytes()).hexdigest() for name, file in FILES.items()}
    return observation, hashes


def write_observation(observation, directory):
    """Publish one new bundle and require exact decoded integer/clock identity."""
    observation = validate_observation(observation)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    Image.fromarray(observation["image"].transpose(1, 2, 0)).save(directory / FILES["image"], format="PNG")
    with wave.open(str(directory / FILES["audio"]), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(AUDIO_RATE)
        handle.writeframes(observation["audio"].astype("<i2", copy=False).tobytes())
    frames = [Image.fromarray(frame.transpose(1, 2, 0)) for frame in observation["video"]]
    # Pillow can collapse four identical frames to a static PNG and discard
    # their clock. A fixed alternating disposal pattern prevents that merge;
    # SOURCE blending still emits exactly the requested visible RGB frames.
    frames[0].save(directory / FILES["video"], format="PNG", save_all=True,
                   append_images=frames[1:], duration=FRAME_MS, loop=0,
                   default_image=False, disposal=(0, 1, 0, 1), blend=0, optimize=False)
    labels = observation["text"]
    (directory / FILES["text"]).write_text(f"action={labels[0]};sound={labels[1]}\n", encoding="utf-8")
    recovered, hashes = read_observation(directory)
    if any(not np.array_equal(observation[name], recovered[name]) for name in SHAPES):
        raise RuntimeError("Lossless observable codec failed its complete readback contract")
    return recovered, hashes
