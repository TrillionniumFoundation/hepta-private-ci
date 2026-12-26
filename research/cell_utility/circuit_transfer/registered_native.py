"""In-process HIA P641 qualification for the two registered E6 containers."""
import ctypes as C
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import tempfile

from native_head import check, compile_head
from registered_replay import inputs, load_sources, pin

SOURCE_SHA = "76cc6ff0faef688a1c18882cf9c712fc9d5c9e85bb898dcbb1aeac6baaa71b4b"
WRAP = b'''hia-asm.v1 hepta.hia.program.v8 registered_e6_private_test
fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,scratch:mutbuf)
  status:u32 = call(input,output) {"function":"patch_head147_f64"}
  ret(status)
end
'''
GUARD = bytes(range(41, 73))
INDEX = tuple(range(4128, 4272)) + (4320, 4321, 4322)


def build(hia, compiler, original, work):
    raw = original.read_bytes()
    check(sha256(raw).hexdigest() == SOURCE_SHA, "original HIA")
    program = WRAP + raw.split(b"\n", 1)[1]
    return compile_head(hia, compiler, work, 147, generator=lambda _: program)


def checked(kernel, patch, network, status=0):
    def frame(data):
        raw = GUARD + data + GUARD
        mem = C.create_string_buffer(raw, len(raw))
        return mem, C.byref(mem, len(GUARD))
    inp, arg = frame(patch)
    out, buf = frame(network)
    aux, ptr = frame(b"")
    code = kernel.invoke(arg, len(patch), buf, len(network), ptr, 0)
    check(code == status, f"expected {status}, got {code}")
    check(inp.raw == GUARD + patch + GUARD and aux.raw == GUARD * 2, "input")
    check(out.raw.startswith(GUARD) and out.raw.endswith(GUARD), "guard")
    after = out.raw[len(GUARD):-len(GUARD)]
    if status:
        check(after == network, "non-atomic failure")
    return after


