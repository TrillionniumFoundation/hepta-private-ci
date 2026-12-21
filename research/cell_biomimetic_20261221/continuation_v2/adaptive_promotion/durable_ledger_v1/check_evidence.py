"""Read-only independent dataflow check; reuse pinned exact rule, never the scorer."""
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
from urllib.parse import quote

EXACT_SHA = "4e34e706963340bd522d4084078597b4ed4ebb56bba4ef72d80881c7beb80749"


def jread(path):
    return json.loads(path.read_bytes())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def wire(value):
    if type(value) is Fraction:
        return [str(value.numerator), str(value.denominator)]
    if type(value) is dict:
        return {k: wire(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [wire(v) for v in value]
    return value


def partition(ledger_id, j):
    data = bytearray(b"hepta.cell.state-partition.v1\0")
    for item in ("research", ledger_id, "promotion-attempt", "attempt:" + str(j)):
        encoded = item.encode()
        data.extend(len(encoded).to_bytes(4, "big"))
        data.extend(encoded)
    return hashlib.sha256(data).hexdigest()


def main(root):
    dbpath = root / "ledger/owner.sqlite"
    original = dbpath.read_bytes()
    for suffix in ("-wal", "-journal"):
        p = Path(str(dbpath) + suffix)
        assert not p.exists() or p.stat().st_size == 0, "all writers must be closed and checkpointed"
    uri = "file:" + quote(str(dbpath.resolve()), safe="/") + "?mode=ro&immutable=1"
    db = sqlite3.connect(uri, uri=True)
    db.row_factory = sqlite3.Row
    exact_path = Path(__file__).resolve().parent.parent / "exact_gate.py"
    assert hashlib.sha256(exact_path.read_bytes()).hexdigest() == EXACT_SHA
    spec = importlib.util.spec_from_file_location("_ledger_checker_exact_rule", exact_path)
    exact = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exact)

    campaign = dict(db.execute("SELECT * FROM promotion_campaign").fetchone())
    config = json.loads(campaign["record"])
    assert campaign["next_j"] == 9
    assert campaign["digest"] == digest(["hepta.adaptive-promotion.campaign.v1", config])
    anchor = jread(root / "ledger/LEDGER.json")
    assert anchor["campaign_digest"] == campaign["digest"] and anchor["campaign"] == config
    attempts = [dict(r) for r in db.execute("SELECT * FROM promotion_attempts ORDER BY j")]
    assert [r["j"] for r in attempts] == list(range(1, 9))
    assert [r["state"] for r in attempts] == ["FINAL", "FINAL", "REJECTED", "REJECTED",
                                             "REJECTED", "REJECTED", "ABANDONED", "FINAL"]
    events = {r["event"]: dict(r) for r in db.execute("SELECT * FROM promotion_events")}
    assert len([e for e in events.values() if e["kind"] == "PROTOCOL_FROZEN"]) == 8
    calls = [dict(r) for r in db.execute("SELECT * FROM promotion_calls ORDER BY j,ordinal,arm")]
    assert len(calls) == 197
    assert sum(c["phase"] == "RETURNED" for c in calls) == 196
    assert sum(c["phase"] == "STARTED" for c in calls) == 1
    assert all(c["phase"] in ("RETURNED", "STARTED") for c in calls)
    seen, allocated = {}, Fraction(0)
    gate_recomputations = 0
    known_reported_work = sum(c["work_units"] for c in calls if c["work_units"] is not None)
    assert known_reported_work == 196
    for row in attempts:
        j = row["j"]
        protocol, reservation = json.loads(row["protocol"]), json.loads(row["reservation"])
        assert row["protocol_digest"] == digest(["hepta.adaptive-promotion.protocol.v1", protocol])
        claimed = reservation.pop("receipt_digest")
        assert claimed == digest(reservation)
        reservation["receipt_digest"] = claimed
        assert reservation["j"] == j and reservation["request"] == row["request"]
        assert reservation["protocol_digest"] == row["protocol_digest"]
        assert reservation["campaign_digest"] == campaign["digest"]
        assert reservation["exact_source_sha256"] == EXACT_SHA
        alphas = exact.allocation(Fraction(*config["delta"]), j,
                                  tuple(Fraction(*m["weight"]) for m in protocol["metrics"]))
        assert reservation["alphas"] == wire(alphas)
        allocated += sum(alphas)
        frozen = events[reservation["freeze_event"]]
        assert frozen["kind"] == "PROTOCOL_FROZEN" and frozen["j"] == j
        assert json.loads(frozen["record"]) == dict(request=row["request"], protocol_digest=row["protocol_digest"])
        batch, receipt = json.loads(row["batch"]), json.loads(row["submission"])
        assert digest(["batch", batch]) == row["batch_digest"] == receipt["batch_digest"]
        assert receipt["event"] > reservation["freeze_event"]
        assert events[receipt["event"]]["kind"] == "BATCH_RETAINED"
        assert receipt["accepted"] is (j in (1, 2, 7, 8))
        assert len(batch["rows"]) == (31 if j == 3 else 32)
        if receipt["accepted"]:
            assert batch["reservation"] == reservation
            assert all(x["reservation_digest"] == claimed for x in batch["rows"])
        # This fixed fixture submits in j order; the general implementation orders by event.
        claims = [("batch", batch["batch_receipt_id"])]
        claims += [(kind, sample[field]) for sample in batch["rows"]
                   for kind, field in (("receipt", "receipt_id"), ("unit", "unit_id"))]
        conflicts, new = [], 0
        for kind, name in claims:
            key = (kind, name)
            if key in seen:
                conflicts.append(dict(kind=kind, source=protocol["sampler_id"], name=name,
                                      first_attempt=seen[key][1]))
            else:
                seen[key] = (protocol["sampler_id"], j)
                new += 1
        assert receipt["new_receipt_claims"] == new and receipt["conflicts"] == conflicts
        own_calls = [c for c in calls if c["j"] == j]
        for call in own_calls:
            started = events[call["start_event"]]
            assert started["kind"] == "ARM_STARTED" and started["j"] == j
            assert started["event"] > receipt["event"]
            expected_sample = batch["rows"][call["ordinal"]]
            detail = json.loads(started["record"])
            assert detail == dict(ordinal=call["ordinal"], arm=call["arm"],
                                  receipt_id=expected_sample["receipt_id"], unit_id=expected_sample["unit_id"])
            marker = jread(root / f"scorer_entries/j{j:02d}-{call['ordinal']:02d}-{call['arm']}.json")
            assert marker["pid"] == call["pid"] == started["pid"]
            assert marker["arm"] == call["arm"] and marker["model_digest"] == protocol[call["arm"] + "_digest"]
            assert marker["payload"] == expected_sample["payload"]
            assert marker["context"] == dict(j=j, request=row["request"], ordinal=call["ordinal"],
                receipt_id=expected_sample["receipt_id"], protocol_digest=row["protocol_digest"],
                reservation_digest=expected_sample["reservation_digest"])
            if call["phase"] == "RETURNED":
                assert call["finish_event"] > call["start_event"] and call["elapsed_ns"] >= 0
                assert events[call["finish_event"]]["kind"] == "ARM_RETURNED"
                assert call["work_units"] == json.loads(call["raw"])["work_units"] == 1
            else:
                assert j == 7 and call["ordinal"] == 2 and call["arm"] == "candidate"
                assert all(call[x] is None for x in ("finish_event", "raw", "elapsed_ns", "work_units"))
        part = partition(config["ledger_id"], j)
        cell = db.execute("SELECT * FROM cells WHERE partition=?", (part,)).fetchone()
        intent = db.execute("SELECT * FROM intents WHERE partition=?", (part,)).fetchone()
        identity = dict(implementation="adaptive-promotion-ledger-v1", bundle_digest=row["protocol_digest"],
                        effectful=True, configuration_digest=campaign["digest"])
        assert json.loads(cell["identity"]) == identity
        if j in (1, 2, 8):
            assert len(own_calls) == 64 and intent["status"] == "committed"
            owner = json.loads(intent["receipt"])
            final = json.loads(row["final"])
            assert final["owner_receipt"] == owner and final["authority"] == "NONE"
            assert final["preparation_cost"] == protocol["preparation_cost"]
            assert all(x is None for x in final["preparation_cost"].values())
            assert owner["identity_digest"] == digest(identity)
            assert owner["partition_digest"] == part and owner["request_id"] == "confirmation"
            assert owner["work_units"] == 65 and owner["elapsed_ns"] >= 0
            assert owner["status"] == "committed" and owner["epoch"] == 0
            assert cell["remaining"] == 192
            output = owner["output"]
            assert output["completed_rows"] == 32 and output["arm_callbacks"] == 64
            assert output["protocol_digest"] == row["protocol_digest"]
            assert output["batch_digest"] == row["batch_digest"]
            by_key = {(c["ordinal"], c["arm"]): json.loads(c["raw"]) for c in own_calls}
            rules = []
            for k, (m, alpha) in enumerate(zip(protocol["metrics"], alphas)):
                scores = tuple(by_key[(i, "candidate")]["metrics_q"][k]
                               - by_key[(i, "baseline")]["metrics_q"][k] for i in range(32))
                checked = exact.lower_gate(scores, bound_q=m["bound_q"], threshold_q=m["threshold_q"],
                                            expected_count=32, alpha=alpha)
                rules.append(dict(metric=m["id"], result=wire(checked)))
                gate_recomputations += 1
            assert output["metrics"] == rules
            assert final["status"] == output["verdict"] == ("RULE_HOLD" if j == 2 else "RULE_PASS")
            assert cell["generation"] == (1 if j == 1 else 0)
        elif j == 7:
            assert len(own_calls) == 5 and intent["status"] == "pending" and intent["receipt"] is None
            assert cell["remaining"] == 0 and intent["reserved"] == 257
            final = json.loads(row["final"])
            assert final["status"] == "ABANDONED_SPENT" and final["owner_status"] == "pending"
        else:
            assert not own_calls and intent is None and json.loads(row["final"]) == receipt
    actual_seen = {(r["kind"], r["name"]): (r["source"], r["j"]) for r in db.execute("SELECT * FROM promotion_seen")}
    assert actual_seen == seen and len(seen) == 454
    assert len(list((root / "scorer_entries").glob("*.json"))) == 197
    assert allocated == Fraction(2, 45) < Fraction(*config["delta"])
    assert gate_recomputations == 6
    owner_observations = [dict(r) for r in db.execute("SELECT * FROM attempts")]
    assert len(owner_observations) == 3
    assert all(r["phase"] == "settled" and r["work_units"] == 65
               and r["readback_elapsed_ns"] is None for r in owner_observations)
    assert jread(root / "FIRST_RESERVATION.json") == json.loads(attempts[0]["reservation"])
    assert jread(root / "LOST_FINALIZATION_RECEIPT.json") == json.loads(attempts[0]["final"])["owner_receipt"]
    assert jread(root / "CONCURRENT_a.json")["reservation"] == jread(root / "CONCURRENT_b.json")["reservation"]
    loss = jread(root / "LOST_HISTORY_REFUSAL.json")
    assert loss["refusal"]["refused"] and loss["original_db_changed"] is False
    assert loss["original_before_sha256"] == loss["original_after_sha256"] == hashlib.sha256(original).hexdigest()
    capacity = jread(root / "FINAL_SUCCESS.json")["refusals"]
    assert len(capacity) == 3 and all(x["refused"] for x in capacity)
    phases = jread(root / "PROCESS_RESULTS.json")["processes"]
    assert len(phases) == 9 and len({x["pid"] for x in phases}) == 9
    assert all(x["returncode"] == x["expected_returncode"] and not x["timed_out"] for x in phases)
    expected_codes = [71, 72, 0, 79, 0, 0, 0, 0, 0]
    assert [x["returncode"] for x in phases] == expected_codes
    db.close()
    assert dbpath.read_bytes() == original
    return dict(status="PASS_FINITE_DURABLE_LEDGER_QUALIFICATION", distinct_fixture_processes=9,
        reserved_attempts=8, next_attempt_index=9, known_unique_units=223, known_receipt_claims=454,
        scorer_entries=197, scorer_returns=196, unknown_scorer_returns=1,
        settled_original_owner_receipts=3, settled_original_owner_work=195,
        partial_known_reported_arm_work=4, total_known_reported_arm_work=196,
        unknown_work_not_imputed=True, arithmetic_rules_recomputed_without_scorer=gate_recomputations,
        allocated_global_alpha=wire(allocated), original_pending_retained=True,
        original_database_unchanged_by_checker=True, native_calls=0, training_calls=0,
        authority="NONE", scope="fixed functional fixture; not empirical iid, production adoption or RSI")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.flags.optimize:
        raise SystemExit("existing evidence root and enabled assertions required")
    print(json.dumps(main(Path(sys.argv[1]).resolve(strict=True)), sort_keys=True))
