"""Fixed stdin/stdout fixture for the test-only one-word HCSN proposal process."""
import hashlib
import resource
import struct
import sys


def require(condition):
    if not condition:
        raise ValueError("invalid HCSN calibration input")


def update(frame):
    # b,u pairs for both signs and both clocks, followed by drive and Q24 targets.
    require(len(frame) == 56 + 514 * 20)
    *state, drive, before, target = struct.unpack(">8I3q", frame[:56])
    table = bytearray(frame[56:])
    scale = 1 << 30
    require(all(x <= scale for x in state))
    require(drive == 7 << 24)
    require(target > before and (target - before) * 128 % 3 == 0)

    def signal():
        accum = 0
        for clock in range(2):
            for polarity in range(2):
                sign = 1 - 2 * polarity
                row = 257 * clock + 128 + sign * (drive >> 20)
                a, b, c, d, e = struct.unpack_from(">5I", table, row * 20)
                require(a + b + c <= scale - 3 and d + e <= scale - 3)
                i = clock * 4 + polarity * 2
                accum += sign * ((a * state[i] + b * state[i + 1] + c * scale + scale // 2) // scale)
        return (-1 if accum < 0 else 1) * (abs(accum) * 3 // 128)

    require(signal() == before)
    # On this grid point the first positive boundary responds one-for-one
    # in Q30 to the affine intercept. Undo the fixed Q24 projection locally.
    offset = 240 * 20 + 2 * 4
    old, = struct.unpack_from(">I", table, offset)
    new = old + (target - before) * 128 // 3
    require(new <= scale)
    struct.pack_into(">I", table, offset, new)
    require(signal() == target)
    return table


if __name__ == "__main__":
    raw = sys.stdin.buffer.read(32 + 56 + 514 * 20 + 1)
    result = update(raw[32:])
    sys.stdout.buffer.write(hashlib.sha256(raw).digest())
    sys.stdout.buffer.write(hashlib.sha256(result).digest())
    # Linux child high-water RSS in bytes, distinct from the artifact.
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    sys.stdout.buffer.write(struct.pack(">Q", rss))
    sys.stdout.buffer.write(result)
