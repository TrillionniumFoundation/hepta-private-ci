"""Fixed, non-learned speech preprocessing. No model or dataset imports."""
import hashlib
import math
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import resample_poly

MAX_FRAMES = 16000 * 60
MAX_ENCODED_BYTES = 4 * 1024 * 1024
FFMPEG_SHA256 = "51ed6e2755d9e0a99607670e0783784be02bde417c933e7fc41ec5693b450983"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def streaminfo(raw):
    require(type(raw) is bytes and 42 <= len(raw) <= MAX_ENCODED_BYTES, "bounded encoded FLAC")
    require(raw[:4] == b"fLaC" and raw[4] & 0x7f == 0 and raw[5:8] == b"\x00\x00\x22", "first FLAC metadata is exact STREAMINFO")
    block = raw[8:42]
    packed = int.from_bytes(block[10:18], "big")
    rate = packed >> 44
    channels = ((packed >> 41) & 7) + 1
    bits = ((packed >> 36) & 31) + 1
    frames = packed & ((1 << 36) - 1)
    require((rate, channels, bits) == (16000, 1, 16) and 0 < frames <= MAX_FRAMES, "fixed 16 kHz mono 16-bit bounded source")
    md5 = block[18:34]
    require(md5 != bytes(16), "original FLAC contains an explicit decoded-PCM checksum")
    return {"sample_rate": rate, "channels": channels, "bits_per_sample": bits,
            "frames": frames, "PCM_MD5": md5.hex()}


def decode_flac(raw, ffmpeg="/usr/bin/ffmpeg"):
    info = streaminfo(raw)
    require(digest(Path(ffmpeg).read_bytes()) == FFMPEG_SHA256, "qualified decoder binary")
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "1",
               "-f", "flac", "-i", "pipe:0", "-map", "0:a:0", "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"]
    result = subprocess.run(command, input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
    require(result.returncode == 0 and not result.stderr, "clean lossless decoder completion")
    pcm = result.stdout
    require(len(pcm) == 2 * info["frames"], "decoder output length equals original STREAMINFO")
    require(hashlib.md5(pcm).hexdigest() == info["PCM_MD5"], "decoded PCM exactly matches embedded FLAC checksum")
    return pcm, {**info, "encoded_FLAC_sha256": digest(raw), "full_PCM16_16k_sha256": digest(pcm),
                 "encoded_bytes": len(raw), "decoded_bytes": len(pcm), "decoder_checksum_pass": True}


def quantize(samples):
    require(isinstance(samples, np.ndarray) and samples.ndim == 1 and samples.dtype == np.float64,
            "one-dimensional float64 quantizer input")
    require(bool(np.isfinite(samples).all()), "finite quantizer input")
    rounded = np.rint(samples * np.float64(32768))
    return np.clip(rounded, -32768, 32767).astype("<i2")


def resample_pcm(pcm_16k, coefficient_bytes):
    require(type(pcm_16k) is bytes and 0 < len(pcm_16k) <= 2 * MAX_FRAMES and len(pcm_16k) % 2 == 0,
            "bounded signed PCM16 input")
    require(type(coefficient_bytes) is bytes and len(coefficient_bytes) == 41 * 8, "frozen 41-tap float64 FIR")
    h = np.frombuffer(coefficient_bytes, dtype="<f8").copy()
    require(bool(np.isfinite(h).all()) and bool(np.array_equal(h, h[::-1])), "finite symmetric FIR")
    x = np.frombuffer(pcm_16k, dtype="<i2").astype(np.float64) / np.float64(32768)
    converted = resample_poly(x, up=1, down=2, window=h, padtype="constant", cval=0)
    require(converted.dtype == np.float64 and len(converted) == (len(x) + 1) // 2
            and bool(np.isfinite(converted).all()), "fixed resampler shape and finite output")
    pcm_8k = quantize(converted).tobytes()
    n = min(4096, len(pcm_8k) // 2)
    prefix = pcm_8k[:2 * n] + bytes(2 * (4096 - n))
    require(len(prefix) == 8192 and 0 < n <= 4096, "fixed valid prefix")
    record = {"full_PCM16_8k_sha256": digest(pcm_8k), "padded_4096_PCM16_8k_sha256": digest(prefix),
              "length_plus_prefix_sha256": digest(n.to_bytes(4, "little") + prefix),
              "resampled_frames": len(pcm_8k) // 2, "valid_samples": n, "prefix_bytes": len(prefix)}
    return prefix, record


def reference_resample(pcm_16k, coefficient_bytes):
    """Slow fixture-only direct convolution; never used for candidate selection."""
    h = np.frombuffer(coefficient_bytes, dtype="<f8")
    x = np.frombuffer(pcm_16k, dtype="<i2").astype(np.float64) / np.float64(32768)
    return np.array([math.fsum(float(h[j]) * float(x[2 * t + 20 - j])
                              for j in range(41) if 0 <= 2 * t + 20 - j < len(x))
                     for t in range((len(x) + 1) // 2)], dtype=np.float64)