def records(patch, source, goal):
    check(struct.unpack_from("<4sII", patch) == (b"P641", 147, 4324), "header")
    check(len(patch) == 2952 and len(source) == len(goal) == 34592, "extent")
    rows = list(struct.iter_unpack("<IQQ", patch[12:]))
    check(tuple(i for i, _, _ in rows) == INDEX, "indices")
    a, b = (struct.unpack("<4324Q", raw) for raw in (source, goal))
    check([(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y] == rows,
          "independent word diff")
    return patch[:12] + b"".join(struct.pack("<IQQ", i, y, x) for i, x, y in rows)


def defects(patch, network):
    def replace(raw, pos, fmt, val):
        part = struct.pack(fmt, val)
        return raw[:pos] + part + raw[pos+len(part):]
    last = 12 + 146*20
    nan, inf = 0x7ff8000000000001, 0xfff0000000000000
    yield "magic", b"X"+patch[1:], network, 10
    yield "short_header", patch[:11], network, 10
    yield "short_record", patch[:-1], network, 10
    yield "extra_byte", patch+b"0", network, 10
    yield "output_extent", patch, network[:-1], 10
    yield "count", replace(patch, 4, "<I", 148), network, 10
    yield "layout", replace(patch, 8, "<I", 4323), network, 10
    yield "other_bias", replace(patch, last, "<I", 4323), network, 12
    yield "other_weight", replace(patch, last-60, "<I", 4272), network, 12
    yield "repeat", replace(patch, last, "<I", INDEX[-2]), network, 12
    yield "decreasing", replace(patch, last, "<I", INDEX[0]), network, 12
    stale = struct.unpack_from("<Q", patch, last+4)[0] ^ 1
    yield "stale_word", replace(patch, last+4, "<Q", stale), network, 13
    yield "nan", replace(patch, last+12, "<Q", nan), network, 11
    yield "negative_inf", replace(patch, last+12, "<Q", inf), network, 11
    yield "source_nan", patch, replace(network, len(network)-8, "<Q", nan), 11


def smoke(engine):
    import struct
    start = bytes(34592)
    words = [0] * 4324
    for i in INDEX:
        words[i] = 0x3ff0000000000000 + i
    target = struct.pack("<4324Q", *words)
    delta = struct.pack("<4sII", b"P641", len(INDEX), 4324)
    delta += b"".join(struct.pack("<IQQ", i, 0, words[i]) for i in INDEX)
    reverse = records(delta, start, target)
    actual = checked(engine, delta, start)
    check(actual == target, "smoke forward")
    check(checked(engine, reverse, actual) == start, "smoke inverse")
    check(checked(engine, struct.pack("<4sII", b"P641", 0, 4324), start) == start, "no-op")
    rejects = {}
    for label, data, before, code in defects(delta, start):
        checked(engine, data, before, code)
        rejects[label] = code
    return rejects


def snapshots(source, archive):
    protocol, files = load_sources(source)
    pair = inputs(archive, protocol)
    sys.path.insert(0, str(source.resolve()))
    import registered_e6 as codec
    check(Path(codec.__file__).resolve() == source.resolve()/"registered_e6.py", "codec")
    check(load_sources(source) == (protocol, files), "source pin")
    snaps = {}
    for label, fixture in protocol["fixtures"].items():
        key = fixture["identity"]["sha256"]
        snaps[label] = codec.register_snapshot(pair[key], model_revision=fixture["model_revision"],
            expected_checkpoint_sha256=key, maximum_radius=Fraction(protocol["radius"]))
    return codec, snaps


def direction(engine, codec, before, other):
    bound = dict(expected_model_revision=before.model_revision, expected_profile_id=before.profile_id)
    patch = codec.make_p641_patch(before, other.network, **bound)
    reverse = records(patch, before.network, other.network)
    actual = checked(engine, patch, before.network)
    check(actual == other.network, "native forward")
    after, receipt = codec.materialize_candidate(before, actual, **bound)
    check(receipt["changed_words"] == 147 and receipt["before_checkpoint"] == pin(before.checkpoint),
          "receipt")
    model = codec.decode_checkpoint(after)
    check(codec.network_words(model) == actual, "candidate")
    check(codec._protected(model) == before.protected, "source metadata")
    back = checked(engine, reverse, actual)
    check(back == before.network, "inverse")
    restored = codec.restore_candidate_bytes(before, after, receipt, back,
        expected_current_checkpoint_sha256=sha256(after).hexdigest(), **bound)
    check(restored == before.checkpoint, "original gzip")
    empty = codec.make_p641_patch(before, before.network, **bound)
    check(checked(engine, empty, before.network) == before.network, "empty")
    failures = {}
    for label, data, network, code in defects(patch, before.network):
        checked(engine, data, network, code)
        failures[label] = code
    check(len(failures) == 15, "negative controls")
    return dict(profile=before.profile_id, source=pin(before.checkpoint), forward=pin(patch),
                inverse=pin(reverse), returned_network=pin(actual), restored_network=pin(back),
                restored_gzip=pin(restored), candidate=pin(after), changed=147, preserved=4177,
                private_buffer_rejections=failures, calls=3+len(failures))


def qualify(hia, compiler, original, source, archive):
    with tempfile.TemporaryDirectory() as folder:
        engine, info = build(hia, compiler, original, Path(folder))
        codec, pair = snapshots(source, archive)
        x, y = sorted(pair)
        results = {a: direction(engine, codec, pair[a], pair[b]) for a, b in ((x,y), (y,x))}
        check(results[x]["forward"] == results[y]["inverse"] and
              results[y]["forward"] == results[x]["inverse"], "mutual inverse")
        load_sources(source)
        return dict(native=info, original_source=SOURCE_SHA, directions=results,
                    total_calls=sum(v["calls"] for v in results.values()), passed=True,
                    authority_path=False, adoption=False, training=False)


if __name__ == "__main__":
    print(json.dumps(qualify(*map(Path, sys.argv[1:])), sort_keys=True, indent=2))
