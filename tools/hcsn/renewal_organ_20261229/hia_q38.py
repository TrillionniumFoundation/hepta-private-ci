"""HIA positive_affine_carry_q38, guarded native runner and exact-source interpreter.

Source and Linux ELF are from TrillionniumFoundation/hepta-private-ci at UPSTREAM,
under DIRECTORY. hia_q38.hepta is a verbatim copy of native_v1/core.hepta.
The ELF was produced upstream by the HIA direct-native emitter. For reproducible
native execution place its unchanged file beside this module, or set HEPTA_Q38_ELF.
From a repository checkout with the pinned object available:

    git show <UPSTREAM>:<DIRECTORY>/hcsn_positive_affine_carry_q38.so > /tmp/hia.so
    export HEPTA_Q38_ELF=/tmp/hia.so

CarryNative never silently substitutes an interpreter. CarryAssembly is an
explicit source-only option and implements the operations of this fixed file only.
"""
import ctypes
from hashlib import sha256
import json
from numbers import Integral
import os
from pathlib import Path
import platform
from struct import pack, pack_into, unpack, unpack_from
from tempfile import TemporaryDirectory

Q, S = 1 << 24, 1 << 38
UPSTREAM = "4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0"
DIRECTORY = ("tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/"
             "precision_v2/native_v1")
COMPILER = "11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc"
CORE = "43451218763fe076d5b5f19b37c80377fbaed1505c91066d36e90c5d1b807928"
ASSEMBLY = "f2416a13149f9db2c482b11ef8094d6c8fdc9938be20255bb4297b12cea1c3f5"
ELF = "15d1b97bc7adc7130ccf23069544a500a2bcd6894083ac5fcc0183c78d5ebcda"
ELF_NAME = "hcsn_positive_affine_carry_q38.so"


def _bytes(path, identity):
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != identity:
        raise ValueError(f"wrong HIA artifact: {path}")
    return data


def _words(values, length, limit):
    if len(values) != length:
        raise ValueError(f"expected {length} words")
    row = []
    for v in values:
        if isinstance(v, bool) or not isinstance(v, Integral) or not 0 <= int(v) <= limit:
            raise ValueError("HIA requires in-domain integer words")
        row.append(int(v))
    if len(row) != length:
        raise ValueError("unstable length")
    return row


class _Carry:
    calls = 0

    def step(self, inputs, coefficients, carry):
        x = _words(inputs, 32, Q)
        r = _words(carry, 20, S - 1)
        if len(coefficients) != 20:
            raise ValueError("expected 20 coefficient rows")
        c = []
        for row in coefficients:
            i, j, a, b, d = _words(row, 5, S)
            if max(i, j) >= 32 or a + b + d > S:
                raise ValueError("invalid column or nonconvex row")
            c.extend((i, j, a, b, d))
        # Snapshot everything before the first store. No caller buffer is mutated.
        cb, xb, rb = pack("<100q", *c), pack("<32q", *x), pack("<20q", *r)
        state, residual = self._execute(cb, xb, rb)
        self.calls += 1
        y, carry_out = unpack("<20q", state), unpack("<20q", residual)
        if min(y) < 0 or max(y) > Q or min(carry_out) < 0 or max(carry_out) >= S:
            raise ArithmeticError("invalid HIA output")
        return y, carry_out


class CarryNative(_Carry):
    backend = "hia-direct-native-linux-x86_64"

    def __init__(self, elf_path=None):
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise OSError("native profile requires x86_64 Linux")
        _bytes(Path(__file__).with_name("hia_q38.hepta"), ASSEMBLY)
        path = elf_path or os.environ.get("HEPTA_Q38_ELF") or Path(__file__).with_name(ELF_NAME)
        data = _bytes(path, ELF)
        # Load the exact verified bytes from a private copy (no racing path re-open).
        with TemporaryDirectory() as d:
            local = Path(d) / ELF_NAME
            local.write_bytes(data)
            self._lib = ctypes.CDLL(str(local))
        self._call = self._lib.positive_affine_carry_q38
        self._call.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 4
        self._call.restype = ctypes.c_uint64

    def _execute(self, cb, xb, rb):
        args = []
        buffers = tuple(ctypes.create_string_buffer(v, len(v))
                        for v in (cb, xb, bytes(160), rb))
        for buf in buffers:
            args.extend((buf, len(buf)))
        status = self._call(*args)
        if status:
            raise ArithmeticError(f"HIA status {status}")
        return buffers[2].raw, buffers[3].raw


