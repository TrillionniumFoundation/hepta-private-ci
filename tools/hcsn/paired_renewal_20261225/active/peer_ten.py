"""Verify WSP publication 20 and recompute each saved three-bias decision exactly."""

from fractions import Fraction
from collections import Counter
from hashlib import sha256, sha1
import json, math, struct
from peer_eight import PREFIX, get

MAIN = "e0f15093e1411aae4421ff3db32a60bd2f550029"


def load():
    m = json.loads(get(MAIN, PREFIX + "MILESTONE_20_PUBLICATION.json"))
    assert (
        not m["checkpoint_or_individual_TRAIN_arrays_included"]
        and not m["unresolved_private_path_files"]
    )
    seen = {}
    for f in m["files"]:
        name = f["path"]
        assert name not in seen
        raw = get(MAIN, PREFIX + name)
        assert len(raw) == f["bytes"] and sha256(raw).hexdigest() == f["sha256"]
        assert (
            sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            == f["git_blob"]
        )
        seen[name] = raw
    assert len(seen) == 81
    return seen


def distance(raw, lengths):
    if lengths != [56, 3168, 8]:
        return 3, None
    words = struct.unpack("<7d", raw)
    if not all(map(math.isfinite, words)):
        return 1, None
    if math.copysign(1, words[-1]) < 0:
        return 4, None
    nums = list(map(Fraction, words))
    d = sum((nums[i] - nums[i + 1]) ** 2 for i in (0, 2, 4))
    return 0, int(d <= nums[-1] ** 2)


def main():
    files = load()

    def read(name):
        return json.loads(files[name])

    root = "native_bias3_distance_v1/"
    rows = read(root + "SAVED_CASE_RESULTS.json")["cases"]
    official = read(root + "PUBLIC_RESULT.json")
    counts = Counter()
    times = Counter()
    inside = 0
    ids = set()
    for row in rows:
        assert row["id"] not in ids
        ids.add(row["id"])
        raw = bytes.fromhex(row["input_hex"])
        out = bytes.fromhex(row["output_hex"])
        n = row["initial_buffer_lengths"]
        assert len(raw) == n[0] and len(out) == n[2]
        status, good = distance(raw, n)
        obs = row["expected_observation"]
        assert (
            obs["values"] == [status]
            and status == row["expected_status"]
            and good == row["expected_inside"]
        )
        assert obs["buffers"][0]["sha256"] == sha256(raw).hexdigest()
        assert obs["buffers"][2]["sha256"] == sha256(out).hexdigest()
        if not status:
            assert int.from_bytes(out, "little") == good
            inside += good
        else:
            assert out == bytes.fromhex("a55ac33c969669a5")[: n[-1]]
        counts[str(status)] += 1
        saved = row["saved_observation_comparison"]
        for role in ("baseline", "candidate"):
            for kind in ("native", "vm"):
                r = saved[role + "_" + kind]
                assert r["same_status_values_and_all_buffers"]
                times[role + "_" + kind] += int(
                    r["elapsed_ns" if kind == "native" else "steps"]
                )
    assert len(ids) == 32 and dict(counts) == official["status_counts"]
    assert inside == official["legal_ball_relation_counts"]["inside_or_equal"]
    assert counts["0"] - inside == official["legal_ball_relation_counts"]["outside"]
    assert official["numeric_counts"]["native"] == 64
    u = read("e6_head_u4_capture_v1/PUBLIC_RESULT.json")
    a = u["actual_data_result"]
    capture = a["capture"]
    assert (
        sum(capture["positive_rows_by_tick"]) == capture["rows"] == 1386
        and capture["rows"] * 32 == capture["U4"]["bytes"]
    )
    assert (
        capture["all_four_parent_words_verified"]
        and not u["production_eligible"]
        and not a["candidate_parameters_generated"]
        and a["TEST_reads"] == 0
    )
    s1 = read("e6_bias_threshold_inverse_v1/tiny_q1/RESULT.json")["summary"]
    s2 = read("e6_rank_lock_qualification_v1/tiny_q1/RESULT.json")["summary"]
    for s, key in ((s1, "refused"), (s2, "expected_contract_refusals")):
        assert (
            s["passed"]
            and s["returned"] + s[key] == s["api_requests"]
            and not s["parameter_writes"]
            and not s["actual_rows_read"]
        )
    assert (
        s2["proved_supplied_program_cases"] + s2["unproved_supplied_program_cases"]
        == s2["returned"]
    )
    assert (
        s1["direct_threshold_verification_rn_additions"]
        == 2 * s1["direct_threshold_verification_predicates"]
    )
    colab = read("hepta77092_colab_contract_v1/RESULT.json")
    assert (
        colab["passed"]
        and colab["all_members_crc_sha_verified"]
        and not colab["model_calls"]
        and not colab["native_calls"]
    )
    return dict(
        main=MAIN,
        files=len(files),
        bytes=sum(map(len, files.values())),
        status=counts,
        inside=inside,
        native_ns_vm_steps=times,
        capture=capture["positive_rows_by_tick"],
        bias_requests=s1["api_requests"],
        lock=[s2[k + "_supplied_program_cases"] for k in ("proved", "unproved")],
        transfer=[colab["materialized_files"], colab["materialized_bytes"]],
    )


if __name__ == "__main__":
    print(json.dumps(main(), allow_nan=False, separators=(",", ":")))
