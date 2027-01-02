"""Deterministic full-ledger scenarios for the unchanged Rust owner oracle."""
import itertools
import random

from fleet_lease_codec import U64

DIGEST = "a" * 64


def host(**changes):
    value = dict(host_id="host", failure_domain_id="zone", generation=1,
                 observed_at_ms=0, valid_until_ms=100, capacity=(100, 100, 100))
    value.update(changes)
    return value


def grant(**changes):
    value = dict(allocation_id="allocation", request_id="request", principal_id="principal",
                 host_id="host", failure_domain_id="zone", host_generation=1,
                 authority_epoch=1, lease_generation=1, expires_at_ms=20,
                 resources=(3, 5, 7), semantic_digest=DIGEST, revoked=False)
    value.update(changes)
    return value


def renew(now=5, allocation="allocation", generation=1, epoch=1, digest=DIGEST, expires=30):
    return (5, now, allocation, generation, epoch, digest, expires)


def cases():
    rows = []

    def add(label, commands, hosts=None, grants=None, raw=True, **metadata):
        rows.append(dict(label=label, category=label.split("/", 1)[0], commands=commands,
                         hosts={} if hosts is None else hosts,
                         grants={} if grants is None else grants,
                         raw_eligible=raw, **metadata))

    boundaries = (0, 1, 2, (1 << 32) - 1, 1 << 32, (1 << 63) - 1,
                  1 << 63, U64 - 1, U64)
    for axis in range(3):
        for left, right in itertools.product(boundaries, repeat=2):
            a, b = [0, 0, 0], [0, 0, 0]
            a[axis], b[axis] = left, right
            add(f"resources/axis-{axis}-{left}-{right}", [(1, a, b), (2, a, b)])
    rng = random.Random(0x464C4545544C4541)
    for index in range(256):
        left = tuple(rng.getrandbits(64) for _ in range(3))
        right = tuple(rng.getrandbits(64) for _ in range(3))
        add(f"resources/full-width-{index}", [(1, left, right), (2, left, right)])

    invalid_ids = ("", "a" * 129, "A" * 4096, "bad/identity", "é", "x\x00y", "a" * 127 + "é")
    for field in ("host_id", "failure_domain_id"):
        for index, value in enumerate(invalid_ids):
            add(f"host/invalid-{field}-{index}", [(3, host(**{field: value}))])
    for value in ("a" * 128, "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._:-"):
        add(f"host/identity-{len(value)}", [(3, host(host_id=value))])
    for generation, observed, until, capacity in [
            (0, 0, 100, (1, 1, 1)), (1, 0, 0, (1, 1, 1)),
            (1, 100, 99, (1, 1, 1)), (1, 0, 100, (0, 0, 0)),
            (U64, U64 - 1, U64, (U64, U64, U64))]:
        add(f"host/shape-{generation}-{observed}-{until}-{capacity}", [
            (3, host(generation=generation, observed_at_ms=observed,
                     valid_until_ms=until, capacity=capacity))])
    add("host/first-identity", [(3, host(host_id="", failure_domain_id="", generation=0))])
    add("host/first-capacity", [(3, host(generation=0))], hosts={"host": host(generation=2)})
    for observed in (host(), host(generation=2), host(generation=3),
                     host(generation=2, valid_until_ms=101)):
        add(f"host/current-{observed}", [(3, observed)], hosts={"host": host(generation=2)})
    full_hosts = {f"host-{i:03d}": host(host_id=f"host-{i:03d}") for i in range(256)}
    add("host/full-count", [(3, host())], hosts=full_hosts)
    add("host/full-replace", [(3, host(host_id="host-000", generation=2))], hosts=full_hosts)
    for axis in range(3):
        capacity = tuple(int(index == axis) for index in range(3))
        add(f"host/one-nonzero-axis-{axis}", [(3, host(capacity=capacity))])

    spacious = {"host": host(capacity=(U64, U64, U64))}
    identity_fields = ("allocation_id", "request_id", "principal_id", "host_id", "failure_domain_id")
    for field in identity_fields:
        for index, value in enumerate(invalid_ids):
            add(f"issue/identity-{field}-{index}", [(4, 1, grant(**{field: value}))], hosts=spacious)
        proposed = grant(**{field: "x" * 128})
        observed = host(host_id=proposed["host_id"], failure_domain_id=proposed["failure_domain_id"],
                        capacity=(U64, U64, U64))
        add(f"issue/max-valid-identity-{field}", [(4, 1, proposed)],
            hosts={observed["host_id"]: observed})
    bad_digests = ("", "0" * 64, "A" * 64, "g" * 64, "a" * 63, "a" * 65, "é" * 32)
    for index, value in enumerate(bad_digests):
        add(f"issue/digest-{index}", [(4, 1, grant(semantic_digest=value))], hosts=spacious)
    for field in ("host_generation", "authority_epoch", "lease_generation"):
        add(f"issue/zero-{field}", [(4, 1, grant(**{field: 0}))], hosts=spacious)
    add("issue/zero-resources", [(4, 1, grant(resources=(0, 0, 0)))], hosts=spacious)
    for axis in range(3):
        resources = tuple(U64 if index == axis else 0 for index in range(3))
        add(f"issue/one-nonzero-axis-{axis}", [(4, 1, grant(resources=resources))], hosts=spacious)
    add("issue/priority-identity", [(4, U64, grant(allocation_id="", semantic_digest="", host_generation=0))])
    add("issue/priority-digest", [(4, U64, grant(semantic_digest="", host_generation=0))])
    add("issue/missing-host", [(4, 1, grant())])
    for now in (0, 4, 5, 99, 100, U64):
        add(f"issue/clock-{now}", [(4, now, grant(expires_at_ms=100))],
            hosts={"host": host(observed_at_ms=5)})
    add("issue/host-generation", [(4, 1, grant(host_generation=2))], hosts=spacious)
    add("issue/failure-domain", [(4, 1, grant(failure_domain_id="other"))], hosts=spacious)
    for expiry in (0, 1, 2, 100, 101, U64):
        add(f"issue/expiry-{expiry}", [(4, 1, grant(expires_at_ms=expiry))], hosts=spacious)
    for revoked, proposed in itertools.product((False, True), repeat=2):
        add(f"issue/replay-revoked-{revoked}-{proposed}", [(4, 1, grant(revoked=proposed))],
            hosts=spacious, grants={"allocation": grant(revoked=revoked)})
    for field, value in [("request_id", "other"), ("principal_id", "other"),
                         ("authority_epoch", 2), ("lease_generation", 2),
                         ("expires_at_ms", 30), ("resources", (1, 2, 3)),
                         ("semantic_digest", "b" * 64)]:
        add(f"issue/conflict-{field}", [(4, 1, grant(**{field: value}))],
            hosts=spacious, grants={"allocation": grant()})
    add("issue/clears-proposed-revocation", [(4, 1, grant(revoked=True))], hosts=spacious)
    add("issue/max-words", [(4, U64 - 2, grant(host_generation=U64, authority_epoch=U64,
            lease_generation=U64, expires_at_ms=U64, resources=(U64, U64, U64)))],
        hosts={"host": host(generation=U64, valid_until_ms=U64, capacity=(U64, U64, U64))})

    full_grants = {f"allocation-{i:05d}": grant(allocation_id=f"allocation-{i:05d}",
                   resources=(1, 1, 1), revoked=bool(i % 2), expires_at_ms=1 if i % 3 else 20)
                   for i in range(16_384)}
    add("issue/full-grant-count-including-expired-and-revoked", [(4, 5, grant())],
        hosts=spacious, grants=full_grants)
    for axis in range(3):
        capacity = [100, 100, 100]
        capacity[axis] = 1
        add(f"capacity/issue-axis-{axis}", [(4, 1, grant(resources=(2, 2, 2)))],
            hosts={"host": host(capacity=capacity)}, raw=False)

    add("sequence/issue-renew-revoke-replay", [
        (3, host()), (4, 1, grant(revoked=True)), renew(expires=20),
        renew(now=6, expires=30), renew(now=7, generation=2, expires=None),
        renew(now=8, generation=3, expires=None),
        (4, 8, grant(lease_generation=3, expires_at_ms=30)),
        renew(now=9, generation=1), renew(now=9, generation=3, epoch=2),
        renew(now=9, generation=3), (6, "host", 9)])
    for value in invalid_ids:
        add(f"renew/invalid-identity-{value!r}", [renew(allocation=value)], hosts=spacious)
    for value in bad_digests:
        add(f"renew/invalid-digest-{value!r}", [renew(digest=value)], hosts=spacious)
    add("renew/missing-allocation", [renew()], hosts=spacious)
    for command in [renew(generation=2), renew(epoch=2), renew(digest="b" * 64),
                    renew(generation=2, epoch=2, digest="b" * 64)]:
        add(f"renew/fence-{command}", [command], hosts=spacious, grants={"allocation": grant()})
    for revoked, expires in itertools.product((False, True), (None, 20, 30)):
        add(f"renew/no-host-{revoked}-{expires}", [renew(expires=expires)],
            grants={"allocation": grant(revoked=revoked)})
    for now, expiry in itertools.product((0, 19, 20, 21, 99, 100, U64), (0, 20, 30, 100, U64)):
        add(f"renew/time-{now}-{expiry}", [renew(now=now, expires=expiry)],
            hosts=spacious, grants={"allocation": grant()})
    add("renew/no-lower-observed-at-check", [renew(now=1)],
        hosts={"host": host(observed_at_ms=10)}, grants={"allocation": grant()})
    add("renew/no-failure-domain-check", [renew(now=1)],
        hosts={"host": host(failure_domain_id="changed")}, grants={"allocation": grant()})
    add("renew/stale-host-generation", [renew()],
        hosts={"host": host(generation=2)}, grants={"allocation": grant()})
    add("renew/max-words", [renew(now=U64 - 2, generation=U64 - 1, epoch=U64, expires=U64)],
        hosts={"host": host(generation=U64, valid_until_ms=U64, capacity=(U64, U64, U64))},
        grants={"allocation": grant(host_generation=U64, lease_generation=U64 - 1,
                 authority_epoch=U64, expires_at_ms=U64 - 1, resources=(U64, U64, U64))})
    for revoked, expiry in itertools.product((False, True), (None, 20, 30)):
        add(f"renew/generation-max-{revoked}-{expiry}", [renew(generation=U64, expires=expiry)],
            hosts=spacious, grants={"allocation": grant(lease_generation=U64, revoked=revoked)})
    for axis, now in itertools.product(range(3), (19, 20, 21)):
        used = [0, 0, 0]
        used[axis] = 100
        add(f"capacity/renew-axis-{axis}-at-{now}", [renew(now=now, expires=40)],
            hosts={"host": host()}, grants={"allocation": grant(),
                "busy": grant(allocation_id="busy", expires_at_ms=90, resources=tuple(used))}, raw=False)
        used[axis] = U64
        add(f"overflow/renew-axis-{axis}-at-{now}", [renew(now=now, expires=40)],
            hosts=spacious, grants={"allocation": grant(),
                "busy": grant(allocation_id="busy", expires_at_ms=90, resources=tuple(used))}, raw=False)

    for size in (0, 1, 255, 256, 257, 511, 512, 513, 16_384):
        values = {f"g-{index:05d}": grant(allocation_id=f"g-{index:05d}", resources=(1, 2, 3),
                   host_id="elsewhere" if index % 7 == 0 else "host",
                   revoked=index % 11 == 0, expires_at_ms=20 if index % 3 else 80)
                  for index in range(size)}
        add(f"fold/count-{size}", [(6, "host", 19), (6, "host", 20), (6, "host", U64)],
            grants=values, raw=size <= 256)
    for axis, index in itertools.product(range(3), (0, 254, 255, 256, 511)):
        values = {f"g-{i:05d}": grant(allocation_id=f"g-{i:05d}", resources=(0, 0, 0))
                  for i in range(index + 2)}
        big, one = [0, 0, 0], [0, 0, 0]
        big[axis], one[axis] = U64, 1
        values[f"g-{index:05d}"]["resources"] = big
        values[f"g-{index + 1:05d}"]["resources"] = one
        add(f"overflow/fold-axis-{axis}-row-{index}", [(6, "host", 1)], grants=values,
            raw=len(values) <= 256)
    for incoming in ((0, 0, 0), (U64, 0, 0), (0, U64, 0), (0, 0, U64), (11, 13, 17)):
        values = {"": grant(allocation_id="incoming", resources=incoming),
                  "kept": grant(allocation_id="kept", resources=(1, 2, 3)),
                  "expired": grant(allocation_id="expired", expires_at_ms=1, resources=(U64, U64, U64)),
                  "revoked": grant(allocation_id="revoked", revoked=True, resources=(U64, U64, U64)),
                  "elsewhere": grant(allocation_id="elsewhere", host_id="other", resources=(U64, U64, U64))}
        add(f"fold/incoming-{incoming}", [(6, "host", 1)], grants=values, fold_incoming=incoming)

    for index in range(256):
        values = {}
        for item in range(rng.randrange(8)):
            name = f"g-{item:03d}"
            values[name] = grant(allocation_id=name, expires_at_ms=rng.choice((1, 20, 90)),
                revoked=bool(rng.getrandbits(1)), resources=tuple(rng.choice((0, 1, 7, U64)) for _ in range(3)))
        values["allocation"] = grant(lease_generation=rng.choice((1, 2, U64)),
                                     revoked=bool(rng.getrandbits(1)))
        current = values["allocation"]
        now = rng.choice((0, 1, 19, 20, 21, 99, U64))
        add(f"mixed/sequence-{index}", [(6, "host", now),
            renew(now=now, generation=current["lease_generation"], expires=rng.choice((None, 20, 40, 100))),
            (4, now, grant(allocation_id="new", resources=tuple(rng.choice((1, 7, U64)) for _ in range(3)))),
            (6, "host", now)], hosts=spacious, grants=values, raw=False)
    assert len({row["label"] for row in rows}) == len(rows)
    return rows
