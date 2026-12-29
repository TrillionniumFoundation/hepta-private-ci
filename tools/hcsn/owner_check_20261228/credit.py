"""Reference arithmetic for existing Rust test vectors, with no identity issuance."""
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
import re


Q = 1 << 24
U64 = (1 << 64)-1


def require(ok, message):
    if not ok:
        raise ValueError(message)


def truncate(x, denominator):
    return (1 if x >= 0 else -1)*(abs(x)//denominator)


def even(x):
    whole, fraction = divmod(abs(x), Q)
    increment = fraction > Q//2 or (fraction == Q//2 and whole % 2)
    return (1 if x >= 0 else -1)*(whole+int(increment))


def decay(dt, tau):
    require(type(dt) is int and type(tau) is int and 0 <= dt <= U64 and 1 <= tau <= U64, "clock")
    if dt >= 32*tau:
        return 0
    scale = Q*Q
    z = dt*scale//tau
    steps = 0
    while z > scale//2:
        z = (z+1)//2
        steps += 1
    term = result = scale
    for i in range(1, 17):
        term = truncate(-term*z, scale*i)
        result += term
    for _ in range(steps):
        result = result*result//scale
    return even(result)


def number(s):
    if s in {"Q", "u64::MAX", "u64::MAX / 2"}:
        return {"Q": Q, "u64::MAX": U64, "u64::MAX / 2": U64//2}[s]
    return int(s.replace("_", ""))


def allocations(terminal, items, residual):
    """Check only the count, uniqueness and conservation parts of the Q32 fixture."""
    require(1 <= len(items) <= 256, "count")
    require(len({name for name, _ in items}) == len(items), "duplicate")
    require(sum(amount for _, amount in items)+residual == terminal, "conservation")


def check(source):
    base = source/"codex-rs"
    text = (base/"hepta-neuron/src/plasticity/real_time_credit_tests.rs").read_text()
    vector_body = text.split("let vectors = [", 1)[1].split("];", 1)[0]
    vectors = re.findall(r"\(([^,]+), ([^,]+), ([^)]+)\)", vector_body)
    require(len(vectors) == 11, "reference coverage")
    errors = []
    for row in vectors:
        dt, tau, expected = map(number, row)
        with localcontext() as ctx:
            ctx.prec = 90
            x = Decimal(dt)/Decimal(tau)
            truth = 0 if x >= 32 else int(((-x).exp()*Q).to_integral_value(rounding=ROUND_HALF_EVEN))
        require(expected == truth, "decimal mismatch")
        errors.append(abs(decay(dt, tau)-truth))
    require(max(errors) <= 1, "Q24 decay")
    # The frozen Rust fixture has one action at t=0, outcome at 100, availability at 200.
    eligible = [Q//2, -Q//2]
    signals = {"Routed": [Q, -Q//2], "Shuffled": [-Q//2, Q],
               "Scalar": [Q//4, Q//4], "NoEligibility": [0, 0]}
    traces = {}
    for name, signal in signals.items():
        ref = re.search(r"TemporalCreditArmV1::"+name+r", \[([^\]]+)\]", text)
        expected = [number(x.strip()) for x in ref[1].split(",")]
        traces[name] = [even(even(x*decay(200, 400))*z) for x, z in zip(eligible, signal, strict=True)]
        require(traces[name] == expected, "group routing")
    clipped = [min(x, Q//16) for x in traces["Routed"]]
    clipped = [truncate(x*(Q//16), sum(clipped)) for x in clipped]
    require(clipped == [Q//32, Q//32] and "[Q / 32, Q / 32]" in text, "clipping")
    # Group budgets or timing do not authenticate a reward.
    allocations(100, [("A", 60), ("B", 30)], 10)
    try:
        allocations(100, [("A", 60), ("B", 30)], 9)
    except ValueError as exc:
        require(str(exc) == "conservation", "wrong error")
    else:
        raise ValueError("invalid residual accepted")
    return dict(decay_vectors=len(errors), peak_q24_units=max(errors), reference_arms=traces,
                clipped=clipped, Q32_conservation_positive=1, Q32_conservation_negative=1,
                rust_executed=False, authenticated_outcomes=0, credit_batches_committed=0)
