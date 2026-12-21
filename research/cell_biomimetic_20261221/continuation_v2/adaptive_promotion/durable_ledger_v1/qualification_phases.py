"""Separate-process qualification; hard exits are declared crash injection."""
from copy import deepcopy
import os
import hashlib
from pathlib import Path
import shutil
import sqlite3
import sys
import time
from bindings import CellError, PendingExecution, RequestConflict
from ledger_contract import partition
from ledger_scoring import ScoringComponent
from qualification_support import (
    N, CAMPAIGN, Bomb, FixtureScorer, batch, expected_campaign, ident, open_ledger,
    read, refused, reserve, submit, write, Ledger,
)


def first_allocation(root):
    ledger = Ledger.create(root / "ledger", CAMPAIGN)
    _, receipt, _ = reserve(ledger, "lost-allocation")
    initial = ledger.owner.checkpoint(partition(CAMPAIGN, 1))
    write(root, "FIRST_RESERVATION.json", receipt)
    write(root, "FIRST_CHECKPOINT.json", initial)
    write(root, "ALLOCATION_PROCESS.json", dict(pid=os.getpid(), next_j=ledger.frontier(),
                                                attempt=1, exit_code=71, scorer_calls=0))
    os._exit(71)


def score_then_lost_reply(root):
    ledger = open_ledger(root)
    protocol, receipt, pdigest = reserve(ledger, "lost-allocation")
    assert receipt == read(root, "FIRST_RESERVATION.json") and ledger.frontier() == 2
    refusals, variants = [], []
    for field in ("candidate_digest", "baseline_digest", "scorer_digest", "distribution_digest", "quantization_digest"):
        altered = deepcopy(protocol)
        altered[field] = ident("changed-" + field)
        variants.append((field, altered))
    altered = deepcopy(protocol); altered["expected_n"] = N - 1; variants.append(("n", altered))
    altered = deepcopy(protocol); altered["metrics"][0]["threshold_q"] = 1; variants.append(("threshold", altered))
    altered = deepcopy(protocol); altered["metrics"][0]["weight"] = [1, 4]; variants.append(("weight", altered))
    altered = deepcopy(protocol)
    altered["metrics"][0].update(min_q=-1, max_q=1, bound_q=2)
    variants.append(("metric_range", altered))
    for name, altered in variants:
        refusals.append(refused(name, RequestConflict, lambda v=altered: ledger.reserve("lost-allocation", v)))
    assert ledger.frontier() == 2
    retained = batch(receipt, protocol, "first")
    submission = submit(ledger, "lost-allocation", protocol, receipt, retained)
    assert submission["accepted"]
    assert submit(ledger, "lost-allocation", protocol, receipt, retained) == submission
    replacement = batch(receipt, protocol, "replacement")
    refusals.append(refused("replace-fixed-batch", RequestConflict,
                             lambda: submit(ledger, "lost-allocation", protocol, receipt, replacement)))
    write(root, "PROTOCOL_REFUSALS.json", dict(pid=os.getpid(), refusals=refusals))

    def crash_after_owner(_key, _expected, original_receipt):
        # Only this instance's post-owner wrapper is interrupted.
        assert original_receipt["status"] == "committed"
        write(root, "LOST_FINALIZATION_RECEIPT.json", original_receipt)
        write(root, "LOST_FINALIZATION_PROCESS.json", dict(pid=os.getpid(), exit_code=72,
                                                         owner_committed=True, ledger_state="CLAIMED"))
        os._exit(72)

    ledger._finish = crash_after_owner
    ledger.execute("lost-allocation", pdigest, FixtureScorer(root))
    raise AssertionError("declared post-owner crash did not occur")


