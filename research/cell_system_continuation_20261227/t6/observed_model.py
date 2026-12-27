"""Explicit complete trajectory encoding and observed-count PRED models."""
from fractions import Fraction
import random

from interval_credit import Bounds, bernoulli_interval, signed_feedback_interval

HORIZON = 10
EPISODE_BYTES = HORIZON + 2
MAGIC = b"HEPTA6v1\n"
CONFIDENCE = {"worlds": 24, "sequences_per_world": 11, "maximum_episodes": 32768,
              "maximum_visits_per_sequence": 327680, "delta_numerator": 1,
              "delta_denominator": 20, "log_upper": 22}


def environment(seed):
    rng = random.Random(seed)
    transition = [[rng.randrange(128, 897) for _ in range(2)] for _ in range(2)]
    reward = []
    for _ in range(2):
        center = rng.randrange(384, 641)
        preference = rng.randrange(64, 257) * (1 if rng.getrandbits(1) else -1)
        reward.append([center - preference, center + preference])
    return {"seed": seed, "denominator": 1024, "transition_next0": transition,
            "reward_positive": reward, "terminal_positive": [rng.randrange(128, 897) for _ in range(2)],
            "initial0": rng.randrange(128, 897), "gamma_numerator": 3 if seed % 2 else -3, "gamma_denominator": 20}


def true_point_model(spec):
    denominator = spec["denominator"]
    reward = [[(2 * count / denominator - 1) / 5 for count in row] for row in spec["reward_positive"]]
    terminal = [(2 * count / denominator - 1) / 5 for count in spec["terminal_positive"]]
    p0 = [[count / denominator for count in row] for row in spec["transition_next0"]]
    mu0 = spec["initial0"] / denominator
    return {"transition": [[[p, 1 - p] for p in row] for row in p0], "reward": reward,
            "terminal": terminal, "initial": [mu0, 1 - mu0], "beta": 0.6,
            "gamma": spec["gamma_numerator"] / spec["gamma_denominator"]}


class Counts:
    def __init__(self):
        self.episodes = 0
        self.initial0 = 0
        self.visits = [[0, 0], [0, 0]]
        self.next0 = [[0, 0], [0, 0]]
        self.reward_positive = [[0, 0], [0, 0]]
        self.terminal_visits = [0, 0]
        self.terminal_positive = [0, 0]

    def observe(self, data):
        if len(data) != EPISODE_BYTES or data[0] > 1 or data[-1] > 1 or any(v > 7 for v in data[1:-1]):
            raise ValueError("Malformed complete trajectory")
        state = data[0]
        self.initial0 += state == 0
        for symbol in data[1:-1]:
            action, next_state, positive = symbol & 1, (symbol >> 1) & 1, (symbol >> 2) & 1
            self.visits[state][action] += 1
            self.next0[state][action] += next_state == 0
            self.reward_positive[state][action] += positive
            state = next_state
        self.terminal_visits[state] += 1
        self.terminal_positive[state] += data[-1]
        self.episodes += 1

    def snapshot(self):
        return {"episodes": self.episodes, "initial0": self.initial0,
                "visits": [r[:] for r in self.visits], "next0": [r[:] for r in self.next0],
                "reward_positive": [r[:] for r in self.reward_positive],
                "terminal_visits": self.terminal_visits[:], "terminal_positive": self.terminal_positive[:]}


def sample_episode(spec, rng):
    denominator = spec["denominator"]
    state = 0 if rng.randrange(denominator) < spec["initial0"] else 1
    data = bytearray([state])
    for _ in range(HORIZON):
        action = rng.getrandbits(1)  # Actual frozen behavior propensity is exactly 1/2.
        next_state = 0 if rng.randrange(denominator) < spec["transition_next0"][state][action] else 1
        positive = int(rng.randrange(denominator) < spec["reward_positive"][state][action])
        data.append(action | (next_state << 1) | (positive << 2))
        state = next_state
    data.append(int(rng.randrange(denominator) < spec["terminal_positive"][state]))
    return bytes(data)


def validate_counts(counts, config):
    if config != CONFIDENCE:
        raise ValueError("Confidence configuration differs from the proved finite contract")
    episodes = counts["episodes"]
    if type(episodes) is not int or not 0 <= episodes <= config["maximum_episodes"]:
        raise ValueError("Episode budget outside frozen contract")
    if not 0 <= counts["initial0"] <= episodes or sum(counts["terminal_visits"]) != episodes:
        raise ValueError("Initial or terminal counts disagree")
    if sum(map(sum, counts["visits"])) != episodes * HORIZON:
        raise ValueError("Incomplete trajectory visit count")
    for state in range(2):
        for action in range(2):
            n = counts["visits"][state][action]
            if not 0 <= n <= config["maximum_visits_per_sequence"]:
                raise ValueError("Visit budget outside confidence contract")
            if not 0 <= counts["next0"][state][action] <= n or not 0 <= counts["reward_positive"][state][action] <= n:
                raise ValueError("Invalid observed successes")
        if not 0 <= counts["terminal_positive"][state] <= counts["terminal_visits"][state]:
            raise ValueError("Invalid terminal successes")


def observed_models(counts, gamma, config):
    """Learner receives these counts and gamma, never hidden environment values."""
    validate_counts(counts, config)
    a = Bounds()
    def mean(successes, visits):
        return successes / visits if visits else 0.5
    p0 = [[mean(counts["next0"][s][u], counts["visits"][s][u]) for u in range(2)] for s in range(2)]
    reward = [[(2 * mean(counts["reward_positive"][s][u], counts["visits"][s][u]) - 1) / 5
               for u in range(2)] for s in range(2)]
    terminal = [(2 * mean(counts["terminal_positive"][s], counts["terminal_visits"][s]) - 1) / 5 for s in range(2)]
    mu0 = mean(counts["initial0"], counts["episodes"])
    point = {"transition": [[[p, 1 - p] for p in row] for row in p0], "reward": reward,
             "terminal": terminal, "initial": [mu0, 1 - mu0], "beta": 0.6, "gamma": float(gamma)}
    log_upper = config["log_upper"]
    box = {"p0": [[bernoulli_interval(counts["next0"][s][u], counts["visits"][s][u], a, log_upper)
                   for u in range(2)] for s in range(2)],
           "reward": [[signed_feedback_interval(counts["reward_positive"][s][u], counts["visits"][s][u], a, log_upper)
                       for u in range(2)] for s in range(2)],
           "terminal": [signed_feedback_interval(counts["terminal_positive"][s], counts["terminal_visits"][s], a, log_upper)
                        for s in range(2)],
           "mu0": bernoulli_interval(counts["initial0"], counts["episodes"], a, log_upper)}
    return point, box


def truth_coverage(spec, box):
    """Evaluation-only diagnostic, called after every fit is written."""
    s, denominator = 1 << 32, spec["denominator"]
    checks = []
    def inside(interval, value):
        return Fraction(interval[0], s) <= value <= Fraction(interval[1], s)
    for state in range(2):
        for action in range(2):
            checks.append(inside(box["p0"][state][action], Fraction(spec["transition_next0"][state][action], denominator)))
            checks.append(inside(box["reward"][state][action], (2 * Fraction(spec["reward_positive"][state][action], denominator) - 1) / 5))
        checks.append(inside(box["terminal"][state], (2 * Fraction(spec["terminal_positive"][state], denominator) - 1) / 5))
    checks.append(inside(box["mu0"], Fraction(spec["initial0"], denominator)))
    return {"components": len(checks), "covered": sum(checks), "all_covered": all(checks)}
