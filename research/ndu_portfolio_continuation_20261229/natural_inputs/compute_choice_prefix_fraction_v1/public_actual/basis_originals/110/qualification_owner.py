"""Rejections exercise the original SQLite owner, never a synthetic owner receipt."""
from dataclasses import replace
import json
from durable_state_v1.budget_types import Cost
from .retained_contract import Unsupported, canonical
from .scope_readback import capture_pending, assert_current, ProofScope
from .storage_bounds import prove_for_owner
from .qualification_fixtures import fixture, projection

def _capture(f):
    owner, bindings, local, tickets = f
    return capture_pending(owner, "run", "plan", tickets, bindings, local)

def owner_cases(evidence, directory):
    fixtures = {}
    for name, options in (("normal", {}), ("acknowledged", {"acknowledged": True}),
                          ("restored", {"restored": True})):
        f = fixture(directory, name, **options)
        fixtures[name] = f
        owner, bindings, local, tickets = f
        before = projection(owner)
        result = prove_for_owner(owner, "run", "plan", tickets, bindings, local)
        after = projection(owner)
        table, scope = result["table"], result["scope"]
        by_key = {p["key"]: p for p in table["plans"]}
        passed = (canonical(before) == canonical(after) and result["authority"] == "DENY_ALL"
                  and len(table["plans"]) == 15 and sum(len(p["stages"]) for p in table["plans"]) == 180
                  and table["all_prefixes_bound"] == 326176
                  and by_key["copy_video4"]["maximum_retained_upper"] == 325536
                  and len(result["storage_proof_json"].encode()) <= 16384)
        if name == "restored":
            passed = passed and all(f.epoch == 1 for f in local.values())
        evidence.check("actual-owner:" + name, passed, {"scope": scope.record(), "table": table,
            "proof_bytes": len(result["storage_proof_json"].encode()), "before": before, "after": after})

    main = fixtures["normal"]
    owner, bindings, local, tickets = main
    scope = _capture(main)
    def current(candidate=scope, use_owner=owner, use_local=local, use_tickets=tickets, batch="plan"):
        return assert_current(candidate, use_owner, "run", batch, use_tickets, bindings, use_local)
    changed_revision = dict(local, image=replace(local["image"], revision=1))
    changed_epoch = dict(local, image=replace(local["image"], epoch=1))
    changed_digest = dict(local, image=replace(local["image"], state_digest="f" * 64))
    changed_cost = (tickets[0], replace(tickets[1], cost=Cost(events=1)))
    bogus = scope.record()
    bogus["source_generation"] = "f" * 64
    cases = [
        ("boolean-proof", lambda: current(True), owner),
        ("wrong-batch", lambda: current(batch="other"), owner),
        ("partial-batch", lambda: current(use_tickets=tickets[:1]), owner),
        ("reordered-batch", lambda: current(use_tickets=tickets[::-1]), owner),
        ("changed-cost", lambda: current(use_tickets=changed_cost), owner),
        ("stale-revision", lambda: current(use_local=changed_revision), owner),
        ("stale-epoch-same-revision", lambda: current(use_local=changed_epoch), owner),
        ("state-digest", lambda: current(use_local=changed_digest), owner),
        ("forged-source", lambda: current(ProofScope(canonical(bogus))), owner),
    ]
    for name, options in (("old-binding", {"old_binding": True}),
                          ("lower-retained-budget", {"maximum": 4 * 1024 * 1024 - 1}),
                          ("old-wire", {"old_wire": True})):
        f = fixture(directory, name, **options)
        cases.append((name, lambda f=f: _capture(f), f[0]))
    different = fixture(directory, "different-owner")
    cases.append(("different-real-owner", lambda: assert_current(scope, different[0], "run", "plan",
        different[3], different[1], different[2]), different[0]))
    failed = fixture(directory, "failed-batch")
    failed_scope = _capture(failed)
    failed[0].fail_batch("plan", failed[3])
    cases.append(("failed-batch", lambda: assert_current(failed_scope, failed[0], "run", "plan",
        failed[3], failed[1], failed[2]), failed[0]))
    acknowledged = fixture(directory, "ack-stale-scope")
    old_scope = _capture(acknowledged)
    acknowledged[0].acknowledge("run", "setup:controller", acknowledged[1].bound()["controller"],
        __import__("hashlib").sha256(b"").hexdigest())
    cases.append(("acknowledgement-changes-observation", lambda: assert_current(old_scope,
        acknowledged[0], "run", "plan", acknowledged[3], acknowledged[1], acknowledged[2]), acknowledged[0]))
    corrupt = fixture(directory, "fixture-ledger-corruption")
    with corrupt[0]._transaction() as db:
        db.execute("UPDATE durable_limits SET retained_bytes=retained_bytes+1 WHERE run_id='run'")
    # This one is a deliberately damaged disposable fixture; inspect() is still
    # readable, while storage_receipt() correctly refuses the inconsistent ledger.
    cases.append(("ledger-mismatch", lambda: _capture(corrupt), corrupt[0]))
    for kind in ("controller", "decision", "image", "video"):
        f = fixture(directory, "extra-" + kind, extra_member=kind)
        cases.append(("extra-initial-field:" + kind, lambda f=f: _capture(f), f[0]))
    if len(cases) != 20:
        raise AssertionError("fixed 20 real-owner rejections")
    for name, action, actual_owner in cases:
        observer = (lambda actual_owner=actual_owner: actual_owner.inspect("run"))
        evidence.reject("owner-reject:" + name, action, (ValueError,), observer=observer)
