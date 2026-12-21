"""Full typed requests; only the unchanged Rust oracle calculates commitments."""
from copy import deepcopy
from itertools import combinations
import struct

ONE = 1 << 32
U32 = (1 << 32) - 1
U64 = (1 << 64) - 1
ZERO = "00" * 32
DIGEST_FIELDS = [
    ("objective_digest", "objective"),
    ("objective_class_digest", "objective class"),
    ("state_digest", "state"),
    ("policy_digest", "policy"),
    ("completeness.receipt_digest", "completeness receipt"),
    ("completeness.generator_digest", "generator"),
    ("completeness.grammar_digest", "grammar"),
    ("completeness.hard_filter_digest", "hard filter"),
    ("completeness.truncation_digest", "truncation"),
    ("completeness.candidate_set_digest", "candidate set"),
    ("completeness.canonical_order_digest", "candidate order"),
    ("calibration.artifact_digest", "calibration artifact"),
    ("calibration.subgroup_audit_digest", "calibration subgroup audit"),
    ("ood.artifact_digest", "ood artifact"),
    ("ood.detector_digest", "ood detector"),
    ("ood.support_digest", "ood support"),
]


def digest(n):
    assert 0 <= n <= 255
    return (bytes([n]) * 32).hex()


def base(n=2):
    return {
        "decision_id": "decision:admission-oracle",
        "objective_digest": digest(1), "objective_class_digest": digest(2),
        "state_digest": digest(3), "policy_digest": digest(4),
        "policy_generation": 7, "sequence": 10, "minimum_confidence": ONE // 2,
        "maximum_ece_ppm": 50_000, "maximum_ood_false_acceptance_ppm": 5_000,
        "risk_class": 0,
        "completeness": {
            "receipt_digest": digest(5), "generator_digest": digest(6),
            "grammar_digest": digest(7), "hard_filter_digest": digest(8),
            "truncation_digest": digest(9), "candidate_set_digest": digest(10),
            "canonical_order_digest": digest(11), "candidate_count": n,
            "omitted_count_bound": 0,
        },
        "calibration": {
            "artifact_digest": digest(12), "policy_digest": digest(4),
            "objective_class_digest": digest(2), "subgroup_audit_digest": digest(13),
            "generation": 7, "valid_from_sequence": 1, "expires_after_sequence": 100,
            "measured_ece_ppm": 10_000,
        },
        "ood": {
            "artifact_digest": digest(14), "policy_digest": digest(4),
            "detector_digest": digest(15), "support_digest": digest(16),
            "generation": 7, "valid_from_sequence": 1, "expires_after_sequence": 100,
            "maximum_in_domain_score": ONE // 4, "measured_false_acceptance_ppm": 1_000,
        },
        "assignment": {"mode": 0},
        "candidates": [{
            "candidate_id": f"candidate:{i:03}", "legal": True, "hard_veto": False,
            "utility": i - 64, "calibrated_confidence": ONE,
            "ood_score": i, "assignment_probability": 0,
            "support_digest": digest(32 + i % 192),
        } for i in range(n)],
    }


def make(label, request=None, status=0):
    return {"label": label, "request": base() if request is None else request,
            "set_mode": 0, "order_mode": 0, "set_xor": 0, "order_xor": 0,
            "expected_status": status}


def set_path(target, path, value):
    parts = path.split(".")
    for part in parts[:-1]:
        target = target[int(part)] if isinstance(target, list) else target[part]
    if isinstance(target, list):
        target[int(parts[-1])] = value
    else:
        target[parts[-1]] = value


def change_digest(case, field, value):
    set_path(case["request"], field, value)
    if field == "completeness.candidate_set_digest":
        case["set_mode"] = 1
    elif field == "completeness.canonical_order_digest":
        case["order_mode"] = 1


