"""Four new orders per local account. Only the synthetic respondent sees its hidden target."""
from dataclasses import asdict, dataclass, replace
from random import Random

from prefix import root
from ..student_slots import study as st

p, check, gen = st.panel, st.check, st.gen
d, env = p.d, p.env
KINDS = ("order", "variant", "name", "outside")


@dataclass(frozen=True)
class Request:
    form: d.l.Form
    kind: str
    token: str


def attach(form, oid):
    check(not any(k == "request.reference" for k, _ in form.slots))
    return replace(form, slots=(*form.slots, ("request.reference", oid)))


def draw(repo, db_type, seed, n, previous):
    dev = seed == gen.DEV and n == 8
    check(dev or (seed != gen.DEV and n == gen.N))
    check(dev or len({seed[:24], previous[0][:24], previous[1][:24], gen.DEV[:24]}) == 4)
    raw, cases, data, _ = st.draw(repo, db_type, seed, n, previous[0])
    rng = Random("four-orders-v1/"+seed)
    opaque = Random("independent-order-ids/"+seed)
    # Account, item and order no longer share a generated row number.
    ids = {oid: f"#Wsynth-{seed[:24]}-r{opaque.getrandbits(96):024x}" for oid in sorted(raw.orders)}
    check(len(set(ids.values())) == len(ids))
    users, orders, trials, directory = {}, {}, [], []
    for j in range(n):
        group = [cases[j + i*n] for i in range(4)]
        main = rng.choice(group)
        task = replace(main.task, order=ids[main.task.order])
        main = replace(main, task=task)
        account = raw.users[task.uid].model_copy(deep=True)
        instruments = {}
        listing = []
        for c in group:
            src = raw.users[c.task.uid]
            instruments.update(src.payment_methods)
            oid = ids[c.task.order]
            orders[oid] = raw.orders[c.task.order].model_copy(
                update={"user_id": task.uid, "order_id": oid}, deep=True)
            listing.append(oid)
        rng.shuffle(listing)
        check(len(instruments) == len(set(listing)) == 4)
        account.orders = listing
        account.payment_methods = instruments
        users[task.uid] = account
        trials.append(main)
        directory.append(task.uid)
    db = db_type(users=users, orders=orders, products=raw.products)
    check(len(db.users) == n and len(db.orders) == 4*n)
    ids = [line.item_id for entry in db.orders.values() for line in entry.items]
    check(len(ids) == len(set(ids)))
    if not dev:
        for key in previous:
            old = "synth-" + key[:24]
            check(all(old not in u and old not in user.email for u, user in db.users.items()))
            check(not any(old in o for o in db.orders))
    packets, duplicates = [], 0
    for i, case in enumerate(trials):
        task = case.task
        other = directory[(i+1) % len(directory)]
        original = d.form(db, task, other, "normal")
        fields = tuple((k,v) for k,v in original.slots if k != "request.reference")
        visible = replace(original, slots=fields)
        item = rng.choice(db.orders[task.order].items)
        tokens = (task.order, item.item_id, item.name, db.users[other].orders[0])
        packets.append({name: Request(visible, "order" if name == "outside" else name, value) for name, value in zip(KINDS, tokens, strict=True)})
        matches = [oid for oid in db.users[task.uid].orders if any(x.name == item.name for x in db.orders[oid].items)]
        check(task.order in matches and tokens[-1] not in db.users[task.uid].orders)
        duplicates += int(len(matches) > 1)
    summary = dict(accounts=n, orders=4*n, variants=len(ids), prior_identifiers_excluded=not dev,
                   archive_checks=data["excluded_files"], duplicate_names=duplicates,
                   database=root(db.model_dump()), requests=root([[asdict(v) for v in g.values()] for g in packets]),
                   trials=root([asdict(c) for c in trials]),
                   cue_groups=[sum(c.group == j for c in trials) for j in range(4)])
    return db, trials, packets, summary
