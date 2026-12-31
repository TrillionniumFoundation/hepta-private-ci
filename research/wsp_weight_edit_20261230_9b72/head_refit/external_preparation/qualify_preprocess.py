"""Qualify the declared preprocessor with public synthetic numeric fixtures only."""
import hashlib
import importlib.metadata
import inspect
import json
import math
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import time

import numpy as np
import pyarrow
import pyarrow._parquet
import scipy
import scipy.signal
import scipy.signal._upfirdn_apply
import numpy._core._multiarray_umath

import preprocess_math as prep

HERE = Path(__file__).resolve().parent


def pin(path):
    p = Path(path).resolve()
    raw = p.read_bytes()
    return {"path": str(p), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    started, cpu = time.monotonic(), time.process_time()
    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    plan = json.loads((HERE / "SCIENTIFIC_PLAN.declared.public.json").read_bytes())
    expected = plan["preprocessing"]
    assert platform.python_version() == expected["preparation_python"]
    for package in ("numpy", "scipy", "pyarrow"):
        assert importlib.metadata.version(package) == expected[package]
    assert pin("/usr/bin/ffmpeg")["sha256"] == expected["ffmpeg_executable_sha256"]
    h = scipy.signal.firwin(41, 0.5, window=("kaiser", 5.0), scale=True).astype("<f8")
    coefficients = h.tobytes()
    assert len(coefficients) == 328 and np.array_equal(h, h[::-1]) and np.isfinite(h).all()
    assert abs(math.fsum(map(float, h)) - 1) < 2e-15
    fixtures = {
        "single_sample": np.array([12345], dtype="<i2"),
        "odd_length_ramp": np.arange(-80, 81, dtype="<i2") * 251,
        "even_length_constant": np.full(128, 8192, dtype="<i2"),
        "impulse": np.array([0] * 64 + [30000] + [0] * 64, dtype="<i2"),
        "alternating": np.array([12000, -12000] * 128, dtype="<i2"),
        "zeros": np.zeros(73, dtype="<i2"),
    }
    rows = []
    for name, values in fixtures.items():
        raw = values.tobytes()
        direct = prep.reference_resample(raw, coefficients)
        actual = scipy.signal.resample_poly(values.astype(np.float64) / 32768, 1, 2,
                                           window=h.copy(), padtype="constant", cval=0)
        assert len(actual) == (len(values) + 1) // 2
        error = float(np.max(np.abs(actual - direct)))
        assert error <= 8e-16
        prefix, meta = prep.resample_pcm(raw, coefficients)
        assert prefix[:2 * meta["valid_samples"]] == prep.quantize(actual).tobytes()[:8192]
        assert prefix[2 * meta["valid_samples"]:] == bytes(8192 - 2 * meta["valid_samples"])
        rows.append({"fixture": name, "frames": len(values), "max_direct_convolution_error": error,
                     "PCM16_16k_sha256": prep.digest(raw), **meta})
    ties = np.array([.5, 1.5, 2.5, -.5, -1.5, -2.5, 40000, -40000], dtype=np.float64) / 32768
    assert prep.quantize(ties).tolist() == [0, 2, 2, 0, -2, -2, 32767, -32768]
    # This is a public ramp fixture, not a sampled target or music recording.
    source = np.arange(-3000, 3000, dtype="<i2").tobytes()
    with tempfile.TemporaryDirectory(prefix="hepta-stage-e-flac-fixture-") as temporary:
        root = Path(temporary)
        pcm_path, flac_path = root / "fixture.s16le", root / "fixture.flac"
        pcm_path.write_bytes(source)
        command = ["/usr/bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-threads", "1",
                   "-f", "s16le", "-ar", "16000", "-ac", "1", "-i", str(pcm_path), "-c:a", "flac", str(flac_path)]
        subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        encoded = flac_path.read_bytes()
        decoded, decoder = prep.decode_flac(encoded)
        assert decoded == source
        invalid_header = bytearray(encoded)
        invalid_header[4] = 1
        try:
            prep.streaminfo(bytes(invalid_header))
        except ValueError:
            pass
        else:
            raise AssertionError("malformed FLAC accepted")
        invalid_checksum = bytearray(encoded)
        invalid_checksum[26] ^= 1
        try:
            prep.decode_flac(bytes(invalid_checksum))
        except ValueError:
            pass
        else:
            raise AssertionError("incorrect PCM checksum accepted")
    sources = [Path(__file__), HERE / "preprocess_math.py", HERE / "SCIENTIFIC_PLAN.declared.public.json",
               Path(inspect.getsourcefile(scipy.signal.resample_poly)), Path(inspect.getsourcefile(scipy.signal.firwin)),
               Path(scipy.signal._upfirdn_apply.__file__), Path(numpy._core._multiarray_umath.__file__),
               Path(pyarrow._parquet.__file__), Path("/usr/bin/ffmpeg")]
    child1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"schema": "hepta.speech-stage-e.preprocess-qualification.v1", "status": "PASS_PUBLIC_SYNTHETIC_FIXTURES_ONLY",
        "python": platform.python_version(), "executable": sys.executable,
        "packages": {n: importlib.metadata.version(n) for n in ("numpy", "scipy", "pyarrow")},
        "sources": [pin(p) for p in sources], "FIR": {"file": "RESAMPLE_COEFFICIENTS.f64le", "bytes": 328,
            "sha256": prep.digest(coefficients), "tap_count": 41, "taps_hex": [float(x).hex() for x in h]},
        "fixtures": rows, "nearest_ties_to_even_and_clipping_pass": True, "lossless_FLAC_fixture": decoder,
        "invalid_header_rejected": True, "invalid_decoded_PCM_checksum_rejected": True,
        "candidate_parquet_downloads": 0, "candidate_audio_decodes": 0, "checkpoint_loads": 0, "model_calls": 0,
        "synthetic_FLAC_encodes": 1, "synthetic_FLAC_decode_invocations": 2,
        "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu,
        "children_CPU_seconds": child1.ru_utime + child1.ru_stime - child0.ru_utime - child0.ru_stime,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}
    with (HERE / "RESAMPLE_COEFFICIENTS.f64le").open("xb") as f:
        f.write(coefficients)
    raw = (json.dumps(result, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()
    with (HERE / "PREPROCESS_QUALIFICATION.public.json").open("xb") as f:
        f.write(raw)
    print(json.dumps({"status": result["status"], "qualification_bytes": len(raw),
        "qualification_sha256": prep.digest(raw), "FIR_sha256": prep.digest(coefficients),
        "wall_seconds": result["wall_seconds"], "CPU_seconds": result["CPU_seconds"],
        "children_CPU_seconds": result["children_CPU_seconds"], "candidate_audio_decodes": 0}))


if __name__ == "__main__":
    main()