def faults():
    result = []
    for index, (field, _) in enumerate(DIGEST_FIELDS):
        changes = {"request." + field: ZERO}
        if index in (9, 10):
            changes["set_mode" if index == 9 else "order_mode"] = 1
        result.append((f"empty-{index}", 256 + index, changes))
    result += [
        ("set-mismatch", 2, {"set_mode": 2, "set_xor": 0}),
        ("order-mismatch", 3, {"order_mode": 2, "order_xor": 0}),
        ("declared-count", 4, {"request.completeness.candidate_count": 3}),
        ("calibration-policy", 5, {"request.calibration.policy_digest": ZERO}),
        ("ood-policy", 5, {"request.ood.policy_digest": ZERO}),
        ("calibration-objective", 6, {"request.calibration.objective_class_digest": ZERO}),
        ("calibration-generation", 7, {"request.calibration.generation": 8}),
        ("ood-generation", 7, {"request.ood.generation": 8}),
        ("calibration-window", 8, {"request.calibration.valid_from_sequence": 101}),
        ("ood-window", 8, {"request.ood.valid_from_sequence": 101}),
        ("calibration-early", 9, {"request.calibration.valid_from_sequence": 11}),
        ("calibration-late", 9, {"request.calibration.expires_after_sequence": 9}),
        ("ood-early", 9, {"request.ood.valid_from_sequence": 11}),
        ("ood-late", 9, {"request.ood.expires_after_sequence": 9}),
        ("ece", 10, {"request.calibration.measured_ece_ppm": 50_001}),
        ("ood-quality", 11, {"request.ood.measured_false_acceptance_ppm": 5_001}),
        ("support-row0", 768, {"request.candidates.0.support_digest": ZERO}),
        ("order-row1", 513, {"request.candidates.1.candidate_id": "candidate:000"}),
        ("support-row1", 769, {"request.candidates.1.support_digest": ZERO}),
    ]
    return result


def apply_fault(case, fault):
    for path, value in fault[2].items():
        set_path(case, path, value)


def cases():
    out = [make(f"valid/count-{n}", base(n)) for n in (1, 2, 3, 16, 127, 128)]
    fs = faults()
    for fault in fs:
        c = make("single/" + fault[0], status=fault[1]); apply_fault(c, fault); out.append(c)
    for first, second in combinations(fs, 2):
        if first[2].keys() & second[2].keys():
            continue  # Do not silently overwrite one defect with another.
        if (first[0], second[0]) in (("calibration-early", "calibration-late"),
                                     ("ood-early", "ood-late")):
            continue  # Together these create an earlier invalid-window defect.
        c = make(f"precedence/{first[0]}+{second[0]}", status=first[1])
        apply_fault(c, first); apply_fault(c, second); out.append(c)
    for n in (0, 129):
        out.append(make(f"count/{n}", base(n), 1))
        for i, (field, _) in enumerate(DIGEST_FIELDS):
            c = make(f"count/{n}-before-empty-{i}", base(n), 1)
            change_digest(c, field, ZERO); out.append(c)
    for n in (1, 128):
        for declared in (0, 1, 127, 128, U32):
            c = make(f"declared/{n}-{declared}", base(n), 0 if n == declared else 4)
            c["request"]["completeness"]["candidate_count"] = declared; out.append(c)
    for index, (field, _) in enumerate(DIGEST_FIELDS):
        for byte in range(32):
            raw = bytearray(32); raw[byte] = 1
            c = make(f"nonzero-byte/{index}-{byte}", status={9: 2, 10: 3}.get(index, 0))
            change_digest(c, field, raw.hex())
            if field == "policy_digest":
                c["request"]["calibration"]["policy_digest"] = raw.hex()
                c["request"]["ood"]["policy_digest"] = raw.hex()
            if field == "objective_class_digest":
                c["request"]["calibration"]["objective_class_digest"] = raw.hex()
            out.append(c)
    for field, status, seed in [("calibration.policy_digest", 5, 4),
                                ("ood.policy_digest", 5, 4),
                                ("calibration.objective_class_digest", 6, 2)]:
        for byte in range(32):
            raw = bytearray.fromhex(digest(seed)); raw[byte] ^= 1
            c = make(f"equality-byte/{field}-{byte}", status=status)
            change_digest(c, field, raw.hex()); out.append(c)
    for field, status in (("set", 2), ("order", 3)):
        for byte in range(32):
            c = make(f"equality-byte/{field}-{byte}", status=status)
            c[field + "_mode"] = 2; c[field + "_xor"] = byte; out.append(c)
    out.extend(boundary_cases())
    labels = [c["label"] for c in out]
    assert len(labels) == len(set(labels)) and len(out) <= 20_000
    return out