def recover_and_negative_batches(root):
    ledger = open_ledger(root)
    original = ledger.inspect("lost-allocation")
    pdigest = original["protocol_digest"]
    refusals = [refused("no-automatic-committed-retry", PendingExecution,
                         lambda: ledger.execute("lost-allocation", pdigest, Bomb()))]
    recovered = ledger.reconcile_committed("lost-allocation", pdigest)
    assert recovered["status"] == "RULE_PASS"
    assert recovered["owner_receipt"] == read(root, "LOST_FINALIZATION_RECEIPT.json")
    assert ledger.execute("lost-allocation", pdigest, Bomb()) == recovered

    part = partition(CAMPAIGN, 1)
    component = ScoringComponent(ledger, 1, original["protocol"], None)
    initial = read(root, "FIRST_CHECKPOINT.json")
    refusals.append(refused("effectful-old-checkpoint-rewind", CellError,
        lambda: ledger.owner.restore(part, component, initial["digest"], component.identity.digest)))
    current = ledger.owner.checkpoint(part)
    restored = ledger.owner.restore(part, component, current["digest"], component.identity.digest)
    assert ledger.frontier() == 2 and restored["epoch"] == current["epoch"] + 1
    assert ledger.execute("lost-allocation", pdigest, Bomb()) == recovered

    bad, br, bd = reserve(ledger, "bad-candidate", "bad")
    assert br["j"] == 2
    assert submit(ledger, "bad-candidate", bad, br, batch(br, bad, "bad"))["accepted"]
    held = ledger.execute("bad-candidate", bd, FixtureScorer(root))
    assert held["status"] == "RULE_HOLD"
    assert ledger.execute("bad-candidate", bd, Bomb()) == held

    results = []
    p, r, d = reserve(ledger, "partial")
    partial = batch(r, p, "partial", N - 1)
    results.append(submit(ledger, "partial", p, r, partial))
    assert not results[-1]["accepted"] and "incomplete_fixed_batch" in results[-1]["errors"]
    assert ledger.execute("partial", d, Bomb()) == results[-1]
    refusals.append(refused("partial-cannot-fill-later", RequestConflict,
        lambda: submit(ledger, "partial", p, r, batch(r, p, "partial", N))))

    p, r, d = reserve(ledger, "reused", sampler="functional-sampler-alias")
    duplicate = batch(r, p, "partial", N)
    duplicate["batch_receipt_id"] = "batch:reused"
    results.append(submit(ledger, "reused", p, r, duplicate))
    assert not results[-1]["accepted"] and len(results[-1]["conflicts"]) == 2 * (N - 1)
    assert ledger.execute("reused", d, Bomb()) == results[-1]

    p, r, d = reserve(ledger, "wrong-reservation")
    wrong = batch(r, p, "wrong")
    wrong["reservation"] = read(root, "FIRST_RESERVATION.json")
    results.append(submit(ledger, "wrong-reservation", p, r, wrong))
    assert not results[-1]["accepted"] and "reservation_mismatch" in results[-1]["errors"]
    assert ledger.execute("wrong-reservation", d, Bomb()) == results[-1]

    p, r, d = reserve(ledger, "within-batch-duplicate")
    repeated = batch(r, p, "within")
    repeated["rows"][-1] = deepcopy(repeated["rows"][0])
    results.append(submit(ledger, "within-batch-duplicate", p, r, repeated))
    assert not results[-1]["accepted"] and len(results[-1]["conflicts"]) == 2
    assert ledger.execute("within-batch-duplicate", d, Bomb()) == results[-1]

    p, r, d = reserve(ledger, "interrupted")
    assert r["j"] == 7
    assert submit(ledger, "interrupted", p, r, batch(r, p, "interrupted"))["accepted"]
    write(root, "RECOVERED_AND_NEGATIVE.json", dict(pid=os.getpid(), recovered=recovered, hold=held,
        restored_checkpoint=restored, refusals=refusals, rejected_batches=results, next_j=ledger.frontier()))
    ledger.close()


def interrupt_scorer(root):
    ledger = open_ledger(root)
    row = ledger.inspect("interrupted")
    assert row["state"] == "READY" and row["j"] == 7
    ledger.execute("interrupted", row["protocol_digest"], FixtureScorer(root, crash=True))
    raise AssertionError("declared interrupted scorer did not stop")


