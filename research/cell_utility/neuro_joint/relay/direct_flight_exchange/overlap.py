"""Post-selection leg exposure audit on the public, immutable simulator."""
from ..direct_flight.simulator import Request, check, digest, fingerprint
from ..direct_flight_stream.state import DAYS, leg_mask
from ..direct_flight_stream.online import invoke


def directed(pairs, day):
    return [Request(u, v, day, 0) for a, b in pairs for u, v in ((a, b), (b, a))]


def project(found, arm, day, signatures, conflicts):
    projected = set()
    for record in found:
        for leg in (record if arm else (record,)):
            key = (day, leg.flight_number, leg.origin, leg.destination)
            mask = leg_mask(leg, day)
            signature = (mask, leg.scheduled_departure_time_est, leg.scheduled_arrival_time_est,
                         leg.status, tuple(sorted(leg.prices.items())), tuple(sorted(leg.available_seats.items())))
            if signatures.setdefault(key, signature) != signature:
                conflicts.add(key)
            if mask:
                projected.add(key)
    return projected


def mask(legs, signatures):
    bits = 0
    for key in legs:
        bits |= signatures[key][0]
    return bits


def support(direct, visible, signatures):
    lookup = {}
    for leg in visible:
        day, _, u, v = leg
        lookup.setdefault((day, u, v), set()).add(leg)
    result = dict(any_seen=0, all_seen_nonempty=0, some_seen=0, missing_nonempty=0,
                  exposed_profiles=0, missing_profiles=0, mask_conflicts=0, unknown_leg_keys=0)
    for key, target in direct.items():
        seen = lookup.get(key, set())
        truth = mask(target, signatures)
        observed = mask(seen, signatures)
        result["any_seen"] += bool(seen)
        result["all_seen_nonempty"] += bool(target) and target <= seen
        result["some_seen"] += bool(seen & target) and bool(target-seen)
        result["missing_nonempty"] += bool(target) and not seen
        result["exposed_profiles"] += (truth & observed).bit_count()
        result["missing_profiles"] += (truth & ~observed).bit_count()
        result["mask_conflicts"] += bool(observed & ~truth)
        result["unknown_leg_keys"] += len(seen-target)
    return result


def audit(src, prior, reverse, clocks):
    train, held = prior
    tool = src.world.fresh()
    check(fingerprint(tool) == src.expected, "audit state")
    signatures, conflicts, responses = {}, set(), {}
    old_train, old_eval, new_transfer, new_direct = set(), set(), set(), {}
    old_routes, new_routes, touched = set(), set(), set()
    calls = scans = 0
    for day in DAYS:
        original = [(q, 1, "old_train") for q in directed(train, day)]
        original.extend((q, a, "old_eval") for q in directed(held, day) for a in (0, 1))
        original.extend((q, 0, "new_direct") for q in directed(src.world.held, day))
        for q, arm, tag in (reversed(original) if reverse else original):
            key = day, q.origin, q.dest
            raw = key, arm
            check(raw not in touched, "deduplicated raw key")
            touched.add(raw)
            result, cost = invoke(tool, q, arm, clocks)
            calls += 1
            scans += cost
            legs = project(result, arm, day, signatures, conflicts)
            if tag == "old_train":
                old_train |= legs
                responses[key] = legs
            elif tag == "old_eval":
                old_eval |= legs
                old_routes.add(key)
            else:
                new_direct[key] = legs
                new_routes.add(key)
    for key in new_routes:
        new_transfer |= responses[key]
    check(not (new_routes & old_routes) and new_routes <= responses.keys(), "key intersections")
    check(fingerprint(tool) == src.expected and digest(src.world.records) == src.world.original,
          "unchanged audit")
    all_direct = set().union(*new_direct.values())
    exposure = {}
    for name, seen in (("training_t", old_train), ("evaluation_dt", old_eval),
                       ("either", old_train | old_eval)):
        exposure[name] = dict(unique_legs=len(seen), shared_direct=len(all_direct & seen),
                              shared_transfer=len(new_transfer & seen),
                              direct_support=support(new_direct, seen, signatures))
    return dict(exposure=exposure, calls=calls, scans=scans, raw_keys=len(touched),
                signature_conflicts=len(conflicts), old_training_t_keys=len(responses),
                old_evaluation_keys_per_action=len(old_routes), new_keys_per_action=len(new_routes),
                old_direct_key_overlap=len(old_routes & new_routes),
                old_transfer_key_overlap=len(new_routes & responses.keys()),
                old_profile0_refresh_overlap=len(new_routes & responses.keys()), new_objects=3*len(new_routes),
                direct_legs=len(all_direct), transfer_legs=len(new_transfer),
                direct_nonempty=sum(bool(legs) for legs in new_direct.values()),
                direct_profiles=sum(mask(legs, signatures).bit_count() for legs in new_direct.values()))
