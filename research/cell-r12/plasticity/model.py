"""Closed-loop control and heritable, growing local representations (R12).

Transition equations follow Gymnasium v1.2.1; see LICENSE.gymnasium.
The NumPy reset generator and float32 observations match its ordinary environments.
No policy receives an environment object or an unexecuted action's feedback.
"""
import copy
import hashlib
import json
import math
import pathlib
import time

import numpy as np

TASKS = {"CartPole-v1": (4, 2, 500), "MountainCar-v0": (2, 3, 200)}
DIM, CAP, TILES = 577, 64, 8
OPERATORS = ("grow_error", "grow_novelty", "alpha_down", "alpha_up",
             "trace_down", "trace_up", "width_down", "width_up")
ALPHAS, TRACES, WIDTHS = (.05, .1, .2, .4), (0., .6, .9), (.15, .3, .6)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode()).hexdigest()


def seed_for(*parts):
    return int.from_bytes(hashlib.sha256(":".join(map(str, parts)).encode()).digest()[:8], "big")


class Control:
    def __init__(self, task, seed):
        self.task, self.t = task, 0
        self.horizon = TASKS[task][2]
        rng = np.random.default_rng(seed)
        self.state = (rng.uniform(-.05, .05, 4) if task == "CartPole-v1"
                      else np.array([rng.uniform(-.6, -.4), 0.]))

    def observe(self):
        return self.state.astype(np.float32).astype(np.float64)

    def step(self, action):
        if self.t >= self.horizon or not 0 <= action < TASKS[self.task][1]:
            raise ValueError("invalid step or action")
        if self.task == "CartPole-v1":
            x, v, theta, omega = self.state
            c, s = np.cos(theta), np.sin(theta)
            temp = ((10. if action == 1 else -10.) + .05 * omega ** 2 * s) / 1.1
            acc = (9.8 * s - c * temp) / (.5 * (4. / 3. - .1 * c ** 2 / 1.1))
            self.state = np.array([x + .02 * v, v + .02 * (temp - .05 * acc * c / 1.1),
                                   theta + .02 * omega, omega + .02 * acc])
            terminal = abs(self.state[0]) > 2.4 or abs(self.state[2]) > math.pi / 15.
            reward = 1.
        else:
            p, v = self.state
            v = min(.07, max(-.07, v + (action - 1) * .001 - math.cos(3. * p) * .0025))
            p = min(.6, max(-1.2, p + v))
            if p == -1.2 and v < 0.:
                v = 0.
            self.state = np.array([p, v])
            terminal, reward = p >= .5 and v >= 0., -1.
        self.t += 1
        return self.observe(), reward, bool(terminal), self.t == self.horizon


def empty_snapshot(task, role="all", rich=False):
    d, actions, _ = TASKS[task]
    centers = []
    if rich:
        # Fixed, label-free dictionary has the same maximum feature count.
        centers = np.random.default_rng(seed_for("r12-fixed-centers", task)).uniform(0., 1., (CAP, d)).tolist()
    weights = np.zeros((actions, DIM))
    if task == "CartPole-v1":
        weights[:, -1] = 100.  # Optimistic 1/(1-gamma), identical in every condition.
    return {"schema": "cell-r12-plasticity-1", "task": task, "role": role,
            "program": {"alpha": .2, "trace": .9, "width": .3}, "centers": centers,
            "weights": weights.tolist(), "memory": [],
            "author_sum": [0.] * len(OPERATORS), "author_count": [0] * len(OPERATORS),
            "generation": 0, "rich": rich}


class Learner:
    def __init__(self, snapshot):
        self.snapshot = copy.deepcopy(snapshot)
        self.task, self.role = snapshot["task"], snapshot["role"]
        self.d, self.actions, _ = TASKS[self.task]
        self.w = np.array(snapshot["weights"], dtype=np.float64)
        self.centers = np.array(snapshot["centers"], dtype=np.float64).reshape((-1, self.d))
        self.e = np.zeros_like(self.w)
        self.p = snapshot["program"]
        self.counters = {k: 0 for k in ("env_steps", "feature_coordinates", "value_madds",
                                      "trace_coordinates", "weight_coordinates", "birth_distance_coordinates")}

    def features(self, observation):
        if self.task == "CartPole-v1":
            x = np.clip((observation / np.array([2.4, 3., math.pi / 15., 3.]) + 1.) / 2., 0., 1.)
        else:
            x = np.clip((observation - np.array([-1.2, -.07])) / np.array([1.8, .14]), 0., 1.)
        if self.role == "no_perception":
            x = np.full(self.d, .5)
        phi = np.zeros(DIM)
        for tiling in range(TILES):
            key = tiling + 1
            for j, value in enumerate(x):
                cell = int(math.floor(value * 8. + ((tiling * (2 * j + 1)) % TILES) / TILES))
                key = (key * 16777619 ^ (cell + 17 * j)) & 0xffffffff
            phi[key % 512] = 1.
        if len(self.centers):
            distances = np.sum((self.centers - x) ** 2, axis=1)
            local = np.exp(-distances / (2. * self.p["width"] ** 2))
            phi[512:512 + len(local)] = local
        if self.role == "no_specialist":
            phi[512:576] = 0.
        phi[-1] = 1.
        self.counters["feature_coordinates"] += self.d * (TILES + len(self.centers))
        return x, phi

    def values(self, phi):
        self.counters["value_madds"] += self.actions * DIM
        return self.w @ phi

    def td_error(self, reward, gamma, target, current, terminal):
        return reward + gamma * (0. if terminal else target) - current

    def update(self, phi, action, delta):
        if self.role == "no_learning":
            return
        gamma = .99 if self.task == "CartPole-v1" else 1.
        trace = 0. if self.role == "no_memory" else self.p["trace"]
        self.e *= gamma * trace
        self.e[action] = np.maximum(self.e[action], phi)
        step_delta = self.p["alpha"] / max(1., float(phi @ phi)) * float(np.clip(delta, -5., 5.))
        self.w += step_delta * self.e
        np.clip(self.w, -1000., 1000., out=self.w)
        self.counters["trace_coordinates"] += (self.actions + 1) * DIM
        self.counters["weight_coordinates"] += self.actions * DIM

    def export(self):
        self.snapshot["weights"] = self.w.tolist()
        self.snapshot["centers"] = self.centers.tolist()
        return copy.deepcopy(self.snapshot)


