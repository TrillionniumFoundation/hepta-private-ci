"""Whole-object input corpus, without Python expected arithmetic or digests."""
import copy

H = 134_217_728
U64_MAX = (1 << 64) - 1
VALUES = (-H, -H + 1, -17, -1, 0, 1, 17, H - 1, H)
TAUS = (1, 2, 65_537, 1 << 36, 86_399_999_999, 86_400_000_000)
ZERO = bytes(32)


def digest(tag):
    return bytes((tag * 17 + index * 29) & 255 for index in range(32))


def configuration(width=9, tau=10, generation=1):
    return {"model": digest(1), "normalization": digest(2),
            "generation": generation, "width": width, "tau": tau}


def input_tick(width=9, sequence=1, time=1):
    return {
        "scope": digest(3), "objective": digest(4), "ndu": digest(5),
        "body": digest(6), "input": digest(7), "sequence": sequence, "time": time,
        "drive": [VALUES[i % len(VALUES)] for i in range(width)],
        "prediction": [-VALUES[i % len(VALUES)] for i in range(width)],
    }


def seeded(config, *, dt=1, old=0, prior_time=0, sequence=1):
    width = config["width"]
    prior = {
        "config": ZERO, "scope": digest(3), "objective": digest(4),
        "body": digest(6), "predecessor": digest(8), "input": digest(9),
        "sequence": sequence, "time": prior_time,
        "trace": [old] * width, "digest": ZERO,
    }
    return {"config": config, "seed_flags": 3, "prior": prior,
            "ticks": [input_tick(width, sequence + 1, prior_time + dt)]}


def first(config, *, time=1):
    return {"config": config, "seed_flags": 0, "prior": None,
            "ticks": [input_tick(config["width"], time=time)]}


def with_label(value, family, label):
    value["family"] = family
    value["label"] = label
    return value


