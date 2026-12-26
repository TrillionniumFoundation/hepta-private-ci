"""Branch at each action boundary in the same public mock scenario, never a real device."""
import asyncio
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from ........data import require
from ...... import fit
from ......context import adapt
from .....score import extra_panel
from ....bridge import reader, bill
from ..train import HERE, prepare
from .policy import Checkpoint, Prefix, Rule, State, operations, run


def compare(totals, kind, known, outcome, expected, final):
    accepted = outcome.reason == "done"
    sequence = known.done + outcome.changes
    same = sequence == expected
    repeated = len(sequence) != len(set(sequence))
    passed = accepted and outcome.user.terminal()
    equal = accepted and outcome.user.world.user_tools.db == final
    stats = totals[kind]
    stats.update(dict(cases=1, accepted=int(accepted),
                      conflict=int(outcome.reason == "conflict"),
                      no_consensus=int(outcome.reason == "uncertain"),
                      omitted=outcome.omitted, repeated=int(repeated),
                      partial=int(bool(sequence) and not accepted),
                      wrong_sequence=int(accepted and not same),
                      state_drift=int(accepted and not equal),
                      assertion_failure=int(accepted and not passed),
                      passed=int(passed and equal and same and not repeated),
                      prefix_writes=len(known.done), recovery_writes=len(outcome.changes),
                      recovery_approvals=outcome.approvals, checks=outcome.checks,
                      questions=6+outcome.questions,
                      calls=6+outcome.questions+len(sequence)+outcome.checks))


async def panel(binary, snapshots, users):
    ledger, seen = [], set()
    actual, missing, sdk = Counter(), Counter(), Counter()
    totals = defaultdict(Counter)
    for i, user in enumerate(users):
        prefix = Prefix(user)
        view = prefix.site.ask()
        plan = None
        branches = []
        while plan is None or len(prefix.done) < len(plan):
            # A fresh reader forks the same pre-withdrawal authority at this position.
            with reader(binary, ledger) as host:
                host.allow_mock_mms(snapshots)
                status, raw = host.serve([fit.encode(view.bits)], tuple)
                require(status == "committed" and raw[0] >= 0, "initial native proposal")
                current = operations(raw[0], view)
                if plan is None:
                    plan = current
                require(current == plan and plan, "same initial proposal in all forks")
                slot = plan[len(prefix.done)]
                proposed = prefix.checkpoint(State.PROPOSED)
                prefix.apply(slot)
                confirmed = prefix.checkpoint(State.CONFIRMED)
                host.withdraw("A" if i % 2 == 0 else "B")
                actual["stored_prefix_operations"] += 1
                # Issued with no receipt. Neither the hidden outcome nor a post-hoc
                # diagnostic can enter the decision to stop.
                for hidden in (proposed, confirmed):
                    no_receipt = Checkpoint(hidden.user, proposed.done, State.UNKNOWN)
                    refused = await run(host, no_receipt, Rule.RECEIPT)
                    require(refused.reason == "no_receipt" and not refused.changes
                            and not refused.questions and not refused.checks
                            and not refused.approvals, "no recovery when effect is unknown")
                    missing["denied"] += 1
                    missing["calls_including_issuance"] += 6+len(proposed.done)+1
                left = proposed.user.copy().ask()
                right = confirmed.user.copy().ask()
                missing.update(dict(pairs=1, indistinguishable=int(left == right),
                                    audit_questions=left.count+right.count))
                for known in (proposed, confirmed):
                    for rule in Rule:
                        outcome = await run(host, known, rule)
                        actual["direct_recovery_writes"] += len(outcome.changes)
                        actual["direct_recovery_approvals"] += outcome.approvals
                        name = known.state.value+"_"+rule.value
                        branches.append((name, known, outcome))
                        if slot in seen:
                            continue
                        again = await run(host, known, rule, sdk=True)
                        require((again.reason, again.changes, again.approvals, again.checks,
                                 again.user.world.user_tools.db) ==
                                (outcome.reason, outcome.changes, outcome.approvals, outcome.checks,
                                 outcome.user.world.user_tools.db), "offline SDK and local policy")
                        sdk.update(dict(runs=1, approved=again.approvals, interruptions=again.approvals,
                                        writes=len(again.changes), checks=again.checks,
                                        conflicts=int(again.reason == "conflict"),
                                        omitted=again.omitted))
                seen.add(slot)
        # Only after every proposal and effect for this task is final, open the audit reference.
        target = fit.hand(view.bits)
        expected = operations(target, view)
        ok, n, final = adapt.execute(user, view, target, True)
        require(ok and expected == plan and n == len(plan)
                and prefix.site.user.world.user_tools.db == final, "prefix quality")
        for name, known, outcome in branches:
            compare(totals, name, known, outcome, expected, final)
    return dict(tasks=len(users), actual=actual, pipe=bill(ledger), unknown=missing,
                sdk=dict(categories=len(seen), **sdk), methods=dict(totals))


def study(repo, binary):
    training, timing, models = prepare(repo, binary)
    require(training == json.loads((HERE/"lock.json").read_text()), "independent candidate lock")
    start = wall()
    old, _ = fit.sources(repo)
    recipes, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    inputs = {k: [adapt.Scenario(lib, item) for item in group] for k, group in recipes.items()}
    timing["inputs_ns"] = wall()-start
    previous = json.loads((HERE/"results.json").read_text())
    require(overlap == previous["overlap"], "disclosed panel")
    results = {}
    with offline():
        for key, users in inputs.items():
            start = wall()
            result = asyncio.run(panel(binary, models["R9"], users))
            timing[key+"_ns"] = wall()-start
            require(result["unknown"]["pairs"] == previous["baseline"][key]["writes"],
                    "complete action position coverage")
            results[key] = result
    return dict(panels=results, overlap=overlap), timing


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