def execute_episode(snapshot, task_id, seed, epsilon=.05, record=True, learner_factory=None):
    """Reset the entire learner; only returned final_snapshot may be inherited.

    Scalar return is in [0,1]. An episode is a single closed-loop experimental unit.
    Every trace is local to this episode. The bounded residual memory is inherited.
    """
    if task_id != snapshot["task"]:
        raise ValueError("task/snapshot mismatch")
    factory = Learner if learner_factory is None else learner_factory
    learner, env = factory(snapshot), Control(task_id, seed)
    rng = np.random.default_rng(seed_for("policy", seed))
    gamma = .99 if task_id == "CartPole-v1" else 1.
    observation, traces, residuals = env.observe(), [], []
    handwritten = snapshot.get("controller") == "state_feedback"
    started = time.perf_counter()
    while True:
        if handwritten:
            action = (int(float(np.array([.02, .04, 1., .2]) @ observation) >= 0.)
                      if task_id == "CartPole-v1" else (2 if observation[1] >= 0. else 0))
            probs = np.zeros(learner.actions)
            probs[action] = 1.
            learner.counters["feature_coordinates"] += learner.d
            learner.counters["value_madds"] += learner.d
        else:
            x, phi = learner.features(observation)
            q = learner.values(phi)
            # Tie randomization is explicit and reproducible; no reward is inspected.
            best = np.flatnonzero(q == np.max(q))
            probs = np.full(learner.actions, epsilon / learner.actions)
            probs[best] += (1. - epsilon) / len(best)
            action = int(rng.choice(learner.actions, p=probs))
        following, reward, terminal, truncated = env.step(action)
        if not handwritten:
            _, next_phi = learner.features(following)
            next_q = learner.values(next_phi)
            target = (1. - epsilon) * float(np.max(next_q)) + epsilon * float(np.mean(next_q))
            delta = learner.td_error(reward, gamma, target, float(q[action]), terminal or truncated)
            learner.update(phi, action, delta)
            residuals.append([abs(delta), *x.tolist()])
        learner.counters["env_steps"] += 1
        if record:
            traces.append([observation.tolist(), action, float(probs[action]), reward, following.tolist(), terminal, truncated])
        observation = following
        if terminal or truncated:
            break
    # Reservoir is last 128 actually reached pre-action states; no unchosen branch.
    memory = learner.snapshot["memory"] + residuals
    learner.snapshot["memory"] = memory[-128:]
    final = learner.export()
    score = env.t / 500. if task_id == "CartPole-v1" else (200. - env.t) / 199.
    return {"reward_01": score, "steps": env.t, "op_counts": learner.counters,
            "seconds": time.perf_counter() - started,
            "trajectory_digest": digest(traces) if record else None,
            "final_state_digest": digest(final), "final_snapshot": final}


def mutate(snapshot, operator):
    child = copy.deepcopy(snapshot)
    p = child["program"]
    work = 0
    if operator.startswith("grow_") and child["role"] != "no_differentiation" and not child["rich"]:
        pool = child["memory"]
        centers = child["centers"]
        for _ in range(min(8, CAP - len(centers))):
            scored = []
            for index, row in enumerate(pool):
                x = row[1:]
                distance = min((sum((a - b) ** 2 for a, b in zip(x, c)) for c in centers), default=1.)
                work += len(centers) * len(x)
                priority = distance * (1. + min(5., row[0]) if operator == "grow_error" else 1.)
                scored.append((priority, -index, x))
            if not scored:
                break
            priority, _, center = max(scored)
            if priority <= 1e-12:
                break
            centers.append(list(center))
            # The new weight coordinate starts at zero, preserving all initial Q values.
    elif operator != "identity":
        name, direction = operator.rsplit("_", 1)
        grid = {"alpha": ALPHAS, "trace": TRACES, "width": WIDTHS}.get(name)
        if grid is not None:
            index = grid.index(p[name]) + (1 if direction == "up" else -1)
            p[name] = grid[min(len(grid) - 1, max(0, index))]
    return child, work


def snapshot_hash(snapshot):
    return digest(snapshot)


def operation_bounds(task):
    """Per-episode bounds; cost of candidate construction is accounted separately."""
    d, actions, horizon = TASKS[task]
    return {"env_steps": horizon, "feature_coordinates": 2 * horizon * d * (TILES + CAP),
            "value_madds": 2 * horizon * actions * DIM,
            "trace_coordinates": horizon * (actions + 1) * DIM,
            "weight_coordinates": horizon * actions * DIM,
            "birth_distance_coordinates": 0}
