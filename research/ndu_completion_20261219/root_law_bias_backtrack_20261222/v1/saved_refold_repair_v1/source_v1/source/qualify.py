"""Synthetic byte/registry boundaries only; no original outputs, models or scientific modules."""
import copy
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import struct
import sys
import time
import warnings
import zipfile


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run():
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    package = Path(__file__).resolve().parent.parent
    freeze = json.loads((package / "SOURCE_FREEZE.json").read_bytes())
    assert len(sys.argv) == 2 and hashlib.sha256((package / "SOURCE_FREEZE.json").read_bytes()).hexdigest() == sys.argv[1]
    for name, identity in freeze["files"].items():
        raw = (package / name).read_bytes()
        assert dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) == identity
    plan = json.loads((package / "PLAN.json").read_bytes())
    out = Path(plan["qualification_output"])
    out.mkdir(mode=0o700, exist_ok=False)
    reward = load("qualified_reward_keys", package / "source/reward_keys.py")
    registry = load("qualified_work_registry", package / "source/work_registry.py")
    cases = []

    def positive(name, action, expected="accept"):
        answer = action()
        if answer is not True:
            raise AssertionError(name)
        cases.append(dict(name=name, passed=True, expected=expected))

    def negative(name, action, exception=ValueError):
        try:
            action()
        except exception as error:
            cases.append(dict(name=name, passed=True, expected="reject", rejection_type=type(error).__name__,
                              rejection=str(error)))
        else:
            raise AssertionError(name + ":did_not_reject")

    def row(words):
        return b"".join(struct.pack("<Q", value) for value in (words * (320 // len(words))))

    def npy(payload, descr, shape, version=1, extra=None):
        header = dict(descr=descr, fortran_order=False, shape=shape)
        if extra:
            header.update(extra)
        width = 2 if version == 1 else 4
        literal = repr(header).encode("ascii")
        padding = (-len(literal) - (8 + width) - 1) % 64
        raw_header = literal + b" " * padding + b"\n"
        return b"\x93NUMPY" + bytes((version, 0)) + len(raw_header).to_bytes(width, "little") + raw_header + payload

    words = [0, 1 << 63, 1, (1 << 63) | 1, 0x000fffffffffffff, 0x0010000000000000,
             0x3ff0000000000000, 0x3ff0000000000001, 0x7fefffffffffffff, 0xffefffffffffffff]
    raw_row = row(words)
    oracle = {Fraction.from_float(v) for (v,) in struct.iter_unpack("<d", raw_row)}
    positive("finite_words_match_independent_Fraction_keys",
             lambda: len(reward.finite_keys(raw_row)) == len(oracle) == 9)
    positive("positive_and_negative_zero_one_key", lambda: reward.finite_keys(row([0, 1 << 63])) == {0})
    positive("signed_subnormals_remain_distinct", lambda: reward.finite_keys(row([1, (1 << 63) | 1])) == {1, (1 << 63) | 1})
    for label, word in (("positive_inf", 0x7ff0000000000000), ("negative_inf", 0xfff0000000000000),
                        ("quiet_nan", 0x7ff8000000000000), ("signaling_nan", 0x7ff0000000000001),
                        ("negative_payload_nan", 0xfffdeadbeef00001)):
        negative("reject_" + label, lambda word=word: reward.finite_keys(row([word])))
    negative("short_reward_row", lambda: reward.finite_keys(raw_row[:-8]))
    negative("long_reward_row", lambda: reward.finite_keys(raw_row + b"\0" * 8))
    for version in (1, 2):
        positive("npy_version_" + str(version),
                 lambda version=version: reward.npy(npy(raw_row, "<f8", (320,), version), "<f8", (320,)) == raw_row)
    for label, changed in (("big_endian", dict(descr=">f8")), ("object_dtype", dict(descr="|O")),
                           ("fortran_order", dict(fortran_order=True)), ("integer_false_order", dict(fortran_order=0)),
                           ("wrong_shape", dict(shape=(160, 2))), ("unexpected_header_key", dict(extra=0))):
        negative("reject_" + label, lambda changed=changed:
                 reward.npy(npy(raw_row, "<f8", (320,), extra=changed), "<f8", (320,)))
    good = npy(raw_row, "<f8", (320,))
    negative("truncated_npy", lambda: reward.npy(good[:-1], "<f8", (320,)))
    negative("trailing_npy_bytes", lambda: reward.npy(good + b"x", "<f8", (320,)))
    negative("bad_npy_magic", lambda: reward.npy(b"x" + good[1:], "<f8", (320,)))
    negative("unsupported_npy_version", lambda: reward.npy(good[:6] + b"\3\0" + good[8:], "<f8", (320,)))
    negative("oversized_npy_header", lambda: reward.npy(good[:8] + b"\xff\xff" + good[10:], "<f8", (320,)))

    ids = list(range(1000, 1512))
    index_payload = struct.pack("<32q", *range(32))
    id_payload = struct.pack("<32q", *ids[:32])
    baseline = row([0, 0x3ff0000000000000]) * 32
    candidate = row([1 << 63, 1, (1 << 63) | 1, 0x4000000000000000]) * 32
    members = [("input_index.npy", npy(index_payload, "<i8", (32,))),
               ("ids.npy", npy(id_payload, "<i8", (32,))),
               ("baseline_reward.npy", npy(baseline, "<f8", (32, 320))),
               ("candidate_reward.npy", npy(candidate, "<f8", (32, 320)))]

    def archive(entries, compression=zipfile.ZIP_DEFLATED):
        stream = io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(stream, "w", compression=compression) as output:
                for name, content in entries:
                    output.writestr(name, content)
        return stream.getvalue()

    for compression in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        result = reward.volume(archive(members, compression), 0, ids)
        positive("per_pair_cache_reset_and_cross_role_union_" + str(compression),
                 lambda result=result: result["distinct_pair_keys"] == 160
                 and len(result["rows"]) == 32 and all(r["baseline_new_keys"] == 2
                 and r["candidate_new_keys"] == 3 and r["pair_keys"] == 5 for r in result["rows"]))
    negative("missing_reward_member", lambda: reward.volume(archive(members[:-1]), 0, ids))
    negative("duplicate_reward_member", lambda: reward.volume(archive(members + [members[-1]]), 0, ids))
    negative("traversal_member", lambda: reward.volume(archive(members + [("../other.npy", b"x")]), 0, ids))
    negative("non_npy_member", lambda: reward.volume(archive(members + [("other.txt", b"x")]), 0, ids))
    negative("wrong_saved_ids", lambda: reward.volume(archive(members), 0, list(range(2000, 2512))))
    negative("wrong_saved_indices", lambda: reward.volume(archive(members), 32, ids))
    negative("invalid_volume_start", lambda: reward.volume(archive(members), 1, ids))
    negative("duplicate_context_ids", lambda: reward.volume(archive(members), 0, [1000] * 512))
    excessive = members + [("extra_" + str(i) + ".npy", b"") for i in range(253)]
    negative("too_many_zip_members", lambda: reward.volume(archive(excessive), 0, ids))
    negative("nonfinite_saved_volume", lambda: reward.volume(archive(members[:3] + [
        ("candidate_reward.npy", npy(row([0x7ff0000000000000]) * 32, "<f8", (32, 320)))]), 0, ids))

    actual = dict(phases={p: dict(attempts=v) for p, v in
                          (("reference", 0), ("witness", 10), ("endpoint", 1024))},
                  totals=dict(attempts=1034))
    proof = dict(registry.PROOF) | {registry.DYNAMIC: 2560}
    stored = copy.deepcopy(actual) | dict(proof=proof, reverse_macs=None, optimizer_steps=0, sampler_draws=0,
        new_reverse_API_calls=0, upstream_reverse_API_calls=4608, pair_rows=512, volumes=16)
    sample = dict(actual_work=stored, all_witnesses_compared=10)
    cache = dict(pair_rows=512, volumes=[None] * 16, total_keys=2560)
    comparison = registry.compare(actual, sample, 1, cache)
    positive("exact_registered_dynamic_counter_accepts",
             lambda: comparison["all_checks_pass"] and not comparison["original_gate_would_pass"]
             and [k for k, v in comparison["original_gate_conditions"].items() if not v] == ["proof_keys_subset"])
    mutations = [
        ("unknown_proof_field", lambda s: s["actual_work"]["proof"].update(unregistered=0)),
        ("missing_dynamic_field", lambda s: s["actual_work"]["proof"].pop(registry.DYNAMIC)),
        ("wrong_dynamic_count", lambda s: s["actual_work"]["proof"].update({registry.DYNAMIC: 2559})),
        ("float_dynamic_count", lambda s: s["actual_work"]["proof"].update({registry.DYNAMIC: 2560.0})),
        ("wrong_fixed_proof_count", lambda s: s["actual_work"]["proof"].update(endpoint_laws=1023)),
        ("wrong_phase_work", lambda s: s["actual_work"]["phases"]["witness"].update(attempts=9)),
        ("extra_phase_field", lambda s: s["actual_work"]["phases"]["witness"].update(extra=0)),
        ("wrong_total_work", lambda s: s["actual_work"]["totals"].update(attempts=1033)),
        ("unexpected_reverse", lambda s: s["actual_work"].update(new_reverse_API_calls=1)),
        ("invented_reverse_macs", lambda s: s["actual_work"].update(reverse_macs=0)),
        ("unclosed_volume_count", lambda s: s["actual_work"].update(volumes=15)),
        ("missing_witness", lambda s: s.update(all_witnesses_compared=9))]
    for label, change in mutations:
        altered = copy.deepcopy(sample)
        change(altered)
        checked = registry.compare(actual, altered, 1, cache)
        positive("registry_rejects_" + label, lambda checked=checked: not checked["all_checks_pass"] and bool(checked["differences"]), expected="reject")
    if len(cases) != 48:
        raise AssertionError("fixed_48_boundary_cases")
    report = dict(schema="hepta.saved-refold.synthetic-qualification.v1", passed=True, cases=cases,
        count=len(cases), original_output_reads=0, original_reward_array_reads=0, model_calls=0,
        reverse_API_calls=0, LP_solves=0, exp_log_calls=0, owner_or_real_full_recheck_exercised=False,
        wall_before_write_ns=time.perf_counter_ns() - wall, cpu_before_write_ns=time.process_time_ns() - cpu)
    raw = (json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (out / "RESULT.json").open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps(dict(passed=True, cases=len(cases), path=str(out / "RESULT.json"),
                         bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())), flush=True)


if __name__ == "__main__":
    run()
