"""Independent bit-decode, path coverage and original NDU receipt verification."""
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

S = 2 ** 32


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def dyadic(word):
    bits = int.from_bytes(bytes.fromhex(word), "little")
    assert bits >> 63 == 0
    exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    assert exponent < 2047
    if exponent:
        mantissa += 1 << 52
        power = exponent - 1075
    else:
        power = -1074
    value = Fraction(mantissa * (1 << max(power, 0)), 1 << max(-power, 0))
    assert 0 <= value <= 1
    return value


def nearest_even(value):
    n, d = value.numerator, value.denominator
    quotient, remainder = divmod(n, d)
    if 2 * remainder > d or (2 * remainder == d and quotient % 2):
        quotient += 1
    return quotient


def main():
    root = Path(sys.argv[1]).resolve()
    before = time.perf_counter()
    plan_raw = (root / "PLAN.json").read_bytes()
    plan_sha = sha(plan_raw)
    assert plan_sha == sys.argv[2]
    plan = json.loads(plan_raw)
    for key in ("sources", "inputs"):
        for name, pin in plan[key].items():
            raw = (root / name).read_bytes()
            assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
    fixture_raw = (root / "output/NATIVE_FIXTURES.json").read_bytes()
    fixtures = json.loads(fixture_raw)
    assert fixtures["plan_sha256"] == plan_sha
    result_raw = (root / "output/NATIVE_RESULT.json").read_bytes()
    results = json.loads(result_raw)
    assert results["plan_sha256"] == plan_sha and results["fixture_bytes_sha256"] == sha(fixture_raw)
    assert results["distribution_supported_by_native_interface"] is False
    assert results["synthetic_outcome_references_authenticated"] is False
    assert results["path_count"] == len(fixtures["paths"]) == len(results["results"])
    original = json.loads(gzip.decompress((root / "inputs/original.response.json.gz").read_bytes()))
    expected_signatures = set()
    coverage_entries = 0
    per_world = []
    for world in original["worlds"]:
        rows = world["rows"]
        languages = {}
        for i in sorted(range(len(rows)), key=lambda k: rows[k]["state"]["tick"], reverse=True):
            row = rows[i]
            terminal = set()
            if row["legal"][0]:
                terminal.add(0)
            if row["legal"][4] or row["legal"][5]:
                terminal.update((-S, S))
            language = {((), u) for u in terminal}
            for branch in row["branches"]:
                child = branch["next_native_state_index"]
                assert rows[child]["state"]["tick"] > row["state"]["tick"]
                assert row["legal"][branch["action"]]
                fee = branch["fee_f64_le_hex"]
                language.update(((fee,) + suffix, u) for suffix, u in languages[child])
            languages[i] = language
        world_signatures = set().union(*languages.values())
        expected_signatures.update(world_signatures)
        coverage_entries += sum(map(len, languages.values()))
        per_world.append({"native_states": len(rows), "unique_signatures": len(world_signatures),
                          "root_signatures": len(languages[0]), "state_signature_entries": sum(map(len, languages.values()))})
    actual_signatures = {(tuple(p["fees_f64_le_hex"]), p["terminal_raw"]) for p in fixtures["paths"]}
    assert actual_signatures == expected_signatures and len(actual_signatures) == len(fixtures["paths"])
    paths = {p["id"]: p for p in fixtures["paths"]}
    assert len(paths) == len(fixtures["paths"])
    seen = set()
    word_count = fee_count = projection_count = padded = 0
    max_error = Fraction(0)
    records = []
    def digest(label):
        return hashlib.sha256(("hepta.wsp.ndu-cost-only.v1/" + plan_sha + "/" + label).encode()).digest()
    for observed in results["results"]:
        identifier = observed["id"]
        assert identifier in paths and identifier not in seen
        seen.add(identifier)
        fixture = paths[identifier]
        fees = fixture["fees_f64_le_hex"]
        terminal = fixture["terminal_raw"]
        assert identifier == sha(encoded([fees, terminal]))
        exact_fees = [dyadic(word) for word in fees]
        quantized = [nearest_even(value * S) for value in exact_fees]
        assert observed["fees_q32_raw"] == quantized and all(0 <= q <= S for q in quantized)
        assert observed["zero_edge_identity_padding"] == (len(fees) == 0)
        padded += len(fees) == 0
        costs = quantized if quantized else [0]
        values = [0] * (len(costs) + 1)
        values[-1] = terminal
        projections = 0
        for i in range(len(costs) - 1, -1, -1):
            raw = values[i + 1] - costs[i]
            values[i] = min(S, max(-S, raw))
            projections += raw != values[i]
        assert values == observed["values_raw"]
        assert projections == observed["projection_count"]
        assert values[0] == max(-S, terminal - sum(quantized))
        assert observed["authority_deny_all"] is True and observed["authority_grants_any"] is False
        payload = bytearray(b"hepta.ndu.recursive-utility.scalar.q32.v1")
        for label in ("research-objective", "episode/" + identifier, "represented-cost-q32", "research-unitless",
                      "terminal/" + identifier + "/" + str(terminal)):
            payload.extend(digest(label))
        for value in (terminal, -S, S):
            payload.extend(value.to_bytes(8, "big", signed=True))
        payload.extend(len(costs).to_bytes(8, "big"))
        for i, cost in enumerate(costs):
            payload.extend((i + 1).to_bytes(8, "big"))
            payload.extend(digest("event/" + identifier + "/" + str(i)))
            payload.extend(digest("cost-only-unit-discount"))
            payload.extend((-cost).to_bytes(8, "big", signed=True))
            payload.extend(S.to_bytes(8, "big", signed=True))
        for value in values:
            payload.extend(value.to_bytes(8, "big", signed=True))
        payload.extend(projections.to_bytes(4, "big"))
        assert sha(payload) == observed["evidence_digest"]
        real = max(Fraction(-1), Fraction(terminal, S) - sum(exact_fees, Fraction(0)))
        error = abs(Fraction(values[0], S) - real)
        bound = sum((abs(Fraction(q, S) - f) for q, f in zip(quantized, exact_fees)), Fraction(0))
        assert error <= bound <= Fraction(len(fees), 2 * S)
        max_error = max(max_error, error)
        word_count += len(values)
        fee_count += len(quantized)
        projection_count += projections
        records.append({"id": identifier, "events": len(fees), "root_raw": values[0],
                        "native_digest": observed["evidence_digest"], "real_fee_conversion_error": str(error)})
    assert seen == set(paths)
    execution = json.loads((root / "output/NATIVE_EXECUTION.json").read_bytes())
    assert execution["passed"] is True
    assert execution["plan_sha256"] == plan_sha
    assert execution["fixture_sha256"] == sha(fixture_raw)
    assert execution["native_result_sha256"] == sha(result_raw)
    audit = {"schema": "hepta.ndu-cost-only-independent-native-audit.v1", "passed": True,
             "plan_sha256": plan_sha, "native_result_sha256": sha(result_raw),
             "world_coverage": per_world, "state_signature_entries": coverage_entries,
             "native_paths": len(paths), "q32_words_compared": word_count,
             "fee_conversions_compared": fee_count, "evidence_digests_compared": len(paths),
             "actual_projection_events": projection_count, "zero_edge_identity_paths": padded,
             "maximum_real_fee_conversion_error": str(max_error),
             "all_cost_sum_identities_exact": True, "all_authority_deny_all": True,
             "native_distribution_interface_claimed": False,
             "wall_seconds": time.perf_counter() - before, "paths": records}
    output = root / "output/INDEPENDENT_NATIVE_AUDIT.json"
    assert not output.exists()
    output.write_bytes(encoded(audit))
    print(json.dumps({k: v for k, v in audit.items() if k != "paths"}, indent=2))


if __name__ == "__main__":
    main()
