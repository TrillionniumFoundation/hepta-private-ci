"""Independent fixed-point projection, digest and prefix checks on held-out CREMA."""

import media
from media import np, json, sys, Path
from crema_stem import Stem, DIMS, NAMES, BYTE, Q, packet, as_u8
import hashlib
import subprocess


def u64(x):
    return int(x).to_bytes(8, "big")


def digest(b):
    return hashlib.sha256(b).digest()


def vector(q):
    return u64(q.size) + q.astype(">i8").tobytes()


def identifier(slot):
    name = ("modality:crema-" + NAMES[slot]).encode()
    return u64(len(name)) + name


def manifest():
    encoded = b"hepta.neuron.multimodal.manifest.v1" + u64(1) + u64(4)
    for i, (n, m) in enumerate(zip(DIMS, (4, 40, 100, 100))):
        weights = np.tile(np.eye(m, dtype=np.int64), (1, n // m)) * (Q // (n // m))
        data = identifier(i) + u64(1)
        dims = u64(n) + u64(m)
        projection = digest(b"hepta.neuron.multimodal.projector.v1" + data + dims
                            + vector(weights) + vector(np.zeros(m)))
        encoded += data + projection + dims
    return digest(encoded)


def check(binary, base):
    if not __debug__:
        raise ValueError("assertions required")
    data, _ = media.load_cache(base)
    actors, words, _, audio, video = data[-1]
    audio, video = audio[:, :20], video[:, :5]
    a, v = as_u8(audio), as_u8(video)
    md = manifest()
    result = dict(actors=len(set(actors)), clips=len(words), ticks=5,
                  binary=digest(binary.read_bytes()).hex(), manifest=md.hex())
    with Stem(binary) as stem:
        for i, word in enumerate(words):
            for tick in range(5):
                parts = packet(word, a[i, tick*4:tick*4+4], v[i, 0], v[i, tick])
                src = [np.frombuffer(p, "u1").astype(np.int64) * (Q if j == 0 else BYTE)
                       for j, p in enumerate(parts)]
                headers = [identifier(j) + vector(x) for j, x in enumerate(src)]
                for mask in range(15):
                    q, hashes = stem.project(parts, mask)
                    flags = [(mask >> j) & 1 for j in range(4)]
                    x = [np.zeros_like(b) if flags[j] else b for j, b in enumerate(src)]
                    x[1] = x[1].reshape(4, 40).sum(0) // 4
                    expected = np.concatenate([*x, Q * np.array(flags)])
                    assert np.array_equal(q, expected), (tick, mask)
                    order = [j for j in (1, 2, 0, 3) if not flags[j]]
                    source = digest(b"hepta.neuron.multimodal.source.v1" + u64(len(order))
                                    + b"".join(headers[j] for j in order))
                    output = digest(b"hepta.neuron.multimodal.stem.v1" + u64(1) + source
                                    + md + u64(mask) + vector(expected))
                    assert hashes == source + md + output
        result.update(calls=stem.calls, values=stem.calls*248, masks=15,
                      transcript=stem.stream.hexdigest())
    result["rejections"] = []
    for name, data in [("empty", bytes([15]) + bytes(364)), ("truncated", bytes(364)),
                       ("high_mask", bytes([16]) + bytes(364)), ("bad_text", bytes(365)),
                       ("absent_nonzero", bytes([1, 1]) + bytes(363))]:
        proc = subprocess.run([binary], input=data, timeout=5, capture_output=True)
        assert proc.returncode != 0 and not proc.stdout
        if name == "empty":
            assert b"NoModalitiesPresent" in proc.stderr
        result["rejections"].append(name)
    with Stem(binary) as stem:
        for event in (False, True):
            native = stem.states(words, audio, video, event)
            original = media.encode((words, audio, video), event)
            error = [float(np.max(abs(x-y))) for x, y in zip(native, original, strict=True)]
            assert max(error) < 1e-12
            result["event" if event else "plain"] = dict(max_errors=error)
    return result


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, allow_nan=False))
