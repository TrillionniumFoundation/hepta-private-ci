"""Local, one-shot framing for fixed HCSN 17-bit PCM events. POSIX filesystem."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
PCM = HERE.parent / "causal_pcm_20261229"
STEM = HERE.parent / "causal_stem_20261229"
LEX = HERE.parent / "causal_lex_session_20261229"
sys.path[:0] = [str(PCM), str(LEX)]
import packet as codec

VERSION = "hcsn-pcm17-v1"
MAGIC = b"HCSNPCM1"
RATE, BLOCK = 8000, 4096
MAX_SAMPLES = ((1 << 32)-1-36)//2  # canonical mono S16 WAV RIFF length
HEADER = struct.Struct("<8s16sHHHQI8sQ32s")
SOURCES = {
    PCM / "packet.py": "e15d3d02f154115e0afcb79937885d797882f554d3af8e566c0d76481611464b",
    PCM / "pcm.py": "201672ba2e48fb4a7072ce1dd863695de651a476b03c8483a0343042caa61b9f",
    STEM / "stem.py": "4b022b2287d34e19db6cb57604ebe4563e519f546c6a117ecd7b2c0e23de2239",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def check_sha(text):
    require(type(text) is str and len(text) == 64 and
            all(ch in "0123456789abcdef" for ch in text), "external digest format")


def check_profile(version, L):
    require(type(version) is str and version == VERSION, "codebook version")
    require(type(L) is int and L in (32, 64), "slot count")
    for path, expected in SOURCES.items():
        require(digest(path.read_bytes()) == expected, "codebook source")
    require(Path(codec.__file__).resolve() == PCM / "packet.py" and
            Path(sys.modules["pcm"].__file__).resolve() == PCM / "pcm.py" and
            Path(sys.modules["stem"].__file__).resolve() == STEM / "stem.py" and
            (codec.N, codec.BANDS, codec.Q, codec.ALPHABET) ==
            (BLOCK, 4, 1 << 24, 1 << 17), "codebook identity")


@dataclass(frozen=True)
class Expected:
    sha256: str
    version: str
    L: int


@dataclass(frozen=True)
class Lexical:
    """Read-only view exposing only the control fields required by session.Store."""
    control: Path
    size: str
    pin: str

    @property
    def current(self):
        return self.control / "latest.json"


@contextmanager
def live(binding):
    if binding is None:
        yield (b"", 0, bytes(32))
        return
    require(type(binding) is Lexical and isinstance(binding.control, Path), "session")
    check_sha(binding.pin)
    import session
    require(Path(session.__file__).resolve() == LEX / "session.py" and
            binding.size in session.SIZES, "lexical profile")
    # Reuse the existing control lock and current-revision verifier. Do not
    # initialize Store, which would create directories, or open lexical weights.
    with session.Store.lock(binding, False):
        record = session.Store._meta(binding, binding.pin)
        yield (binding.size.encode("ascii"), record["revision"], bytes.fromhex(binding.pin))


def rows(samples):
    require(type(samples) is int and 0 < samples <= MAX_SAMPLES, "sample count")
    return (samples+BLOCK-1)//BLOCK


def header(samples, L, bound):
    return HEADER.pack(MAGIC, VERSION.encode("ascii"), RATE, BLOCK, L, samples,
                       rows(samples), *bound)


def _verify(data, expected, bound):
    """Immutable bytes are checked before any state words or PCM can be opened."""
    require(type(data) is bytes and type(expected) is Expected, "external expectation")
    check_sha(expected.sha256)
    require(digest(data) == expected.sha256, "external digest mismatch")
    require(len(data) >= HEADER.size, "short header")
    n = HEADER.unpack_from(data)[5]
    require(data[:HEADER.size] == header(n, expected.L, bound), "profile or session mismatch")
    require(len(data) == HEADER.size+6*expected.L*rows(n), "wire length")
    return n


@contextmanager
def destination(folder, leaf):
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=False, exist_ok=False)
    path = folder / leaf
    created = False
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(fd, "wb") as stream:
            yield stream
    except BaseException:
        if created:
            path.unlink(missing_ok=True)
        folder.rmdir()
        raise


def encode(source, new_dir, L, binding=None):
    check_profile(VERSION, L)
    with live(binding) as bound, wave.open(str(source), "rb") as wav:
        require((wav.getnchannels(), wav.getframerate(), wav.getsampwidth(),
                 wav.getcomptype()) == (1, RATE, 2, "NONE"), "mono S16LE 8kHz WAV")
        n = wav.getnframes()
        first = header(n, L, bound)
        pin = sha256(first)
        with destination(new_dir, "audio.hpcm") as f:
            f.write(first)
            for i in range(rows(n)):
                count = min(BLOCK, n-i*BLOCK)
                raw = wav.readframes(count)
                require(len(raw) == 2*count, "truncated PCM")
                x = np.zeros((1, BLOCK), dtype="d")
                x[0, :count] = np.frombuffer(raw, "<i2")/32768.
                words = codec.compress_packet(x, 2*L, bits=17)
                wire = codec.to_wire(codec.event(words))
                require(len(wire) == 6*L, "frame length")
                pin.update(wire)
                f.write(wire)
            require(wav.readframes(1) == b"", "partial PCM sample")
        return Expected(pin.hexdigest(), VERSION, L)


def decode(source, new_dir, expected, binding=None):
    require(type(expected) is Expected, "external expectation")
    check_profile(expected.version, expected.L)
    check_sha(expected.sha256)
    with live(binding) as bound:
        length = 6*expected.L
        with Path(source).open("rb") as f:
            limit = HEADER.size+length*rows(MAX_SAMPLES)
            size = os.fstat(f.fileno()).st_size
            require(HEADER.size <= size <= limit, "wire size")
            data = f.read(size+1)
            require(len(data) == size, "read length")
        n = _verify(data, expected, bound)
        clipped = 0
        with destination(new_dir, "reconstructed.wav") as target, wave.open(target, "wb") as wav:
            wav.setparams((1, 2, RATE, n, "NONE", "not compressed"))
            for i in range(rows(n)):
                offset = HEADER.size+i*length
                state = codec.from_wire(data[offset:offset+length], expected.L)
                words, _ = codec.read_event(state)
                values = codec.decompress_packet(words, bits=17)
                count = min(BLOCK, n-i*BLOCK)
                scaled = np.rint(values[0, :count]*32768.)
                require(np.isfinite(scaled).all(), "nonfinite PCM")
                clipped += int(np.count_nonzero((scaled < -32768) | (scaled > 32767)))
                wav.writeframesraw(np.clip(scaled, -32768, 32767).astype("<i2").tobytes())
        return dict(samples=n, frames=rows(n), clipped_samples=clipped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    for m in ("encode", "decode"):
        sub = modes.add_parser(m)
        sub.add_argument("input", type=Path)
        sub.add_argument("new_dir", type=Path)
        sub.add_argument("--L", type=int, required=True, choices=(32, 64))
        sub.add_argument("--lex", nargs=3, metavar=("CONTROL", "SIZE", "LIVE_PIN"))
        if m == "decode":
            sub.add_argument("--sha256", required=True)
            sub.add_argument("--version", required=True)
    args = parser.parse_args()
    binding = Lexical(Path(args.lex[0]), *args.lex[1:]) if args.lex else None
    try:
        if args.mode == "encode":
            result = asdict(encode(args.input, args.new_dir, args.L, binding))
        else:
            e = Expected(args.sha256, args.version, args.L)
            result = decode(args.input, args.new_dir, e, binding)
    except (OSError, ValueError, wave.Error, EOFError, struct.error) as err:
        parser.error(str(err))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
