"""Independent finite checks of assignment, missingness, bounds and update binding."""
import argparse
import copy
import json
import math
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from bound import LAMBDAS, VAR_LAMBDAS, centered, log_interval, radius, psi, variance_parameters
from examples import old_task_examples, run as examples
from lineage import Lineage
from protocol import Book, Costs, Manifest, Receipt, digest
from retention import equivalent
from risk import Reserve

HERE = Path(__file__).resolve().parent


def jsonable(value):
    if isinstance(value, F):
        return dict(exact=str(value), decimal=float(value))
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    return value


def require_failure(function):
    try:
        function()
    except ValueError:
        return
    raise AssertionError("bad operation was accepted")


def exp_lower(x, terms=24):
    assert x >= 0
    total, term = F(1), F(1)
    for k in range(1, terms):
        term *= x/k
        total += term
    return total


def cosh_upper(x, terms=24):
    x = abs(x)
    term, total = F(1), F(1)
    for k in range(1, terms):
        term *= x*x/((2*k-1)*(2*k))
        total += term
    first = term*x*x/((2*terms-1)*(2*terms))
    return total+first/(1-x*x/((2*terms+1)*(2*terms+2)))


def estimator_checks():
    c = Costs(("step",), (2,), (F(1, 4),), F(1, 8))
    pairs = []
    for r0, r1, u0, u1 in product((F(0), F(1, 2), F(1)), (F(0), F(1, 2), F(1)), range(3), range(3)):
        a, b = r0-c.bill((u0,)), r1-c.bill((u1,))
        g0, g1 = (centered(z, r, c.low, c.high) for z, r in ((0, a), (1, b)))
        delta = b-a
        assert (g0+g1)/2 == delta
        assert -c.width <= min(g0, g1) <= max(g0, g1) <= c.width
        amp = (g1-g0)/(2*c.width)
        assert abs(amp) <= 1
        for lam in LAMBDAS:
            # This independently evaluates the finite conditional moment bound
            # with rational upper/lower Taylor bounds, never rounded exponentials.
            assert cosh_upper(lam*amp) <= exp_lower(lam*lam/2)
        pairs.append((g0, g1, delta))
    missing_checks = 0
    # Exhaust 4^3 potential-return tables, 8 assignments and 8 visibility masks.
    pure = [(centered(0, a, F(0), F(1)), centered(1, b, F(0), F(1)))
            for a, b in product((F(0), F(1)), repeat=2)]
    for rows in product(pure, repeat=3):
        for arms in product((0, 1), repeat=3):
            complete = [row[z] for row, z in zip(rows, arms)]
            for mask in product((0, 1), repeat=3):
                incomplete = [x if visible else F(-1) for x, visible in zip(complete, mask)]
                assert all(sum(incomplete[:n]) <= sum(complete[:n]) for n in range(1, 4))
                missing_checks += 1
    fan_checks = 0
    for lam in VAR_LAMBDAS:
        for x in (F(i, 8) for i in range(-8, 9)):
            y = 1+lam*x
            log_lower = log_interval(y)[0] if y >= 1 else -log_interval(1/y)[1]
            assert lam*x-psi(lam)*x*x <= log_lower
            fan_checks += 1
    for x in (F(1), F(2), F(3), F(100), F(10000), F(2**40+11, 3)):
        a, b = log_interval(x)
        assert a <= b and b-a < F(1, 10**40)
        assert abs(float(a)-math.log(float(x))) < 1e-12
    return dict(payoff_resource_pairs=len(pairs), rational_mgf_checks=len(pairs)*len(LAMBDAS),
                missing_assignment_checks=missing_checks, empirical_moment_checks=fan_checks)


def exact_optional_error(nmax=512, alpha=F(1, 40)):
    # Every complete episode has reward 1 under either program. g is a fair
    # +/-1 walk, the potential-return improvement is identically zero.
    # Count all 2^n arm histories without sampling.
    alive = {0: 1}
    stopped = F(0)
    first = None
    for n in range(1, nmax+1):
        new = {}
        for score, count in alive.items():
            new[score-1] = new.get(score-1, 0)+count
            new[score+1] = new.get(score+1, 0)+count
        boundary = min(radius(n, F(1), alpha),
                       min(a*n+b for a, b in variance_parameters(F(1), alpha)))
        rejected = [score for score in new if score > boundary]
        if rejected and first is None:
            first = n
        stopped += F(sum(new.pop(score) for score in rejected), 2**n)
        alive = new
        assert stopped+F(sum(alive.values()), 2**n) == 1
        assert stopped <= alpha
    return dict(n=nmax, alpha=alpha, first_possible=first, error=stopped)


def fixture():
    costs = Costs(("steps", "queries"), (4, 2), (F(1, 100), F(1, 20)), F(1, 50))
    fields = [digest([name]) for name in ("parent", "child", "parent state", "child state", "engine", "environment")]
    return Manifest(*fields, costs, "external-task", 1)


def result(ticket, r=F(1, 2), usage=(3, 1)):
    return Receipt(ticket.sha, ticket.program, ticket.initial_state, r, usage,
                   digest(["trajectory", ticket.sha]), digest(["final state", ticket.sha]))


