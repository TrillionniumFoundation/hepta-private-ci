"""The same machine code, with an exact IEEE-754 data table in the first 16385 slots."""

import sys, json, time, tempfile
from pathlib import Path
import numpy as np
from native_edit_check import constants, convert, assemble_reference, verify
from native_edit_src import write_program, N, BIAS, W1, END, DEN
from native_check import build, digest
from packed_check import invoke
from book_transfer import books, adapt, as_panel
from byte_net import raw


def replay(text, archive, assembler):
    fixed = constants()
    fp = fixed.copy()
    # One data-independent map per support size. No branch uses floating arithmetic.
    fp[: N + 1] = (
        np.log((2 * np.arange(N + 1, dtype=float) + 1) / DEN).astype("<f4").view("<u4")
    )
    original = json.loads(Path("native_edit.json").read_text())
    first = {r["tag"]: r for r in original["records"] + original["examples"]}
    records = []
    with tempfile.TemporaryDirectory() as td:
        fn, metadata = build(assembler, Path(td), "adapt.hepta", write_program, "adapt")
        assert metadata["object_sha256"] == original["object"]["object_sha256"]
        work = np.zeros(END, dtype="<i8")

        def example(name, support):
            x = convert(support)
            assert invoke(fn, x, fixed, work) == 0
            assert digest(work.tobytes()) == first[name]["workspace"]
            reference = work.copy()
            start = time.perf_counter_ns()
            if invoke(fn, x, fp, work) != 0:
                raise ValueError(name)
            elapsed = time.perf_counter_ns() - start
            verify(x, work, fp)
            if np.any(work[BIAS:W1] > 2**32 - 1):
                raise ArithmeticError("word")
            np.testing.assert_array_equal(reference[:BIAS], work[:BIAS])
            np.testing.assert_array_equal(reference[W1:], work[W1:])
            net = assemble_reference(work)
            net.bias = work[BIAS:W1].astype("<u4").view("<f4")
            result = net.pack()
            ref, stats = adapt(support)
            assert ref.pack() == result
            assert digest(result) == stats["sha256"] == first[name]["table"]
            records.append(
                dict(
                    name=name,
                    payload=digest(result),
                    bytes=len(result),
                    observed_ns=elapsed,
                )
            )

        for info, support, _ in books(archive, raw(text)[:262145]):
            example(info["book"], support)
        g = np.random.default_rng(4182)
        z = np.zeros(N + 1, dtype="u1")
        for name, v in [
            ("same", z),
            ("bookends", np.r_[20, z[1:-1], 43]),
            ("alternate", np.arange(N + 1) % 2),
            ("random", g.integers(0, 128, size=N + 1)),
            ("last", np.r_[z[:-1], 64]),
        ]:
            example(name, as_panel(v.astype("u1").tobytes()))
    return dict(
        object=metadata["object_sha256"],
        table=digest(fp.tobytes()),
        words=len(fp),
        bytes=sum(row["bytes"] for row in records),
        book_bytes=sum(row["bytes"] for row in records[:18]),
        records=records,
    )


if __name__ == "__main__":
    report = replay(*sys.argv[1:])
    Path("native_compat.json").write_text(
        json.dumps(report, indent=1, allow_nan=False) + "\n"
    )