def cases():
    out = []

    def add(value, family, label):
        out.append(with_label(value, family, label))

    # Every accepted width, both lineage forms, and the largest real Generation.
    for width in range(1, 257):
        tau = TAUS[(width - 1) % len(TAUS)]
        add(first(configuration(width, tau, U64_MAX), time=U64_MAX),
            "all-widths-first", str(width))
        value = seeded(configuration(width, tau), dt=U64_MAX, old=VALUES[width % 9])
        value["prior"]["trace"] = [VALUES[(i + width) % 9] for i in range(width)]
        add(value, "all-widths-full-clock", str(width))

    # Preserve all 432 numeric input combinations from the existing regression,
    # including its actual two transitions. Original source tests stay untouched.
    for tau in TAUS:
        limit = U64_MAX - tau
        intervals = (1, 2, tau, tau + 1, limit - 1, limit,
                     min(limit + 1, U64_MAX - 1), U64_MAX - 1)
        for dt in intervals:
            for old in VALUES:
                value = first(configuration(9, tau))
                value["ticks"][0]["drive"] = [old] * 9
                value["ticks"][0]["prediction"] = [0] * 9
                second = input_tick(9, 2, 1 + dt)
                second["prediction"] = [0] * 9
                value["ticks"].append(second)
                add(value, "original-432-two-transition-numeric-inputs", f"{tau}/{dt}/{old}")

    # A valid private checkpoint at time zero exercises dt==u64::MAX in the
    # original owner, without narrowing it to the publicly created first tick.
    for tau in TAUS:
        intervals = (1, 2, 3, tau, tau + 1, 1 << 32, 1 << 63,
                     U64_MAX - tau - 1, U64_MAX - tau,
                     U64_MAX - tau + 1, U64_MAX - 1, U64_MAX)
        for dt in intervals:
            for old in VALUES:
                value = seeded(configuration(9, tau), dt=dt, old=old)
                add(value, "signed-full-clock-cross-limb", f"{tau}/{dt}/{old}")

    # Actual signs, carries and cancellation over the full input bit domains.
    state = 0x914_54454D504F52

    def next_word():
        nonlocal state
        state = (state * 6364136223846793005 + 1442695040888963407) & U64_MAX
        return state

    for index in range(1024):
        width = 1 + index % 256
        tau = 1 + next_word() % 86_400_000_000
        dt = next_word() or U64_MAX
        generation = next_word() or 1
        value = seeded(configuration(width, tau, generation), dt=dt)
        value["prior"]["trace"] = [next_word() % (2 * H + 1) - H for _ in range(width)]
        value["ticks"][0]["drive"] = [next_word() % (2 * H + 1) - H for _ in range(width)]
        value["ticks"][0]["prediction"] = [next_word() % (2 * H + 1) - H for _ in range(width)]
        add(value, "deterministic-wide-inputs", str(index))

    # Chain only actual returned checkpoints; include rejected ticks followed by
    # a valid continuation to retain the failure-without-state-change contract.
    for chain in range(32):
        width = (1, 9, 64, 256)[chain % 4]
        value = first(configuration(width, TAUS[chain % 6]))
        value["ticks"] = []
        for index in range(1, 33):
            tick = input_tick(width, index, index * (chain + 1))
            tick["drive"] = [VALUES[(i + index + chain) % 9] for i in range(width)]
            if index > 1:
                rejected = copy.deepcopy(tick)
                rejected["ndu"] = ZERO
                value["ticks"].append(rejected)
            value["ticks"].append(tick)
        add(value, "returned-checkpoint-chain-with-rejections", str(chain))

    # Every byte of every caller digest enters a complete original object.
    for field in ("model", "normalization"):
        for index in range(32):
            value = first(configuration())
            raw = bytearray(value["config"][field]); raw[index] ^= 0x80
            value["config"][field] = bytes(raw)
            add(value, "config-digest-byte", f"{field}/{index}")
    for field in ("scope", "objective", "ndu", "body", "input"):
        for index in range(32):
            value = first(configuration())
            raw = bytearray(value["ticks"][0][field]); raw[index] ^= 0x80
            value["ticks"][0][field] = bytes(raw)
            add(value, "tick-digest-byte", f"{field}/{index}")
    for field in ("predecessor", "input"):
        for index in range(32):
            value = seeded(configuration(), old=H)
            raw = bytearray(value["prior"][field]); raw[index] ^= 0x80
            value["prior"][field] = bytes(raw)
            add(value, "private-checkpoint-digest-byte", f"{field}/{index}")
        value = seeded(configuration())
        value["prior"][field] = ZERO
        add(value, "original-unrestricted-prior-digest", field)

    for generation in (1, 2, (1 << 63) - 1, 1 << 63, U64_MAX):
        add(seeded(configuration(9, 1, generation), dt=U64_MAX),
            "generation-domain", str(generation))
    for sequence in (0, 1, U64_MAX - 1):
        value = seeded(configuration(), sequence=sequence)
        add(value, "private-sequence-domain", str(sequence))
    value = seeded(configuration())
    value["prior"]["sequence"] = U64_MAX
    value["ticks"][0]["sequence"] = 0
    add(value, "sequence-overflow", "max-to-zero")

    invalid_configs = [
        ("model", ZERO), ("normalization", ZERO), ("width", 0),
        ("width", 257), ("width", U64_MAX), ("tau", 0),
        ("tau", 86_400_000_001), ("tau", U64_MAX),
    ]
    for field, bad in invalid_configs:
        value = first(configuration())
        value["config"][field] = bad
        add(value, "invalid-config", f"{field}/{bad}")
        value = copy.deepcopy(value)
        value["ticks"][0]["scope"] = ZERO
        value["ticks"][0]["ndu"] = ZERO
        value["ticks"][0]["time"] = 0
        value["ticks"][0]["drive"] = [-(1 << 63)]
        add(value, "config-first-error", f"{field}/{bad}")
        value = seeded(configuration())
        value["config"][field] = bad
        value["seed_flags"] = 2  # Never ask an invalid config to seed a digest.
        value["ticks"][0]["scope"] = ZERO
        add(value, "config-first-error-with-prior", f"{field}/{bad}")

    for field in ("scope", "objective", "body", "ndu", "input"):
        for prior in (False, True):
            value = seeded(configuration()) if prior else first(configuration())
            value["ticks"][0][field] = ZERO
            add(value, "zero-tick-digest", f"{field}/{prior}")
    for time in (0, 9, 10):
        value = seeded(configuration(), dt=1, prior_time=10)
        value["ticks"][0]["time"] = time
        add(value, "non-advancing-clock", str(time))
    value = first(configuration(), time=0)
    add(value, "zero-first-clock", "zero")
    for sequence in (0, 2, U64_MAX):
        value = first(configuration())
        value["ticks"][0]["sequence"] = sequence
        add(value, "invalid-first-sequence", str(sequence))
    for sequence in (0, 1, 3, U64_MAX):
        value = seeded(configuration())
        value["ticks"][0]["sequence"] = sequence
        add(value, "invalid-prior-sequence", str(sequence))

    for field in ("config", "scope", "objective", "body"):
        for index in range(32):
            value = seeded(configuration())
            if field == "config":
                value["seed_flags"] = 2
                value["prior"]["config"] = digest(40 + index)
            else:
                raw = bytearray(value["prior"][field]); raw[index] ^= 0x80
                value["prior"][field] = bytes(raw)
            add(value, "checkpoint-binding-reject", f"{field}/{index}")
    for index in range(32):
        value = seeded(configuration())
        value["seed_flags"] = 1  # Supply actual but deliberately unrelated digest.
        raw = bytearray(digest(41)); raw[index] ^= 0x80
        value["prior"]["digest"] = bytes(raw)
        add(value, "checkpoint-digest-reject", str(index))
    value = seeded(configuration())
    value["seed_flags"] = 7
    add(value, "authenticated-seed-then-corrupt", "first-byte")

    for length in (0, 1, 8, 10, 255, 256, 257, 1024):
        for field in ("drive", "prediction"):
            value = seeded(configuration())
            value["ticks"][0][field] = [0] * length
            add(value, "tick-vector-length", f"{field}/{length}")
        value = seeded(configuration())
        value["prior"]["trace"] = [0] * length
        add(value, "checkpoint-vector-length", str(length))
    for bad in (-(1 << 63), -H - 1, H + 1, (1 << 63) - 1):
        for field in ("drive", "prediction"):
            for index in (0, 4, 8):
                value = seeded(configuration())
                value["ticks"][0][field][index] = bad
                add(value, "tick-component-range", f"{field}/{index}/{bad}")
        value = seeded(configuration())
        value["prior"]["trace"][4] = bad
        add(value, "checkpoint-component-range", str(bad))
    # Preserve every earlier scenario and witness the missing signed-clock
    # boundary through the complete original Rust owner.
    value = seeded(configuration(256, TAUS[-1]), dt=(1 << 63) - 1)
    value["prior"]["trace"] = [VALUES[(i + 4) % len(VALUES)] for i in range(256)]
    add(value, "explicit-signed-clock-boundary", "u64-half-minus-one")
    return out