def binding_checks():
    m = fixture()
    b = Book(m)
    tickets = [b.issue(str(i), i % 2)[0] for i in range(8)]
    assert b.issue("0", 0) == (tickets[0], False)
    for wrong in (lambda: b.issue("0", 1), lambda: b.issue("x", True), lambda: b.issue("", 0)):
        before = copy.deepcopy(b.__dict__)
        require_failure(wrong)
        assert b.__dict__ == before
    event = result(tickets[3])
    invalid = [replace(event, ticket=digest("not issued")), replace(event, program=m.parent),
               replace(event, initial_state=m.parent_state), replace(event, reward=F(2)),
               replace(event, usage=(5, 1)), replace(event, usage=(1, 3)),
               replace(event, usage=(1,)), replace(event, trace=""),
               replace(event, final_state="1"), replace(event, reward=0.2)]
    for bad in invalid:
        before = copy.deepcopy(b.__dict__)
        require_failure(lambda: b.receive(bad))
        assert b.__dict__ == before
    assert b.receive(event)
    before = copy.deepcopy(b.__dict__)
    assert not b.receive(event)
    assert b.__dict__ == before
    require_failure(lambda: b.receive(replace(event, reward=F(3, 4))))
    assert b.__dict__ == before
    # Known returns always replace the same pessimistic dispatch position.
    old = b.report()["sum_lower"]
    for i in (7, 0, 5, 1, 6, 4):
        assert b.receive(result(tickets[i], F(i % 3, 2)))
        assert b.report()["sum_lower"] >= old
        old = b.report()["sum_lower"]
    assert b.report()["missing"] == 1
    b.close()
    require_failure(lambda: b.issue("new-after-close", 1))
    assert b.receive(result(tickets[2]))  # Late truth changes evidence only.
    assert b.report()["missing"] == 0
    return dict(rejected_without_mutation=len(invalid)+4, unique_results=len(b.receipts),
                duplicate_idempotent=True, late_after_close=True)


def lineage_checks():
    root = dict(schema=1, engine="same interpreter", environment="same environment",
                rng_rule="same private stream convention", resource_rule="task-local caps",
                tasks={"old":dict(rule="unchanged", weights=[1]), "new":dict(rule="old update", weights=[0])})
    lin = Lineage(root, ("old",))
    child = copy.deepcopy(root)
    child["tasks"]["new"] = dict(rule="new update", weights=[1])
    costs = Costs(("steps",), (1,), (F(0),))
    first = lin.propose(child, "new", costs)
    other = lin.propose(child, "new", costs)
    assert first.manifest.alpha == F(1, 40) and other.manifest.alpha == F(1, 120)
    require_failure(lambda: lin.apply(first))
    # Deterministic favorable extreme g=+1 for either assigned arm.
    # This supplies real evidence that is sufficient for the gate.
    for book in (first, other):
        for i in range(128):
            t, _ = book.issue("holdout-"+str(i), i % 2)
            r = F(t.arm)
            book.receive(Receipt(t.sha, t.program, t.initial_state, r, (1,),
                                 digest([i, "trace"]), digest([i, "state"])))
        assert book.report()["mean_lower"] > 0
    accepted = lin.apply(first)
    assert accepted == digest(child)
    require_failure(lambda: lin.apply(first))
    require_failure(lambda: lin.apply(other))
    child["tasks"]["new"]["weights"][0] = 999
    assert digest(lin.current) == accepted
    broken = copy.deepcopy(lin.current)
    broken["tasks"]["old"]["weights"][0] += 1
    serial_before = lin.serial
    require_failure(lambda: lin.propose(broken, "new", costs))
    assert lin.serial == serial_before
    return dict(attempts=lin.serial, successful_updates=1, duplicate_and_stale_rejected=True,
                old_task_mutation_rejected=True, external_aliasing_absent=True)



def reservation_checks():
    checked = 0
    # All assignment/reward tables and all feedback permutations for 3 trials.
    # Both potential returns exist only inside this independent verifier.
    from itertools import permutations
    for coin in product((0, 1), repeat=3):
        for table in product(((F(0), F(0)), (F(0), F(1)), (F(1), F(0)), (F(1), F(1))), repeat=3):
            for order in permutations(range(3)):
                bank = Reserve(F(13, 4), F(0), F(1), F(1, 12))
                for i, arm in enumerate(coin):
                    assert bank.reserve(str(i))
                    assert bank.assign(str(i), arm)
                    # Actual causal loss is evaluated in the verifier only.
                    actual = sum(coin[j]*(table[j][1]-table[j][0]) for j in range(i+1))-F(i+1, 12)
                    assert bank.check() <= actual and actual >= -bank.budget
                for i in order:
                    bank.settle(str(i), table[i][coin[i]])
                    actual = sum(coin[j]*(table[j][1]-table[j][0]) for j in range(3))-F(3, 12)
                    assert bank.check() <= actual and actual >= -bank.budget
                checked += 1
    zero = Reserve(F(0), F(0), F(1))
    require_failure(lambda: zero.reserve("first"))
    bank = Reserve(F(1), F(0), F(1))
    bank.reserve("first")
    bank.assign("first", 1)
    require_failure(lambda: bank.reserve("second-before-receipt"))
    bank.settle("first", F(1))
    assert bank.free == 1  # At best it restores the original capital.
    assert not bank.settle("first", F(1))
    require_failure(lambda: bank.settle("first", F(0)))
    return dict(tables_assignments_orders=checked, zero_capital_cannot_explore=True,
                receipts_never_create_capital=True)

def run():
    return dict(estimator=estimator_checks(), optional=exact_optional_error(),
                binding=binding_checks(), lineage=lineage_checks(), reservations=reservation_checks(),
                counterexamples=examples())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run with assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    output = jsonable(run())
    path = HERE/"checks.json"
    if args.generate:
        path.write_text(json.dumps(output, sort_keys=True, indent=2)+"\n")
    assert json.loads(path.read_text()) == output
    print("credit checks passed", output["estimator"], output["optional"]["error"]["decimal"])