def boundary_cases():
    out = []
    for generation in (0, 1, U64):
        c = make(f"generation/equal-{generation}")
        c["request"]["policy_generation"] = generation
        for key in ("calibration", "ood"):
            c["request"][key]["generation"] = generation
        out.append(c)
        for key in ("calibration", "ood"):
            changed = deepcopy(c); changed["label"] += "-" + key
            changed["request"][key]["generation"] ^= 1
            changed["expected_status"] = 7; out.append(changed)
    for sequence in (0, 1, U64):
        for singleton in (False, True):
            c = make(f"window/{sequence}-singleton-{singleton}")
            c["request"]["sequence"] = sequence
            for key in ("calibration", "ood"):
                c["request"][key]["valid_from_sequence"] = sequence if singleton else 0
                c["request"][key]["expires_after_sequence"] = sequence if singleton else U64
            out.append(c)
    for artifact in ("calibration", "ood"):
        for start, end, sequence, status in [(0, 0, 1, 9), (1, U64, 0, 9),
                                            (U64, U64, U64 - 1, 9), (U64, 0, U64, 8)]:
            c = make(f"window/{artifact}-{start}-{end}-{sequence}", status=status)
            c["request"]["sequence"] = sequence
            for key in ("calibration", "ood"):
                c["request"][key]["valid_from_sequence"] = 0
                c["request"][key]["expires_after_sequence"] = U64
            c["request"][artifact]["valid_from_sequence"] = start
            c["request"][artifact]["expires_after_sequence"] = end; out.append(c)
    for artifact, measured, maximum, error in [
        ("calibration", "measured_ece_ppm", "maximum_ece_ppm", 10),
        ("ood", "measured_false_acceptance_ppm", "maximum_ood_false_acceptance_ppm", 11),
    ]:
        for value, threshold in [(0, 0), (0, U32), (U32, U32), (1, 0),
                                 (U32, U32 - 1), (1_000_001, 1_000_001)]:
            c = make(f"quality/{artifact}-{value}-{threshold}",
                     status=error if value > threshold else 0)
            c["request"][artifact][measured] = value
            c["request"][maximum] = threshold; out.append(c)
    pairs = [("a", "aa"), ("a" * 127, "a" * 128), ("A", "a"),
             ("a-", "a."), ("a0", "a:"), ("a:", "a_"), ("a_", "aa")]
    for position in (0, 1, 7, 8, 15, 16, 31, 32, 63, 64, 126, 127):
        right = list("a" * 128); right[position] = "b"
        pairs.append(("a" * 128, "".join(right)))
    for i, pair in enumerate(pairs):
        assert pair[0].encode() < pair[1].encode()
        for reverse in (False, True):
            c = make(f"id-order/{i}-reverse-{reverse}", status=513 if reverse else 0)
            for row, identifier in zip(c["request"]["candidates"], pair[::-1] if reverse else pair):
                row["candidate_id"] = identifier
            out.append(c)
    c = make("id-order/nonadjacent-repeat", base(3), 514)
    c["request"]["candidates"][2]["candidate_id"] = "candidate:000"; out.append(c)
    for n in (1, 2, 128):
        for index in sorted({0, n - 1}):
            c = make(f"support/{n}-{index}", base(n), 768 + index)
            c["request"]["candidates"][index]["support_digest"] = ZERO; out.append(c)
        if n > 1:
            c = make(f"interleave/{n}-late-order-first-support", base(n), 768)
            c["request"]["candidates"][0]["support_digest"] = ZERO
            c["request"]["candidates"][-1]["candidate_id"] = "candidate:000"; out.append(c)
            c = make(f"interleave/{n}-same-row-order-support", base(n), 512 + n - 1)
            c["request"]["candidates"][-1]["candidate_id"] = "candidate:000"
            c["request"]["candidates"][-1]["support_digest"] = ZERO; out.append(c)
    for omitted in (1, U32):
        c = make(f"inner-scope/omitted-{omitted}")
        c["request"]["completeness"]["omitted_count_bound"] = omitted; out.append(c)
    for risk in (0, 1, 2):
        c = make(f"inner-scope/risk-{risk}-invalid-later-assignment")
        c["request"]["risk_class"] = risk
        c["request"]["assignment"] = {"mode": 1, "random_stream_digest": ZERO,
                                        "draw": ONE, "abstain_probability": ONE}
        c["request"]["candidates"][0]["assignment_probability"] = ONE; out.append(c)
    for field, value in [("legal", False), ("hard_veto", True), ("utility", -(1 << 63)),
                         ("utility", (1 << 63) - 1), ("calibrated_confidence", ONE - 1),
                         ("ood_score", ONE), ("assignment_probability", ONE),
                         ("support_digest", digest(250)), ("candidate_id", "candidate:000a")]:
        c = make(f"canonical-binding/{field}-{value}")
        c["request"]["candidates"][0][field] = value
        c["binding_against"] = "valid/count-2"
        c["order_digest_changes"] = field == "candidate_id"; out.append(c)
    return out