def _call(text):
    name, params = text.rstrip(")").split("(")
    return name, params.split(",")


def _parse(body):
    # Parse the locked HIA SSA blocks once. No eval or dynamic source execution.
    blocks = {}
    for line in body.splitlines()[2:]:
        line = line.strip()
        if line == "end":
            break
        if line.startswith("block "):
            label, parameters = _call(line[6:])
            instructions = []
            blocks[label] = ([x.split(":")[0] for x in parameters], instructions)
        elif line.startswith("jump "):
            instructions.append(("jump", _call(line[5:])))
        elif line.startswith("branch "):
            _, cond, yes, no = line.split()
            instructions.append(("branch", cond, _call(yes), _call(no)))
        elif line.startswith("ret("):
            instructions.append(("ret", _call(line)[1][0]))
        else:
            dest, expr = line.split(" = ")
            op, _, metadata = expr.partition(" ")
            mnemonic, args = _call(op)
            name, _, typ = dest.partition(":")
            instructions.append(("op", name, typ, mnemonic,
                                 args if args != [""] else [], json.loads(metadata or "{}")))
    return blocks


class CarryAssembly(_Carry):
    backend = "hia-asm.v1-locked-subset-interpreter"

    def __init__(self):
        data = _bytes(Path(__file__).with_name("hia_q38.hepta"), ASSEMBLY)
        self._blocks = _parse(data.decode("ascii"))

    def _execute(self, cb, xb, rb):
        state, carry = bytearray(160), bytearray(rb)
        label, arguments = "entry", (cb, xb, state, carry)
        # The locked program traverses entry, 21 loop tests, 20 bodies and done.
        for _ in range(43):
            params, instructions = self._blocks[label]
            env = dict(zip(params, arguments, strict=True))
            for tag, *parts in instructions:
                if tag == "ret":
                    if env[parts[0]] != 0:
                        raise ArithmeticError("nonzero HIA status")
                    return state, carry
                if tag in ("branch", "jump"):
                    label, args = (parts[0] if tag == "jump" else
                                   parts[1] if env[parts[0]] else parts[2])
                    arguments = [env[a] for a in args]
                    break
                name, typ, op, args, meta = parts
                a = [env[x] for x in args]
                if op == "const":
                    value = meta["value"]
                elif op == "compare.lt":
                    value = a[0] < a[1]
                elif op == "int.cast" and meta == {"mode": "wrap"}:
                    value = a[0] & ((1 << 64) - 1)
                    if typ == "i64" and value >= 1 << 63:
                        value -= 1 << 64
                elif op == "buffer.load.u64.le":
                    value = unpack_from("<Q", *a)[0]
                elif op == "buffer.store.u64.le":
                    pack_into("<Q", *a)
                    continue
                elif op == "int.add.checked":
                    value = a[0] + a[1]
                elif op == "int.mul.checked":
                    value = a[0] * a[1]
                elif op in ("int.div.checked", "int.rem.checked"):
                    if a[0] < 0 or a[1] <= 0:
                        raise ArithmeticError("outside the nonnegative source profile")
                    value = divmod(*a)[int(op == "int.rem.checked")]
                else:
                    raise ValueError("unexpected instruction")
                if typ == "i64" and not -(1 << 63) <= value < 1 << 63:
                    raise ArithmeticError("i64 overflow")
                if typ in ("u64", "usize") and not 0 <= value < 1 << 64:
                    raise ArithmeticError("u64 overflow")
                env[name] = value
        raise ArithmeticError("HIA block limit exceeded")