def recover_unknown(root):
    ledger = open_ledger(root)
    row = ledger.inspect("interrupted")
    assert row["state"] == "CLAIMED"
    pdigest = row["protocol_digest"]
    refusals = [
        refused("pending-execute", PendingExecution, lambda: ledger.execute("interrupted", pdigest, Bomb())),
        refused("pending-readback", PendingExecution, lambda: ledger.reconcile_committed("interrupted", pdigest)),
    ]
    status = ledger.owner.status(partition(CAMPAIGN, 7))
    assert status["pending"] == ["confirmation"]
    result = ledger.abandon("interrupted", pdigest, "unknown-outcome-retained")
    assert result["status"] == "ABANDONED_SPENT" and result["owner_status"] == "pending"
    assert ledger.execute("interrupted", pdigest, Bomb()) == result
    assert ledger.owner.status(partition(CAMPAIGN, 7))["pending"] == ["confirmation"]
    write(root, "PENDING_RECOVERY.json", dict(pid=os.getpid(), refusals=refusals,
        result=result, owner_status=status, next_j=ledger.frontier(), scorer_calls=0))
    ledger.close()


def concurrent_reserve(root, label):
    write(root, "CONCURRENT_READY_" + label + ".json", dict(pid=os.getpid()))
    deadline = time.monotonic() + 30
    while not (root / "CONCURRENT_GO.json").exists():
        if time.monotonic() >= deadline:
            raise TimeoutError("one-shot concurrent allocation barrier")
        time.sleep(0.01)
    ledger = open_ledger(root)
    _, receipt, _ = reserve(ledger, "after-unknown", "next")
    assert receipt["j"] == 8 and ledger.frontier() == 9
    write(root, "CONCURRENT_" + label + ".json", dict(pid=os.getpid(), reservation=receipt, scorer_calls=0))
    ledger.close()


def final_success(root):
    ledger = open_ledger(root)
    p, r, d = reserve(ledger, "after-unknown", "next")
    assert r == read(root, "CONCURRENT_a.json")["reservation"] == read(root, "CONCURRENT_b.json")["reservation"]
    assert submit(ledger, "after-unknown", p, r, batch(r, p, "next"))["accepted"]
    result = ledger.execute("after-unknown", d, FixtureScorer(root))
    assert result["status"] == "RULE_PASS"
    assert ledger.reconcile_committed("after-unknown", d) == result
    assert ledger.execute("after-unknown", d, Bomb()) == result
    assert ledger.frontier() == 9
    refusals = [
        refused("allocation-capacity-spent", ValueError, lambda: reserve(ledger, "over-capacity", "next")),
        refused("same-directory-cannot-reset", FileExistsError, lambda: Ledger.create(root / "ledger", CAMPAIGN)),
        refused("campaign-binding-change", ValueError, lambda: Ledger.open(root / "ledger", ident("another-campaign"))),
    ]
    assert ledger.frontier() == 9
    write(root, "FINAL_SUCCESS.json", dict(pid=os.getpid(), result=result, refusals=refusals,
                                          pending_original=ledger.owner.status(partition(CAMPAIGN, 7))))
    write(root, "LEDGER_AUDIT.json", ledger.audit())
    ledger.close()


def lost_history_copy(root):
    original_path = root / "ledger/owner.sqlite"
    original = original_path.read_bytes()
    copied = root / "lost-history-copy"
    shutil.copytree(root / "ledger", copied)
    db = sqlite3.connect(copied / "owner.sqlite")
    with db:
        deleted = db.execute("DELETE FROM promotion_seen WHERE kind='receipt' AND name='receipt:first:0'").rowcount
    db.close()
    assert deleted == 1
    failure = refused("missing-consumption-history", ValueError,
                      lambda: Ledger.open(copied, expected_campaign()))
    after = original_path.read_bytes()
    assert original == after
    write(root, "LOST_HISTORY_REFUSAL.json", dict(pid=os.getpid(), refusal=failure, scorer_calls=0,
        original_db_changed=(original != after), original_bytes=len(original),
        original_before_sha256=hashlib.sha256(original).hexdigest(),
        original_after_sha256=hashlib.sha256(after).hexdigest()))


PHASES = {
    "allocate": first_allocation, "lost-reply": score_then_lost_reply,
    "recover": recover_and_negative_batches, "interrupt": interrupt_scorer,
    "unknown": recover_unknown, "concurrent-a": lambda r: concurrent_reserve(r, "a"),
    "concurrent-b": lambda r: concurrent_reserve(r, "b"), "final": final_success,
    "lost-history": lost_history_copy,
}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in PHASES:
        raise SystemExit("phase and existing qualification root required")
    target = Path(sys.argv[2]).resolve(strict=True)
    PHASES[sys.argv[1]](target)
