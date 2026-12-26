"""Finite-result IEEE binary64 addition/multiplication and ordered seven-term affine.

Only existing Core v8 integer/borrowed-byte operations are emitted. This is a
bounded native module, without a language-wide floating-point ABI claim.
Exact magnitudes use base-2**32 limbs on the existing decimal-conversion helper
layout, scaled by 2**-2148. Each operation rounds once to nearest, ties to even.
The byte interface returns the original readout's NonFinite class for NaN,
infinity or rounded overflow, and leaves output bytes unchanged on rejection.
"""
import ast

SOURCE = r'''def evaluate(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    n = length(s)
    if n != 24 and n != 128:
        return 4294967295
    if length(o) < 8 or length(w) < 2176:
        return 4294967293
    op = peek(s, 0)
    result = 0
    if n == 24:
        a = peek(s, 8)
        b = peek(s, 16)
        if op == 0:
            result = add_bits(w, a, b)
        else:
            if op != 1:
                return 4294967295
            result = mul_bits(w, a, b)
    else:
        if op != 2:
            return 4294967295
        result = peek(s, 8)
        if ((result >> 52) & 2047) == 2047:
            return 4294967292
        i = 0
        while i < 7:
            term = mul_bits(w, peek(s, 16 + i * 8), peek(s, 72 + i * 8))
            if ((term >> 52) & 2047) == 2047:
                return 4294967292
            result = add_bits(w, result, term)
            if ((result >> 52) & 2047) == 2047:
                return 4294967292
            i = i + 1
    if ((result >> 52) & 2047) == 2047:
        return 4294967292
    put(o, 0, result)
    return 8

def add_bits(w:mutbuf, a:u64, b:u64) -> u64:
    ae = (a >> 52) & 2047
    be = (b >> 52) & 2047
    if ae == 2047 or be == 2047:
        return 9221120237041090560
    ax = a & 4503599627370495
    bx = b & 4503599627370495
    if ae != 0:
        ax = ax | 4503599627370496
    else:
        ae = 1
    if be != 0:
        bx = bx | 4503599627370496
    else:
        be = 1
    if ax == 0:
        if bx == 0:
            return (a & b) & 9223372036854775808
        return b
    if bx == 0:
        return a
    set64(w, 0, ax)
    set64(w, 1088, bx)
    if shift(w, 0, ae + 1073) != 0 or shift(w, 1088, be + 1073) != 0:
        return 9221120237041090560
    sign = a & 9223372036854775808
    if ((a ^ b) & 9223372036854775808) == 0:
        if add_big(w, 0, 1088) != 0:
            return 9221120237041090560
    else:
        relation = compare_big(w, 0, 1088)
        if relation == 0:
            return 0
        if relation == 2:
            subtract(w, 0, 1088)
        else:
            subtract(w, 1088, 0)
            copy_big(w, 1088, 0)
            sign = b & 9223372036854775808
    return rounded_bits(w, sign)

def mul_bits(w:mutbuf, a:u64, b:u64) -> u64:
    ae = (a >> 52) & 2047
    be = (b >> 52) & 2047
    if ae == 2047 or be == 2047:
        return 9221120237041090560
    sign = (a ^ b) & 9223372036854775808
    ax = a & 4503599627370495
    bx = b & 4503599627370495
    if ae != 0:
        ax = ax | 4503599627370496
    else:
        ae = 1
    if be != 0:
        bx = bx | 4503599627370496
    else:
        be = 1
    if ax == 0 or bx == 0:
        return sign
    al = ax & 4294967295
    ah = ax >> 32
    bl = bx & 4294967295
    bh = bx >> 32
    value = al * bl
    p0 = value & 4294967295
    carry = value >> 32
    value = ah * bl + carry
    p1 = value & 4294967295
    p2 = value >> 32
    value = al * bh + p1
    p1 = value & 4294967295
    carry = value >> 32
    value = ah * bh + p2 + carry
    put(w, 0, 4)
    put(w, 8, p0)
    put(w, 16, p1)
    put(w, 24, value & 4294967295)
    put(w, 32, value >> 32)
    normalize(w, 0)
    if shift(w, 0, ae + be - 2) != 0:
        return 9221120237041090560
    return rounded_bits(w, sign)

def rounded_bits(w:mutbuf, sign:u64) -> u64:
    size = bits(w, 0)
    if size == 0:
        return sign
    if size > 3172:
        return 9221120237041090560
    normal = size >= 1127
    amount = 1074
    if normal:
        amount = size - 53
    quotient = 0
    i = 0
    while i < 53:
        quotient = quotient | (bit_at(w, amount + i) << i)
        i = i + 1
    guard = bit_at(w, amount - 1)
    sticky = any_low(w, amount - 1)
    if guard != 0 and (sticky != 0 or (quotient & 1) != 0):
        quotient = quotient + 1
    if size < 1127:
        return quotient | sign
    if quotient == 9007199254740992:
        quotient = quotient >> 1
        size = size + 1
    if size > 3172:
        return 9221120237041090560
    return (((size - 1126) << 52) | (quotient - 4503599627370496)) | sign

def set64(w:mutbuf, at:u64, value:u64) -> u64:
    put(w, at, 2)
    put(w, at + 8, value & 4294967295)
    put(w, at + 16, value >> 32)
    normalize(w, at)
    return 0

def add_big(w:mutbuf, left:u64, right:u64) -> u64:
    a = get(w, left)
    b = get(w, right)
    count = a
    if b > count:
        count = b
    carry = 0
    i = 0
    while i < count:
        x = 0
        y = 0
        if i < a:
            x = get(w, left + 8 + i * 8)
        if i < b:
            y = get(w, right + 8 + i * 8)
        value = x + y + carry
        put(w, left + 8 + i * 8, value & 4294967295)
        carry = value >> 32
        i = i + 1
    if carry != 0:
        if count >= 132:
            return 1
        put(w, left + 8 + count * 8, carry)
        count = count + 1
    put(w, left, count)
    normalize(w, left)
    return 0

def bit_at(w:mutbuf, index:u64) -> u64:
    word = index >> 5
    if word >= get(w, 0):
        return 0
    return (get(w, 8 + word * 8) >> (index & 31)) & 1

def any_low(w:mutbuf, limit:u64) -> u64:
    count = get(w, 0)
    words = limit >> 5
    rest = limit & 31
    i = 0
    while i < words and i < count:
        if get(w, 8 + i * 8) != 0:
            return 1
        i = i + 1
    if rest != 0 and words < count:
        if (get(w, 8 + words * 8) & ((1 << rest) - 1)) != 0:
            return 1
    return 0

def peek(s:readbuf, at:u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(s, at + i) << (i * 8))
        i = i + 1
    return value

def bits(w:mutbuf, at:u64) -> u64:
    count = get(w, at)
    value = get(w, at + count * 8)
    result = (count - 1) * 32
    while value != 0:
        result = result + 1
        value = value >> 1
    return result

def copy_big(w:mutbuf, source:u64, target:u64) -> u64:
    count = get(w, source)
    i = 0
    while i <= count:
        put(w, target + i * 8, get(w, source + i * 8))
        i = i + 1
    return 0

def normalize(w:mutbuf, at:u64) -> u64:
    count = get(w, at)
    while count > 1 and get(w, at + count * 8) == 0:
        count = count - 1
    put(w, at, count)
    return 0

def shift(w:mutbuf, at:u64, amount:u64) -> u64:
    words = amount >> 5
    rest = amount & 31
    count = get(w, at)
    total = count + words
    if rest != 0:
        total = total + 1
    if total > 132:
        return 1
    i = total
    while i > 0:
        i = i - 1
        value = 0
        if i >= words:
            index = i - words
            if index < count:
                value = (get(w, at + 8 + index * 8) << rest) & 4294967295
            if rest != 0 and index > 0 and index - 1 < count:
                value = value | (get(w, at + index * 8) >> (32 - rest))
        put(w, at + 8 + i * 8, value)
    put(w, at, total)
    normalize(w, at)
    return 0

def compare_big(w:mutbuf, left:u64, right:u64) -> u64:
    a = get(w, left)
    b = get(w, right)
    if a < b:
        return 1
    if a > b:
        return 2
    i = a
    while i > 0:
        x = get(w, left + i * 8)
        y = get(w, right + i * 8)
        if x < y:
            return 1
        if x > y:
            return 2
        i = i - 1
    return 0

def subtract(w:mutbuf, left:u64, right:u64) -> u64:
    a = get(w, left)
    b = get(w, right)
    borrow = 0
    i = 0
    while i < a:
        y = 0
        if i < b:
            y = get(w, right + 8 + i * 8)
        value = 4294967296 + get(w, left + 8 + i * 8) - y - borrow
        put(w, left + 8 + i * 8, value & 4294967295)
        borrow = choose(value < 4294967296, 1, 0)
        i = i + 1
    normalize(w, left)
    return 0

def get(w:mutbuf, at:u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(w, at + i) << (i * 8))
        i = i + 1
    return value

def put(w:mutbuf, at:u64, value:u64) -> u64:
    i = 0
    while i < 8:
        store(w, at + i, value & 255)
        value = value >> 8
        i = i + 1
    return 0
'''

