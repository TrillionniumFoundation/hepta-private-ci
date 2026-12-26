"""Deterministic new synthetic accounts. No sampling from old test or training instances."""
from collections import Counter
from dataclasses import asdict, dataclass
from random import Random

from prefix import PINS, root
from student import features as feat, retail as env
from ..student_dialogue.control import GOALS, check

GROUPS = ("half", "mostly_denied", "mostly_aligned", "no_cue")
SEEN = (
    ("check its status", "track the parcel", "track the shipment"),
    ("cancel it", "void this purchase", "cancel the transaction"),
    ("revise its address", "replace the destination", "amend the shipping address"),
    ("return these goods", "send everything back", "return the lot"),
)
HIDDEN = (
    ("Tell me how far the shipment got.", "Has the parcel left the warehouse?"),
    ("Scrap the purchase outright.", "Call off the entire purchase."),
    ("Reroute it to my new location.", "Redirect the shipment to a different place."),
    ("Arrange a full merchandise handback.", "Organize pickup of all the goods for a refund."),
)
OPEN = ("For this order,", "About that package,", "For the parcel,", "For my recent purchase,")
REQUEST = ("please", "I need you to", "I want you to", "kindly")
DENY = ("please don't", "do not", "I don't want you to", "never")
STATES = ("pending", "delivered", "processed", "cancelled")
RATES = (8, 1, 15, 0)
DEV = "00" * 32
N = 512


@dataclass(frozen=True)
class Case:
    task: env.Task
    group: int
    cue: int


def wording(rng, group):
    if group == 3:
        cue, goal = -1, rng.randrange(4)
        text = rng.choice(HIDDEN[goal])
    else:
        cue = rng.randrange(4)
        hit = rng.randrange(16) < RATES[group]
        goal = cue if hit else (cue + rng.randrange(1, 4)) % 4
        parts = [rng.choice(OPEN), rng.choice(REQUEST if hit else DENY), rng.choice(SEEN[cue]) + "."]
        if not hit:
            parts.append(rng.choice(HIDDEN[goal]))
        text = " ".join(parts)
    check(feat.cues(text) == [int(j == cue) for j in range(4)])
    return cue, GOALS[goal], text


def item(rng, key):
    price = rng.randrange(100, 20000) / 100
    options = dict(color=rng.choice(("tan", "red", "blue")), size=rng.choice(("S", "M", "L")))
    iid, pid = "variant-" + key, "product-" + key
    name = rng.choice(("Sweater", "Joggers", "Shirt", "Jacket"))
    variant = dict(item_id=iid, options=options, available=True, price=price)
    goods = dict(product_id=pid, name=name, variants={iid: variant})
    line = dict(product_id=pid, name=name, item_id=iid, price=price, options=options)
    return goods, line


def address(rng, block):
    return dict(address1=f"{rng.randrange(1, 9999)} Test {block}", address2="",
                city="Example Town", state="Test", country="Example", zip=f"{rng.randrange(10**5):05d}")


def collision_check(repo, anchor):
    # Every generated account, email and order contains this literal substring.
    # Its absence from all old inputs excludes all exact identifier matches.
    files = {repo/"data/tau2/results/final"/name: digest for name, digest in PINS.items()}
    db = "data/tau2/domains/retail/db.json"
    files[repo/db] = env.SOURCE[db]
    check(len(files) == 7)
    for path, digest in files.items():
        check(anchor.encode() not in env.pinned(path, digest).lower())
    return len(files)


def generate(repo, db_type, seed, n):
    check(len(seed) == 64 and all(c in "0123456789abcdef" for c in seed))
    check((n == N and seed != DEV) or (0 < n <= 32 and seed == DEV))
    rng = Random(int(seed, 16))
    anchor = "synth-" + seed[:24]
    excluded = collision_check(repo, anchor)
    users, orders, products, cases = {}, {}, {}, []
    inventory = Counter()
    for idx in range(4*n):
        group = idx // n
        key = f"{anchor}-{idx:04d}"
        uid, oid = "user-" + key, "#W" + key
        cue, goal, text = wording(rng, group)
        identity, consent = rng.choice((env.EMAIL, env.ZIP)), bool(rng.randrange(2))
        status = rng.choice(("pending",)*4 + ("delivered",)*3 + ("processed",)*2 + ("cancelled",))
        location, target = address(rng, "Court"), address(rng, "Bay")
        reason = rng.choice(("no longer needed", "ordered by mistake"))
        method = rng.choice(("gift_card", "paypal"))
        pid = method + "_" + key
        instrument = dict(id=pid, source=method)
        if method == "gift_card":
            instrument["balance"] = rng.randrange(10000) / 100
        users[uid] = dict(user_id=uid, name=dict(first_name=f"Demo{idx}", last_name="Example"),
                          address=location, email=key + "@example.invalid",
                          orders=[oid], payment_methods={pid: instrument})
        lines = []
        for j in range(rng.randrange(1, 4)):
            goods, line = item(rng, key + f"-{j}")
            products[goods["product_id"]] = goods
            lines.append(line)
        amount = round(sum(x["price"] for x in lines), 2)
        paid = dict(transaction_type="payment", payment_method_id=pid, amount=amount)
        history, sent = [paid], []
        if status == "cancelled":
            history.append(dict(paid, transaction_type="refund"))
        if status == "delivered":
            sent.append(dict(tracking_id=["track-" + key], item_ids=[x["item_id"] for x in lines]))
        orders[oid] = dict(order_id=oid, user_id=uid, address=location, items=lines,
                           status=status, fulfillments=sent, payment_history=history,
                           cancel_reason=reason if status == "cancelled" else None)
        task = env.Task(uid, oid, identity, goal, consent, text, reason, tuple(sorted(target.items())))
        cases.append(Case(task, group, cue))
        inventory.update((status, method, f"items_{len(lines)}", f"consent_{int(consent)}",
                          f"lookup_{identity}", f"goal_{goal}"))
    db = db_type.model_validate(dict(users=users, orders=orders, products=products))
    check(len(users) == len(orders) == len(cases) == 4*n)
    check(all(anchor in x and anchor in u.email and anchor in u.orders[0] for x, u in db.users.items()))
    groups = {}
    for j, name in enumerate(GROUPS):
        subset = [c for c in cases if c.group == j]
        groups[name] = dict(count=len(subset), aligned=sum(c.cue == GOALS.index(c.task.goal) for c in subset))
    return db, cases, dict(accounts=4*n, products=len(products), inventory=dict(inventory),
                           cases=root([asdict(case) for case in cases]), database=root(db.model_dump()),
                           excluded_files=excluded, groups=groups)
