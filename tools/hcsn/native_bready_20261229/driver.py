"""Host adapter for the proved HIA affine quotient-witness primitive.

Coefficient generation, Q24 encoding, quotient proposals, and orchestration are
host-owned. The native image independently validates every proposed quotient.
"""
import argparse
import ctypes
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import tempfile

SCALE = 1 << 24
U64_MAX = (1 << 64) - 1
NATIVE_SHA256 = "13d854ab3a678b81c9aea5ea0a611965c7ada1b1e6a65f1a061648cea879073f"
CORE_SHA256 = "e4655b11c3ab095c6365e9720ebc6e37b28768944276fcfdfe78820350c1ad29"
FUNCTION = "hcsn_affine_q24_witness"


class DomainError(ValueError):
    pass


def unit_fraction(value):
    if type(value) not in (int, float) or not 0 <= value <= 1 or not math.isfinite(value):
        raise DomainError("finite scalar in [0,1] required")
    return Fraction(value)


def quantize_coefficients(values):
    if len(values) != 5:
        raise DomainError("db,g,rb,da,ra required")
    exact = tuple(unit_fraction(value) for value in values)
    if exact[0] + exact[1] + exact[2] > 1:
        raise DomainError("exact supplied coefficient boundary row exceeds one")
    if exact[3] + exact[4] > 1:
        raise DomainError("exact supplied coefficient ready row exceeds one")
    return tuple((value.numerator * SCALE) // value.denominator for value in exact)


def quantize_state(value):
    exact = unit_fraction(value)
    return exact.numerator * SCALE // exact.denominator


def validate_row(arguments):
    if len(arguments) != 5 or any(type(x) is not int or not 0 <= x <= U64_MAX
                                  for x in arguments):
        raise DomainError("five canonical unsigned words required")
    b, ready, db, coupling, rb = arguments
    if b > SCALE or ready > SCALE or db + coupling + rb > SCALE:
        raise DomainError("quantized state or row budget exceeded")


class NativeWitness:
    def __init__(self, image):
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise RuntimeError("this retained image requires Linux x86-64")
        data = Path(image).read_bytes()
        if len(data) > 1 << 20 or hashlib.sha256(data).hexdigest() != NATIVE_SHA256:
            raise ValueError("retained native image identity mismatch")
        self._directory = tempfile.TemporaryDirectory(prefix="hepta-affine-witness-")
        path = Path(self._directory.name) / "witness.so"
        with path.open("xb") as handle:
            handle.write(data)
        path.chmod(0o500)
        self._library = ctypes.CDLL(str(path))
        self._function = getattr(self._library, FUNCTION)
        self._function.argtypes = [ctypes.c_uint64] * 6
        self._function.restype = ctypes.c_uint64
        self.native_calls = 0

    def step(self, b, ready, db, coupling, rb):
        args = (b, ready, db, coupling, rb)
        validate_row(args)
        proposal = (db * b + coupling * ready + rb * SCALE) // SCALE
        answer = int(self._function(*args, proposal))
        self.native_calls += 1
        if answer != proposal:
            raise RuntimeError("native result disagrees with its checked quotient")
        return answer

    def pair(self, b, ready, coefficients):
        db, coupling, rb, da, ra = coefficients
        validate_row((b, ready, db, coupling, rb))
        validate_row((ready, 0, da, 0, ra))
        next_b = self.step(b, ready, db, coupling, rb)
        next_ready = self.step(ready, 0, da, 0, ra)
        return next_b, next_ready

    def close(self):
        self._directory.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        self.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--raw-witness-json", required=True)
    args = parser.parse_args()
    words = json.loads(args.raw_witness_json)
    if len(words) != 6 or any(type(x) is not int or not 0 <= x <= U64_MAX for x in words):
        raise ValueError("raw witness input must be six u64 words")
    # This explicit test entry deliberately reaches native rejection in a child.
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with NativeWitness(args.image) as native:
        value = int(native._function(*words))
        print(json.dumps(dict(status="returned", value=value)))


if __name__ == "__main__":
    main()
