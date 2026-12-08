"""Rebuild only the historical audio calibration/development splits.

Every downloaded WAV and decoded PCM is checked against the original source
manifest before applying the pinned feature function. Test labels are never
read or used. This script does not fit a model or tune the feature function.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import time
import urllib.request

import numpy as np
from scipy.io import wavfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("pinned_audio_features", args.source)
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    wanted = {"old_cal", "old_dev", "new_cal", "new_dev"}
    rows = [line.split("\t") for line in args.manifest.read_text().splitlines()[1:]]
    rows = [row for row in rows if row[0] in wanted]
    assert len(rows) == 1560
    args.output.mkdir(parents=True, exist_ok=True)
    cache = args.output / "wav_cache"
    cache.mkdir(exist_ok=True)
    started = time.perf_counter()

    def get(row):
        part, corpus, filename, wav_sha, pcm_sha = row
        target = cache / (corpus + "_" + filename)
        if target.exists():
            raw = target.read_bytes()
        else:
            if corpus == "FSDD":
                url = "https://raw.githubusercontent.com/Jakobovski/free-spoken-digit-dataset/26eb9aaf76e81b692f806f9140c2d2777410d7a1/recordings/" + filename
            elif corpus == "AudioMNIST":
                speaker = filename.split("_")[1]
                url = "https://raw.githubusercontent.com/soerenab/AudioMNIST/630d7dab4c040882834de6fa21baf9a60372accd/data/" + speaker + "/" + filename
            else:
                raise ValueError("Unknown corpus")
            with urllib.request.urlopen(url, timeout=40) as response:
                raw = response.read()
            if digest(raw) != wav_sha:
                raise ValueError("WAV source checksum mismatch: " + filename)
            target.write_bytes(raw)
        if digest(raw) != wav_sha:
            raise ValueError("Cached WAV source checksum mismatch: " + filename)
        hz, audio = wavfile.read(io.BytesIO(raw))
        identity = digest(str((hz, audio.shape, audio.dtype)).encode() + audio.tobytes())
        if identity != pcm_sha:
            raise ValueError("PCM identity mismatch: " + filename)
        return part, filename, original.features(audio, hz)

    features = {}
    failures = []
    with ThreadPoolExecutor(max_workers=16) as executor:
        futures = {executor.submit(get, row): row for row in rows}
        for i, future in enumerate(as_completed(futures), 1):
            try:
                part, name, x = future.result()
                features[(part, name)] = x
            except Exception as exc:
                failures.append({"row": futures[future], "type": type(exc).__name__, "message": str(exc)})
            if i % 200 == 0:
                print(json.dumps({"completed": i, "total": len(rows), "failures": len(failures)}), flush=True)
    if failures:
        (args.output / "RESTORE_FAILURES.json").write_text(json.dumps(failures, indent=2))
        raise RuntimeError(f"{len(failures)} immutable source downloads failed; see receipt")
    expected = json.loads(args.expected.read_text())["parts"]
    results = {}
    for part in sorted(wanted):
        selected = [row for row in rows if row[0] == part]
        names = [row[2] for row in selected]
        x = np.array([features[(part, name)] for name in names])
        y = np.array([int(name.split("_")[0]) for name in names])
        speaker = np.array([name.split("_")[1] for name in names])
        destination = args.output / (part + ".npz")
        np.savez_compressed(destination, x=x, y=y, speaker=speaker, record=np.array(names))
        sha = digest(destination.read_bytes())
        results[part] = {"records": len(names), "sha256": sha, "original_sha256": expected[part]["sha256"], "byte_identical": sha == expected[part]["sha256"]}
    report = {"source_manifest_sha256": digest(args.manifest.read_bytes()), "feature_source_sha256": digest(args.source.read_bytes()), "verified_wavs_and_pcm": len(rows), "splits": results, "elapsed_wall_seconds": time.perf_counter() - started}
    (args.output / "RESTORE.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
