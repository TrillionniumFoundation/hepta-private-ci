"""Fresh saved reader: original mathematical checks plus all HIA return joins."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE / "parent"))
import read_native_saved as original_reader
from exact_saved import need, parse
from verify_hia_calls import verify_calls

INPUT_PIN = (10557, "176bc41df15bd41aa1c35ed806a04a847e5674eebf20af3c37f85c56d22b174b")
CASES_PIN = (57998, "18575a1db74291f89d7f36775362a591ccb8aa5f62480ccec744a08479af6647")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def token(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns,
            st.st_mode, st.st_uid, st.st_gid, st.st_nlink)


def read_complete(path, cap):
    need(path.is_absolute() and path == path.resolve(), "HYBRID_CANONICAL_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "HYBRID_BOUNDED_FILE")
        blocks, remaining = [], cap + 1
        while remaining:
            block = os.read(fd, min(65536, remaining))
            if not block:
                break
            blocks.append(block)
            remaining -= len(block)
        raw = b"".join(blocks)
        need(len(raw) == before.st_size and
             token(before) == token(os.fstat(fd)) == token(path.lstat()),
             "HYBRID_COMPLETE_STABLE_READ")
        return raw, token(before)
    finally:
        os.close(fd)


def write_new(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= 16384, "HYBRID_REVIEW_OUTPUT_CAP")
    # One immutable write slot. No retry or refund on a partial write.
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(read_complete(path, 16384)[0] == raw, "HYBRID_REVIEW_READBACK")
    return pin(raw)


def main():
    p = argparse.ArgumentParser()
    for option in ("input", "cases", "math-trace", "call-trace", "out"):
        p.add_argument("--" + option, required=True)
    a = p.parse_args()
    paths = {name: Path(getattr(a, name)) for name in
             ("input", "cases", "math_trace", "call_trace")}
    out = Path(a.out)
    need(out.is_absolute() and out == out.resolve() and not out.exists(),
         "HYBRID_NEW_OUTPUT")
    for base in {SOURCE, *(x.parent for x in paths.values())}:
        need(base != out and base not in out.parents and out not in base.parents,
             "HYBRID_DISJOINT_OUTPUT")
    caps = {"input": 65536, "cases": 65536, "math_trace": 16 << 20, "call_trace": 10 << 20}
    originals = {name: read_complete(path, caps[name]) for name, path in paths.items()}
    for name, expected in (("input", INPUT_PIN), ("cases", CASES_PIN)):
        got = pin(originals[name][0])
        need((got["bytes"], got["sha256"]) == expected, "HYBRID_FIXED_INPUT:" + name)

    old_argv = sys.argv
    sys.argv = [str(SOURCE / "parent" / "read_native_saved.py"),
                "--input", str(paths["input"]), "--cases", str(paths["cases"]),
                "--trace", str(paths["math_trace"]), "--out", str(out)]
    try:
        original_reader.main()  # The frozen fresh reader and all eight mutations, once.
    finally:
        sys.argv = old_argv
    old_raw, _ = read_complete(out / "RESULT.json", 128 << 10)
    old = json.loads(old_raw)
    need(old["passed"] is True and type(old["mutation_rejections"]) is int
         and old["mutation_rejections"] == 8, "HYBRID_PARENT_READER_SUCCESS")
    need(old["trace_sha256"] == pin(originals["math_trace"][0])["sha256"]
         and old["input_sha256"] == INPUT_PIN[1], "HYBRID_PARENT_RAW_JOIN")
    for name, path in paths.items():
        need(read_complete(path, caps[name]) == originals[name],
             "HYBRID_UNCHANGED_PARENT:" + name)
    plan = json.loads(originals["cases"][0])
    call_review = verify_calls(originals["call_trace"][0],
                               parse(originals["math_trace"][0]), plan)
    call_pin = write_new(out / "HIA_CALLS_REVIEW.json", call_review)
    mutation_raw, _ = read_complete(out / "MUTATIONS.json", 128 << 10)
    result = {"schema": "hepta.hia-next64.hybrid-saved-result.v1", "passed": True,
              "original_math_result": pin(old_raw), "original_mutations": pin(mutation_raw),
              "hia_call_review": call_pin,
              "input_originals": {name: {"pin": pin(v[0]), "token": list(v[1])}
                                  for name, v in originals.items()},
              "fixed_positive": 29, "fixed_rejections": 15, "original_mutations_checked": 8,
              "native_nodes": old["native_nodes"],
              "actual_neighbor_calls": call_review["native_neighbor_calls"],
              "reader_native_calls": 0, "new_roots": 0,
              "full_Gplus_HIA": False,
              "scope": "Fixed C/libm interval arithmetic with every next-neighbor result supplied by HIA."}
    result_pin = write_new(out / "HYBRID_RESULT.json", result)
    print(json.dumps({"hybrid_passed": True, "result": result_pin,
                      "neighbor_calls": result["actual_neighbor_calls"],
                      "native_nodes": result["native_nodes"]}, sort_keys=True))


if __name__ == "__main__":
    main()