def encode_request(case):
    r = case["request"]
    out = bytearray([case["set_mode"], case["order_mode"], case["set_xor"], case["order_xor"]])

    def number(value, code="Q"):
        out.extend(struct.pack("<" + code, value))

    def text(value):
        raw = value.encode("utf-8"); number(len(raw), "I"); out.extend(raw)

    def dig(value):
        raw = bytes.fromhex(value); assert len(raw) == 32; out.extend(raw)

    text(r["decision_id"])
    for key in ("objective_digest", "objective_class_digest", "state_digest", "policy_digest"):
        dig(r[key])
    for key in ("policy_generation", "sequence", "minimum_confidence"):
        number(r[key])
    for key in ("maximum_ece_ppm", "maximum_ood_false_acceptance_ppm"):
        number(r[key], "I")
    number(r["risk_class"], "B")
    c = r["completeness"]
    for key in ("receipt_digest", "generator_digest", "grammar_digest", "hard_filter_digest",
                "truncation_digest", "candidate_set_digest", "canonical_order_digest"):
        dig(c[key])
    number(c["candidate_count"], "I"); number(c["omitted_count_bound"], "I")
    for artifact, fields, quality in [
        ("calibration", ("artifact_digest", "policy_digest", "objective_class_digest", "subgroup_audit_digest"), "measured_ece_ppm"),
        ("ood", ("artifact_digest", "policy_digest", "detector_digest", "support_digest"), "measured_false_acceptance_ppm"),
    ]:
        c = r[artifact]
        for key in fields:
            dig(c[key])
        for key in ("generation", "valid_from_sequence", "expires_after_sequence"):
            number(c[key])
        if artifact == "ood":
            number(c["maximum_in_domain_score"])
        number(c[quality], "I")
    a = r["assignment"]; number(a["mode"], "B")
    if a["mode"] == 1:
        dig(a["random_stream_digest"]); number(a["draw"]); number(a["abstain_probability"])
    number(len(r["candidates"]), "I")
    for c in r["candidates"]:
        text(c["candidate_id"]); number(int(c["legal"]), "B"); number(int(c["hard_veto"]), "B")
        number(c["utility"], "q")
        for key in ("calibrated_confidence", "ood_score", "assignment_probability"):
            number(c[key])
        dig(c["support_digest"])
    assert len(out) <= 100_000
    return bytes(out)


def batch_input(rows):
    out = bytearray(b"IADMSP01" + struct.pack("<I", len(rows)))
    for case in rows:
        label = case["label"].encode(); body = encode_request(case)
        assert len(label) <= 256
        out.extend(struct.pack("<I", len(label))); out.extend(label)
        out.extend(struct.pack("<I", len(body))); out.extend(body)
    return bytes(out)
