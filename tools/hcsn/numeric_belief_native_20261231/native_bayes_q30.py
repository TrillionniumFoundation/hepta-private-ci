"""Recovered Q16/Q30 ABI; reference is never a native fallback."""
from pathlib import Path
import struct

if __package__:
    from .native_f32_patch_adapter import NativeProgram, identity
else:
    from native_f32_patch_adapter import NativeProgram, identity

Q16 = 1 << 16
Q30 = 1 << 30


def encode_config(p, h):
    if len(p) != len(h):
        raise ValueError("p and h lengths must match")
    return b"BQ16"+struct.pack("<I", len(p))+b"".join(struct.pack("<II", x, y) for x, y in zip(p, h))


def encode_state(a, b, cursor=0):
    if len(a) != len(b):
        raise ValueError("a and b lengths must match")
    return b"BQ30"+struct.pack("<II", len(a), cursor)+b"".join(struct.pack("<II", x, y) for x, y in zip(a, b))


def decode_state(raw):
    if len(raw) < 12 or raw[:4] != b"BQ30":
        raise ValueError("invalid state header")
    k, cursor = struct.unpack_from("<II", raw, 4)
    if len(raw) != 12+8*k:
        raise ValueError("invalid state extent")
    pairs = [struct.unpack_from("<II", raw, 12+8*i) for i in range(k)]
    return {"k": k, "cursor": cursor, "a": [x for x, y in pairs], "b": [y for x, y in pairs]}


def integer_reference(config, state, observed):
    if len(config) < 8 or len(state) < 12 or observed not in (0, 1):
        return 10, state
    k = struct.unpack_from("<I", config, 4)[0]
    sk, cursor = struct.unpack_from("<II", state, 4)
    if config[:4] != b"BQ16" or state[:4] != b"BQ30" or k != sk or not 1 <= k <= 64:
        return 10, state
    if len(config) != 8+8*k or len(state) != 12+8*k:
        return 10, state
    if cursor == 0xffffffff:
        return 13, state
    p_h = [struct.unpack_from("<II", config, 8+8*i) for i in range(k)]
    a_b = [struct.unpack_from("<II", state, 12+8*i) for i in range(k)]
    if any(not 0 < p < Q16 or h > Q16//2 for p, h in p_h):
        return 11, state
    if any(a > Q30 or b > Q30 for a, b in a_b) or sum(a+b for a, b in a_b) > Q30:
        return 11, state
    mass = []
    for (p, h), (a, b) in zip(p_h, a_b):
        if cursor:
            a, b = ((Q16-h)*a+h*b)//Q16, ((Q16-h)*b+h*a)//Q16
        pa, pb = (p, Q16-p) if observed else (Q16-p, p)
        mass.append((a*pa//Q16, b*pb//Q16))
    total = sum(a+b for a, b in mass)
    if total == 0:
        return 12, state
    return 0, encode_state([a*Q30//total for a, b in mass], [b*Q30//total for a, b in mass], cursor+1)


class NativeBayesQ30(NativeProgram):
    def __init__(self, hepta_root, workdir, source_path=None):
        self.source_path = Path(source_path) if source_path else Path(__file__).with_name("bayes_q30.hepta")
        self.calls = []
        cfg = encode_config([49152], [16384])
        initial = encode_state([3*Q30//4], [Q30//4])
        _, after = integer_reference(cfg, initial, 1)
        examples = [(cfg, initial, 1, 0), (cfg, after, 0, 0), (encode_config([0], [16384]), initial, 1, 11)]
        cases = [{"function": "bayes_q30_step", "arguments": [
            {"bytes_hex": c.hex()}, {"bytes_hex": s.hex()}, o],
            "expected": {"status": "returned", "values": [status]}} for c, s, o, status in examples]
        super().__init__(hepta_root, workdir, "bayes_q30_step", self.source_path.read_bytes(), cases, 4096)

    def step(self, config, state, observed, request_key=None):
        if type(observed) is not int or not 0 <= observed <= 0xffffffff:
            raise ValueError("observed must be a u32 integer")
        code, output, result = self.run(config, state, (observed,), request_key)
        self.calls.append({"request_key": request_key or self.function+"/"+str(self.sequence),
            "config": identity(config), "before": identity(state), "observation": observed,
            "after": identity(output), "status": code, "native_receipt": result})
        return code, output, result
