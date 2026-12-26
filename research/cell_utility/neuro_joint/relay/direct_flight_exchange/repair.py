"""Reproduce the order-sensitive historical audit and run a separate corrected one."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import World, check, digest, encode, fingerprint, independent
from ..direct_flight_stream.state import DAYS, leg_mask, schedule
from ..direct_flight_stream.online import invoke
from .overlap import directed, mask, support
from .provider import rotate
from .run import HERE, run as original

FILES = ("source.json", "selection.json", "REPAIR.md", "first_pair.json", "repair.py", "test_repair.py")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def actual(leg, day):
    date = leg.date or day
    key = (date, leg.flight_number, leg.origin, leg.destination)
    sig = (leg_mask(leg, date), leg.scheduled_departure_time_est, leg.scheduled_arrival_time_est,
           leg.status, tuple(sorted(leg.prices.items())), tuple(sorted(leg.available_seats.items())))
    included = leg_mask(leg, day)
    check(included == (sig[0] if day == date else 0), "leg eligibility")
    return key, sig, included


def corrected(world, prior, reverse, clocks):
    tool = world.fresh()
    start = fingerprint(tool)
    raw, excluded, touched = {}, set(), set()
    historic, evaluated, service = {}, set(), {}
    calls = scans = cross_date = 0
    for day in DAYS:
        queries = [(q, 1, "train") for q in directed(prior[0], day)]
        queries.extend((q, a, "old") for q in directed(prior[1], day) for a in (0, 1))
        queries.extend((q, 0, "service") for q in directed(world.held, day))
        for q, arm, role in (reversed(queries) if reverse else queries):
            route = day, q.origin, q.dest
            check((route, arm) not in touched, "query counted twice")
            touched.add((route, arm))
            found, work = invoke(tool, q, arm, clocks)
            calls += 1
            scans += work
            usable = set()
            for row in found:
                for leg in (row if arm else (row,)):
                    key, sig, included = actual(leg, day)
                    raw.setdefault(key, set()).add(sig)
                    if key[0] != day:
                        excluded.add(key)
                        cross_date += 1
                    if included:
                        usable.add(key)
            if role == "train":
                historic[route] = usable
            elif role == "old":
                evaluated |= usable
            else:
                service[route] = usable
    conflicts = sum(len(v) != 1 for v in raw.values())
    check(not conflicts, "inconsistent intrinsic leg signatures")
    signatures = {k: next(iter(v)) for k, v in raw.items()}
    training = set().union(*historic.values())
    direct = set().union(*service.values())
    transfer = set().union(*(historic[k] for k in service))
    exposed = {}
    for name, seen in (("training_t", training), ("evaluation_dt", evaluated), ("either", training | evaluated)):
        exposed[name] = dict(unique_legs=len(seen), shared_direct=len(direct & seen),
                             shared_transfer=len(transfer & seen), direct_support=support(service, seen, signatures))
    total = checked = 0
    for day in DAYS:
        for q in schedule(world.held, day):
            success = bool(independent(world.records, q)[0])
            visible = mask(service[day, q.origin, q.dest], signatures)
            check(success == bool((visible >> q.profile) & 1), "raw inventory direct support")
            total += success
            checked += 1
    check(fingerprint(tool) == start and digest(world.records) == world.original
          and len(historic.keys() & service.keys()) == len(service), "state and raw overlap")
    return dict(exposure=exposed, calls=calls, scans=scans, raw_keys=len(touched),
                signature_conflicts=conflicts, old_training_t_keys=len(historic),
                old_evaluation_keys_per_action=2*len(prior[1])*len(DAYS), new_keys_per_action=len(service),
                old_direct_key_overlap=len(set(prior[1]) & set(world.held))*2*len(DAYS),
                old_transfer_key_overlap=len(historic.keys() & service.keys()),
                old_profile0_refresh_overlap=len(historic.keys() & service.keys()), new_objects=3*len(service),
                direct_legs=len(direct), transfer_legs=len(transfer),
                direct_nonempty=sum(bool(legs) for legs in service.values()), direct_profiles=total,
                independent_checks=checked, distinct_physical=len(raw), cross_date_records=cross_date,
                cross_date_physical=len(excluded))


def run(repo, order, clock):
    repair = lock()
    check(repair == json.loads((HERE/"repair_lock.json").read_bytes()), "repair lock")
    first = json.loads((HERE/"first_pair.json").read_bytes())
    t = tick()
    out = original(repo, "score", order, clock)
    clocks = json.loads(Path(clock).read_bytes())
    check(out["overlap"] == first["first_pair"][int(order)], "initial issue not reproduced")
    a = tick()
    world = World(repo)
    prior = rotate(world)
    audit = corrected(world, prior, bool(int(order)), clocks.setdefault("new_queries", {}))
    clocks["original_inclusive"] = clocks["total"]
    clocks["corrected"] = elapsed(a)
    clocks["total"] = elapsed(t)
    Path(clock).write_bytes(encode(clocks)+b"\n")
    return out | dict(repair=repair, overlap=audit, original_reproduced=True)


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
