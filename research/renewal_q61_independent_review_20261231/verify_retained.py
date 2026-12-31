"""Read-only consistency checks on retained Q61 evidence; no model execution."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct


PROTOCOL_SHA = "e6c18d02ebcb71e9b17a3aad49c110d2abd65e1a0a31725336d82a90296ab2b0"
RESULT_SHA = "94936458414d650155693ebcb8c3df756c007ae87299cfe941c611aabac0848a"
RUNTIME_ID = "0771c19888456e55a166c1f2720fbeef9189177c05ba31232658f0c9bd99e933"
WEIGHTS_SHA = "b4439dd4cbd682358ca20cc799e58259cf57402f86ce5ec093e192a81559fb9e"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(archive, source_root):
    protocol_raw = (archive / "PROTOCOL.json").read_bytes()
    result_raw = (archive / "RESULT.json").read_bytes()
    assert sha(protocol_raw) == PROTOCOL_SHA
    assert sha(result_raw) == RESULT_SHA
    protocol, result = json.loads(protocol_raw), json.loads(result_raw)
    frozen = json.loads((archive / "FROZEN.json").read_bytes())
    for name, item in frozen.items():
        relative = Path(name)
        assert not relative.is_absolute() and ".." not in relative.parts
        raw = (archive / relative).read_bytes()
        assert len(raw) == item["bytes"] and sha(raw) == item["sha256"]
    source_matches = {}
    for name, digest in protocol["source_hashes"].items():
        archived = archive / "source_snapshot" / name
        current = source_root / name
        assert sha(archived.read_bytes()) == digest == sha(current.read_bytes())
        source_matches[name] = True
    assert len(source_matches) == 6
    assert result["runtime_id"] == protocol["runtime_id"] == RUNTIME_ID
    assert result["protocol_sha256"] == PROTOCOL_SHA
    assert sha((archive / "renewal.npz").read_bytes()) == WEIGHTS_SHA
    assert result["archived_weights_sha256"] == protocol["archive_sha256"] == WEIGHTS_SHA
    assert result["status"] == "passed"
    assert result["all128_stored_columns_exact"] and result["all16384_scaled_entries_exact"]
    assert result["cross_ratio_max"] == 16257**2
    assert F(result["contraction"]) == F(16257-1, 16257+1) == F(8128, 8129)
    q = 1 << 61
    hilbert = F(8129 * 507904, q - 507904)
    bound = hilbert / 2
    assert bound == F(251999, 281474976710594) < F(9, 10**10)
    assert F(result["uniform_l1_upper"]) == bound
    assert result["uniform_l1_upper_display"] == float(bound)
    rows = result["rows"]
    expected = [(s, i+1) for s in protocol["short_strings"] for i in range(len(s))]
    assert [(row["text"], row["prefix"]) for row in rows] == expected
    assert len(rows) == result["exact_matrix_steps"] == protocol["exact_matrix_steps"] == 18
    errors = [F(row["l1_error"]) for row in rows]
    assert max(errors) == F(result["maximum_exact_oracle_l1"])
    assert result["maximum_exact_oracle_l1_display"] == float(max(errors))
    for row, error in zip(rows, errors):
        assert 0 <= error <= bound
        assert row["l1_error_display"] == float(error)
        assert row["prefix"] != 1 or error == 0
        assert F(1, 32) <= F(row["conditional_evidence"]) <= F(31, 32)
        stats = row["stats"]
        assert q-128 < stats["sum_q"] <= q
        assert stats["minimum_q"] > 0
        assert max(stats["maximum_numerator_bits"], stats["denominator_bits"]) <= 80
    packed = (archive / "long_q61.bin").read_bytes()
    assert len(packed) == result["packed_mass_bytes"] == 1024
    assert sha(packed) == result["packed_mass_sha256"]
    mass = struct.unpack("<128Q", packed)
    assert all(0 < x < q for x in mass) and q-128 < sum(mass) <= q
    assert result["minimum_long_mass"] > 0
    assert result["maximum_long_temporary_bits"] <= 80
    assert result["long_steps"] == protocol["long_steps"] == 4096
    assert result["integer_reference_updates"] == len(rows) + 4096 == 4114
    assert result["invalid_states_rejected"] == 4
    assert result["scientific_samples"] == result["new_hia_calls"] == 0
    assert result["gradient_steps"] == result["optimizer_steps"] == 0
    assert result["production_adoption"] is False
    assert result["qualifies_full_br_mixture"] is False
    assert result["reads_scientific_panel"] is False
    return dict(schema="hepta.renewal-q61-independent-retained-review.v1",
        status="passed", review_mode="read_only_retained_evidence_and_mathematical_derivation",
        protocol_sha256=PROTOCOL_SHA, result_sha256=RESULT_SHA,
        archive_model_sha256=WEIGHTS_SHA, runtime_id=RUNTIME_ID,
        frozen_manifest_sha256=sha((archive / "FROZEN.json").read_bytes()),
        frozen_member_checks=len(frozen), sources_match_frozen_and_current=source_matches,
        retained_oracle_rows=len(rows), retained_long_steps=4096,
        retained_max_exact_oracle_l1=str(max(errors)), bound=str(bound),
        bound_display=float(bound), packed_bytes=len(packed),
        packed_mass_sha256=sha(packed), new_model_updates=0, native_calls=0,
        scientific_samples=0, reruns_original_qualification=False,
        qualifies_full_br_mixture=False, qualifies_task_accuracy=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = verify(args.archive, args.source_root)
    report["reviewer_source_sha256"] = sha(Path(__file__).read_bytes())
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps(report, sort_keys=True, indent=2))
