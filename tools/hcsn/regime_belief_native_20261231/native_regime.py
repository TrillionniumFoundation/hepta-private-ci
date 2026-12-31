"""RQ16/RQ30 integer reference and actual HIA invocation, without fallback."""
from pathlib import Path
import struct

from ..numeric_belief_native_20261231.native_f32_patch_adapter import NativeProgram, identity

Q16, Q30 = 1 << 16, 1 << 30


def encode_config(p, h, rho):
    if len(p) != len(h):
        raise ValueError("p and h lengths differ")
    return b"RQ16"+struct.pack("<II", len(p), rho)+b"".join(
        struct.pack("<II", a, b) for a, b in zip(p, h))


def encode_state(a, b, cursor=0):
    if len(a) != len(b):
        raise ValueError("sign state lengths differ")
    return b"RQ30"+struct.pack("<II", len(a), cursor)+b"".join(
        struct.pack("<II", x, y) for x, y in zip(a, b))


def decode_state(raw):
    if len(raw) < 12 or raw[:4] != b"RQ30":
        raise ValueError("invalid regime state header")
    k, cursor = struct.unpack_from("<II", raw, 4)
    if not 1 <= k <= 64 or len(raw) != 12+8*k:
        raise ValueError("invalid regime state extent")
    pairs = [struct.unpack_from("<II", raw, 12+8*i) for i in range(k)]
    return dict(k=k, cursor=cursor, a=[x for x, _ in pairs], b=[y for _, y in pairs])


def integer_reference(config, state, observed):
    if len(config) < 12 or len(state) < 12 or observed not in (0, 1):
        return 10, state
    k, rho = struct.unpack_from("<II", config, 4)
    sk, cursor = struct.unpack_from("<II", state, 4)
    if config[:4] != b"RQ16" or state[:4] != b"RQ30" or k != sk or not 1 <= k <= 64:
        return 10, state
    if len(config) != 12+8*k or len(state) != 12+8*k:
        return 10, state
    if cursor == 0xffffffff:
        return 13, state
    parameters = [struct.unpack_from("<II", config, 12+8*i) for i in range(k)]
    pairs = [struct.unpack_from("<II", state, 12+8*i) for i in range(k)]
    if rho >= Q16 or any(not 0 < p < Q16 or h > Q16//2 for p, h in parameters):
        return 11, state
    if any(a > Q30 or b > Q30 for a, b in pairs) or sum(a+b for a, b in pairs) > Q30:
        return 11, state
    sign_a, sign_b = sum(a for a, _ in pairs), sum(b for _, b in pairs)
    mass = []
    for (p, h), (a, b) in zip(parameters, pairs):
        if cursor:
            a, b = (((Q16-rho)*k*a+rho*sign_a)//(Q16*k),
                    ((Q16-rho)*k*b+rho*sign_b)//(Q16*k))
            a, b = ((Q16-h)*a+h*b)//Q16, ((Q16-h)*b+h*a)//Q16
        la, lb = (p, Q16-p) if observed else (Q16-p, p)
        mass.append((a*la//Q16, b*lb//Q16))
    total = sum(a+b for a, b in mass)
    if not total:
        return 12, state
    return 0, encode_state([a*Q30//total for a, _ in mass],
                            [b*Q30//total for _, b in mass], cursor+1)


class NativeRegime(NativeProgram):
    def __init__(self, hepta_root, workdir, source_path=None):
        self.source_path = Path(source_path) if source_path else Path(__file__).with_name("regime_q30.hepta")
        self.calls = []
        config = encode_config([49152, 58982], [0, 16384], 512)
        state = encode_state([Q30//3, Q30//6], [Q30//6, Q30//3])
        _, after = integer_reference(config, state, 1)
        examples = ((config, state, 1, 0), (config, after, 0, 0),
                    (encode_config([49152, 58982], [0, 16384], Q16), state, 1, 11))
        cases = [{"function": "regime_q30_step", "arguments": [
            {"bytes_hex": c.hex()}, {"bytes_hex": s.hex()}, o],
            "expected": {"status": "returned", "values": [code]}} for c, s, o, code in examples]
        super().__init__(hepta_root, workdir, "regime_q30_step", self.source_path.read_bytes(), cases, 4096)

    def step(self, config, state, observed, request_key=None):
        if type(observed) is not int or not 0 <= observed <= 0xffffffff:
            raise ValueError("observed must be a u32 integer")
        code, output, result = self.run(config, state, (observed,), request_key)
        self.calls.append(dict(request_key=request_key or self.function+"/"+str(self.sequence),
            config=identity(config), before=identity(state), observation=observed,
            after=identity(output), status=code, native_receipt=result))
        return code, output, result
