"""Bounded host-codec qualification; actual archived models, no inference."""
from fractions import Fraction
from pathlib import Path
import argparse
import copy
import gzip
import hashlib
import json
import math
import os
import resource
import signal
import struct
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise ValueError("unique result path already exists; no retry")
    resource.setrlimit(resource.RLIMIT_CPU, (12, 13))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(19)
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("20s wall bound")))
    signal.alarm(20)
    cpu, wall = time.process_time(), time.monotonic()
    protocol_raw = Path(args.protocol).read_bytes()
    protocol = json.loads(protocol_raw)
    root = Path(__file__).parent
    for name, identity in protocol["source_pins"].items():
        data = (root / name).read_bytes()
        if len(data) != identity["bytes"] or hashlib.sha256(data).hexdigest() != identity["sha256"]:
            raise ValueError("source identity before import: " + name)
    import registered_e6 as codec

    def need(value, label):
        if not value:
            raise AssertionError(label)

    cases = []

    def passed(label, **extra):
        cases.append({"case": label, "passed": True, **extra})

    def rejected(label, action):
        try:
            action()
        except ValueError as exc:
            passed(label, expected_rejection=str(exc))
        else:
            raise AssertionError("expected rejection: " + label)

    radius = Fraction(protocol["radius"])
    raw, snapshots = {}, {}
    for label, fixture in protocol["fixtures"].items():
        data = Path(fixture["path"]).read_bytes()
        need(codec.pin(data) == fixture["identity"], "archived fixture identity")
        raw[label] = data
        snapshots[label] = codec.register_snapshot(data, model_revision=fixture["model_revision"],
            expected_checkpoint_sha256=fixture["identity"]["sha256"], maximum_radius=radius)
    a, b = snapshots["original_complete_e6"], snapshots["v6_direct_wait_fit_container"]
    need(a.network != b.network and a.profile_id != b.profile_id, "two distinct actual bases")
    passed("register_two_actual_archived_e6_containers", profiles=[a.profile_id, b.profile_id])

    def bound(snapshot):
        return {"expected_model_revision": snapshot.model_revision,
                "expected_profile_id": snapshot.profile_id}

    def materialize(snapshot, words):
        return codec.materialize_candidate(snapshot, words, **bound(snapshot))

    def restore(snapshot, current, receipt, inverse, **override):
        kw = {**bound(snapshot), "expected_current_checkpoint_sha256": codec.pin(current)["sha256"]}
        kw.update(override)
        return codec.restore_candidate_bytes(snapshot, current, receipt, inverse, **kw)

    def independent_words(data):
        model = json.loads(gzip.decompress(data))
        n = model["network"]
        vals = [x for row in n["w1"] for x in row] + n["b1"]
        vals += [x for row in n["w2"] for x in row] + n["b2"]
        return model, struct.pack("<4324d", *vals)

    def independent_protected(model):
        value = copy.deepcopy(model)
        del value["network"]["w2"][:3]
        del value["network"]["b2"][:3]
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

    candidate, receipt = None, None
    for label, source, target in (("A_to_B_network", a, b), ("B_to_A_network", b, a)):
        current, rec = materialize(source, target.network)
        original_model, original_words = independent_words(source.checkpoint)
        model, words = independent_words(current)
        need(words == target.network, "independent saved word decode")
        need(independent_protected(model) == independent_protected(original_model), "independent protected JSON")
        changes = [i for i in range(4324) if original_words[i*8:(i+1)*8] != words[i*8:(i+1)*8]]
        need(len(changes) == 147 and all(i in codec.ALLOWED for i in changes), "actual147-word difference")
        need(restore(source, current, rec, source.network) == source.checkpoint, "full original gzip restoration")
        program = codec.make_p641_patch(source, target.network, **bound(source))
        need(struct.unpack_from("<4sII", program) == (b"P641", 147, 4324), "existing ABI header")
        need(len(program) == 12 + 147 * 20, "existing ABI extent")
        before_words = bytearray(source.network)
        for pos, index in enumerate(changes):
            idx, old, new = struct.unpack_from("<IQQ", program, 12 + 20 * pos)
            need(idx == index and struct.unpack_from("<Q", before_words, idx*8)[0] == old, "registered ABI preimage")
            struct.pack_into("<Q", before_words, idx*8, new)
        need(bytes(before_words) == target.network, "independent patch decode equals actual archived target")
        passed(label, changed_words=147, candidate=codec.pin(current), receipt=rec)
        if source is a:
            candidate, receipt = current, rec
    zero, zero_receipt = materialize(a, a.network)
    need(zero == a.checkpoint and zero_receipt["unchanged_container_passthrough"], "zero byte identity")
    passed("zero_edit_original_container_passthrough")

    rejected("wrong_approved_sha", lambda: codec.register_snapshot(a.checkpoint, model_revision="A",
        expected_checkpoint_sha256="0"*64, maximum_radius=radius))
    rejected("stale_revision", lambda: codec.materialize_candidate(a, b.network,
        expected_model_revision="stale", expected_profile_id=a.profile_id))
    rejected("wrong_profile", lambda: codec.materialize_candidate(a, b.network,
        expected_model_revision=a.model_revision, expected_profile_id=b.profile_id))
    rejected("wrong_returned_extent", lambda: materialize(a, b.network[:-8]))
    protected = bytearray(a.network)
    protected[0] ^= 1
    rejected("protected_encoder_word_changed", lambda: materialize(a, bytes(protected)))
    nonfinite = bytearray(a.network)
    struct.pack_into("<Q", nonfinite, 4128*8, 0x7FF8000000000001)
    rejected("returned_nan", lambda: materialize(a, bytes(nonfinite)))
    struct.pack_into("<Q", nonfinite, 4128*8, 0x7FF0000000000000)
    rejected("returned_infinity", lambda: materialize(a, bytes(nonfinite)))
    huge = bytearray(a.network)
    struct.pack_into("<Q", huge, 4128*8, 0x7FEFFFFFFFFFFFFF)
    rejected("finite_saved_difference_over_budget", lambda: materialize(a, bytes(huge)))

    # The boundary is defined by the actual adjacent F64 word, not a requested step.
    old = struct.unpack_from("<d", a.network, 4320*8)[0]
    new = math.nextafter(old, math.inf)
    exact = Fraction(new) - Fraction(old)
    need(exact > 0, "adjacent representable increment")
    next_words = bytearray(a.network)
    struct.pack_into("<d", next_words, 4320*8, new)
    strict = codec.register_snapshot(a.checkpoint, model_revision="boundary-r1",
        expected_checkpoint_sha256=a.checkpoint_sha256, maximum_radius=exact)
    _, edge = materialize(strict, bytes(next_words))
    need(Fraction(edge["actual_squared_difference"]) == exact**2, "exact saved radius boundary")
    passed("saved_one_ulp_radius_equality", squared=str(exact**2))
    smaller = codec.register_snapshot(a.checkpoint, model_revision="boundary-r1",
        expected_checkpoint_sha256=a.checkpoint_sha256, maximum_radius=exact/2)
    rejected("same_saved_word_half_radius", lambda: materialize(smaller, bytes(next_words)))

    rejected("stale_current_candidate", lambda: restore(a, candidate, receipt, a.network,
        expected_current_checkpoint_sha256=a.checkpoint_sha256))
    bad_receipt = copy.deepcopy(receipt)
    bad_receipt["changed_words"] = 0
    rejected("modified_materialization_receipt", lambda: restore(a, candidate, bad_receipt, a.network))
    rejected("wrong_inverse_buffer", lambda: restore(a, candidate, receipt, b.network))
    rejected("cross_base_restore", lambda: restore(b, candidate, receipt, a.network))

    def gz(plain):
        return gzip.compress(plain, mtime=0)

    def malformed(label, data):
        rejected(label, lambda: codec.decode_checkpoint(data))

    malformed("duplicate_json_key", gz(b'{"schema":1,"schema":2}'))
    malformed("nonstandard_nan_json", gz(b'{"value":NaN}'))
    malformed("overflow_json_float", gz(b'{"value":1e999}'))
    malformed("multiple_gzip_members", a.checkpoint + gz(b'{}'))
    malformed("trailing_gzip_bytes", a.checkpoint + b'\x00')
    malformed("truncated_gzip", a.checkpoint[:-1])
    corrupt = bytearray(a.checkpoint)
    corrupt[-8] ^= 1
    malformed("corrupted_gzip_crc", bytes(corrupt))
    malformed("compressed_extent_limit", bytes(codec.MAX_COMPRESSED_BYTES + 1))
    malformed("decompressed_extent_limit", gz(b' ' * (codec.MAX_JSON_BYTES + 1)))
    malformed("structural_depth_limit", gz(b'[' * 30 + b'0' + b']' * 30))
    model = json.loads(gzip.decompress(a.checkpoint))
    altered = copy.deepcopy(model)
    altered["head_dimensions"] = [85.0, 48, 4]
    malformed("dimension_type_not_integer", gz(json.dumps(altered).encode()))
    altered = copy.deepcopy(model)
    altered["network"]["b2"][0] = True
    malformed("bool_network_scalar", gz(json.dumps(altered).encode()))
    altered["network"]["b2"][0] = 10**309
    malformed("integer_not_finite_f64", gz(json.dumps(altered).encode()))
    altered["network"]["b2"] = [0, 0, 0]
    malformed("bias_extent_wrong", gz(json.dumps(altered).encode()))

    need(len(cases) == protocol["case_count"], "frozen case count")
    for label, fixture in protocol["fixtures"].items():
        need(codec.pin(Path(fixture["path"]).read_bytes()) == fixture["identity"], "fixture unchanged")
    result = {"schema": "registered-e6-host-codec-qualification-v1", "passed": True,
              "case_count": len(cases), "cases": cases, "protocol": codec.pin(protocol_raw),
              "source_pins": protocol["source_pins"], "fixtures": protocol["fixtures"],
              "checkpoint_container_types": ["complete original E6", "archived v6 fit-only candidate"],
              "new_Actor_calls": 0, "new_worlds": 0, "new_fits": 0,
              "new_native_calls": 0, "quality_gain_claimed": False,
              "scope": "host codec and existing P641 ABI construction; not native execution or live revision CAS",
              "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall,
              "max_RSS_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "python_version": sys.version}
    with output.open("x") as handle:
        handle.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    signal.alarm(0)
    print(json.dumps({"passed": True, "case_count": len(cases), "output": str(output),
                      "identity": codec.pin(output.read_bytes())}))


if __name__ == "__main__":
    main()