def source_program():
    return SOURCE

def document():
    from tools.generate_hia_selfhost import Builder, compact_authoring_cfg, total_scalar_functions
    nodes = ast.parse(source_program()).body
    names = {n.name: 'f' + str(i) for i, n in enumerate(nodes)}
    signatures = {n.name: ([a.annotation.id for a in n.args.args], n.returns.id) for n in nodes}
    total = total_scalar_functions(nodes)
    functions = []
    for node in nodes:
        b = Builder(node, names, signatures, total)
        b.statements(node.body)
        functions.append({'name': names[node.name], 'params': [b.param(v) for v in b.params],
                          'returns': [b.returns], 'effects': ['read', 'write', 'trap'],
                          'entry': 'b0', 'blocks': b.blocks})
    return compact_authoring_cfg({'schema': 'hepta.hia.program.v8',
                                  'module': 'binary64_affine', 'functions': functions})

def assembly():
    from hepta.hia_agent_assembly import render_assembly
    return render_assembly(document())

def main():
    import argparse
    import hashlib
    import json
    import os
    from pathlib import Path
    import stat
    import subprocess
    import sys
    import tempfile

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--output", type=Path,
                      help="Write a new file; the default checks the canonical source.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    lock = json.loads((root / "toolchain.json").read_bytes())
    if (lock["revision"], lock["bootstrap_sha256"]) != (
        "dc7c2d68440cc030426054e19665b6f20a85290a",
        "515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a",
    ):
        raise ValueError("the reviewed generator requires its fixed original compiler profile")
    compiler = args.hepta_root.resolve(strict=True)
    git = ["git", "--no-optional-locks", "-c", "gc.auto=0",
           "-c", "maintenance.auto=false", "-c", "core.fsmonitor=false",
           "-c", "core.preloadIndex=false", "-c", "core.hooksPath=/dev/null",
           "-C", str(compiler)]
    git_env = {key: value for key, value in os.environ.items()
               if not key.startswith("GIT_")}
    git_env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
                   GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    head = subprocess.check_output(
        [*git, "rev-parse", "HEAD"], text=True, timeout=60, env=git_env).strip()
    if head != lock["revision"]:
        raise ValueError("generator compiler checkout differs from the canonical lock")
    index_path = Path(subprocess.check_output(
        [*git, "rev-parse", "--path-format=absolute", "--git-path", "index"],
        text=True, timeout=60, env=git_env).strip())
    fd = os.open(index_path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as index_source:
        before = os.fstat(index_source.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("the compiler index must be an independent regular file")
        index_bytes = index_source.read()
        after = os.fstat(index_source.fileno())
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    if len(index_bytes) != before.st_size or any(
            getattr(before, field) != getattr(after, field) for field in fields):
        raise ValueError("the complete compiler index changed while reading")
    with tempfile.TemporaryDirectory(prefix="binary64-affine-index-") as temporary:
        private_index = Path(temporary) / "index"
        with private_index.open("xb") as output:
            output.write(index_bytes)
        if private_index.read_bytes() != index_bytes:
            raise ValueError("incomplete private compiler index")
        private_env = dict(git_env, GIT_INDEX_FILE=str(private_index))
        subprocess.run(
            [*git, "diff", "--no-ext-diff", "--no-textconv", "--quiet", "HEAD", "--"],
            check=True, timeout=60, env=private_env)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(compiler))
    raw = assembly().encode()
    target = args.output or root / "binary64_affine.hepta"
    if args.output is None:
        if target.read_bytes() != raw:
            raise ValueError("canonical binary64 affine source differs from its complete generator")
    else:
        with target.open("xb") as output:
            output.write(raw)
    print(json.dumps({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "source_qualification_transferred": False}, sort_keys=True))


if __name__ == "__main__":
    main()
