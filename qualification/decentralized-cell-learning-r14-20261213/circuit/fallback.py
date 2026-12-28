"""Rank one mode per peer. Generate and check a bounded HIA fallback selector."""
import hashlib
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "decentralized-cell-learning-r13-20261212" / "proposal"))
from reference import interpret


def program():
    lines = ["hia-asm.v1 hepta.hia.program.v6 one_query_fallback", "exports(propose)",
             "fn propose(x:u32) -> (u32) effects() entry(entry)", "block entry(x:u32)"]

    def emit(instruction, kind="u32"):
        name = f"v{len(lines)-4}"
        lines.append(f"  {name}:{kind} = {instruction}")
        return name

    def const(x):
        return emit(f'const() {{"value":{x}}}')

    zero = out = const(0)
    for shift in (9, 6, 3):
        for code in range(1, 7):
            enabled = 1 << ((code - 1) // 2)
            mask = const((7 << shift) | enabled)
            match = const((code << shift) | enabled)
            key = emit(f"bit.and(x,{mask})")
            same = emit(f"compare.eq({key},{match})", "bool")
            out = emit(f"select({same},{const(code)},{out})")
    small = emit(f"compare.le(x,{const(4095)})", "bool")
    out = emit(f"select({small},{out},{zero})")
    return [*lines, f"  ret({out})", "end"]


def rank(gains):
    assert gains.shape[1] == 6 and np.isfinite(gains).all()
    bids = gains.reshape(-1, 3, 2)
    utility = bids.max(axis=2)
    codes = np.where(utility > 0, 1 + np.arange(3) * 2 + bids.argmax(axis=2), 0)
    ordered = np.take_along_axis(codes, np.argsort(-utility, axis=1, kind='stable'), axis=1)
    return (ordered @ np.array([8, 64, 512])).astype("u4")


def oracle(x):
    if x < 4096:
        for shift in (3, 6, 9):
            code = (x >> shift) & 7
            if 1 <= code <= 6 and (x >> ((code-1)//2)) & 1:
                return code
    return 0


def verify():
    words = np.array([*range(4097), 2**32 - 1], "u4")
    result = interpret(program(), words)
    assert result.tolist() == [oracle(x) for x in words.tolist()]
    return hashlib.sha256(result.astype('<u4').tobytes()).hexdigest()


if __name__ == '__main__':
    print(verify())
    print('\n'.join(program()))
