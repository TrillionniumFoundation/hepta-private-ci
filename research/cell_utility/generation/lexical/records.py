"""Only visible history reaches the student. Task indices stay in the sampler."""
from collections import Counter
from dataclasses import dataclass
import re
import zlib

import numpy as np

import prefix
from transfer_domain.visibility import agent_view
from ..data import require, END

SOURCES = ("gpt", "claude")
WIDTH = 64 + 2 * 128
BOUNDARIES = frozenset((9, 10, 13, 32, END))
LIMIT = 24


@dataclass(frozen=True, repr=False)
class Event:
    teacher: int
    task: int
    trial: int
    state: tuple
    action: tuple | None
    text: bytes | None
    first: bool


def user_terms(text):
    return {zlib.crc32(word.encode("ascii")) % 128
            for word in re.findall("[a-z]+", (text or "").lower())}


def vector(indices):
    m = len(indices) ** -.5 if indices else 0.
    return tuple(m if j in indices else 0. for j in range(128))


def project(domain, teacher, task, trial, messages):
    state = prefix.Prefix()
    latest, cumulative = set(), set()
    prev, first = None, True
    for message in messages:
        role = message["role"]
        if role == "user":
            text = message.get("content")
            state.observe_user(text)
            latest = user_terms(text)
            cumulative.update(latest)
        elif role == "assistant":
            scored = prev in ("user", "tool")
            features = (state.before(prev) + vector(latest) + vector(cumulative)
                        if scored else (0.,) * WIDTH)
            require(len(features) == WIDTH, "input width")
            # Features are fixed before reading either label.
            action = tuple(prefix.ACTIONS[domain].index(c["name"])
                           for c in message.get("tool_calls") or ())
            require(all(a > 0 for a in action), "method")
            answer = None if action else message.get("content")
            if answer is not None:
                require(isinstance(answer, str), "reply format")
            if answer or scored:
                yield Event(teacher, task, trial, features, action if scored else None,
                            answer.encode("utf8") if answer else None, scored and first)
            first = first and not scored
            state.observe_action(action[0] if action else 0, len(action) > 1)
        else:
            require(role == "tool", "role")
        prev = role


def collect(repo, domain, training, roster=None):
    require(training == (roster is None), "supply training roster only at evaluation")
    rows, episode = [], 0
    for teacher, source in enumerate(SOURCES if training else ("o4",)):
        ids, episodes = prefix.read(repo, domain, source)
        if roster is None:
            roster = ids
        require(ids == roster, "different task inventory")
        train, held = prefix.split(ids)
        require(set(train).isdisjoint(held) and len(held) == (17, 38)[prefix.DOMAINS.index(domain)],
                "task boundary")
        subset = train if training else held
        ix = {v:j for j,v in enumerate(subset)}
        chosen = [ep for ep in episodes if prefix.task_root(domain, ep["task_id"]) in ix and
                  (not training or ep["reward_info"]["reward"] == 1)]
        if not training:
            require(len(chosen) == 4 * len(held), "held trials")
        for ep in agent_view(chosen):
            group = ix[prefix.task_root(domain, ep["task_id"])]
            items = list(project(domain, teacher if training else -1, group, episode, ep["messages"]))
            require(sum(r.first for r in items) == 1, "missing first decision")
            rows.extend(items)
            episode += 1
        del episodes, chosen
    return rows, roster


def describe(rows):
    return dict(tasks=len({r.task for r in rows}), trials=len({r.trial for r in rows}),
                actions=sum(r.action is not None for r in rows),
                first=sum(r.first for r in rows), tools=sum(bool(r.action) for r in rows),
                parallel=sum(bool(r.action) and len(r.action)>1 for r in rows),
                replies=sum(r.text is not None for r in rows),
                symbols=sum(len(r.text)+1 for r in rows if r.text is not None),
                unscored=sum(r.action is None for r in rows))


def catalog(domain, rows):
    return [()] + [(j,) for j in range(1,len(prefix.ACTIONS[domain]))] + sorted({
        r.action for r in rows if r.action and len(r.action) > 1})


def shuffle_sources(domain, rows):
    rng = np.random.default_rng(24122910 + prefix.DOMAINS.index(domain))
    owners = {r.trial:r.teacher for r in rows}
    mapping = dict(zip(owners, rng.permutation(list(owners.values())), strict=True))
    require(Counter(owners.values()) == Counter(mapping.values()), "source totals")
    return np.array([mapping[r.trial] for r in rows], dtype=np.int64)


def subsets(domain, rows):
    rng = np.random.default_rng(24122920 + prefix.DOMAINS.index(domain))
    ids = [[], [], []]
    for category in (0, 1, 2):
        groups = [rng.permutation([i for i,r in enumerate(rows) if r.teacher == teacher
                                  and (2 if r.action is None else int(bool(r.action))) == category])
                  for teacher in range(2)]
        m = min(map(len, groups)) // 2
        for teacher, order in enumerate(groups):
            ids[teacher].extend(order[:2*m])
            ids[2].extend(order[:m])
    out = {"full": rows}
    for name, order in zip((*SOURCES, "equal"), ids, strict=True):
        require(len(order) == len(set(order)), "duplicate supervision")
        out[name] = [rows[i] for i in sorted(order)]
    stats = [describe(out[k]) for k in (*SOURCES, "equal")]
    for k in ("tools", "replies", "actions", "unscored"):
        require(len({s[k] for s in stats}) == 1, "matched row budget")
    return out


def blocks(text, limit=LIMIT):
    """Partition an entire byte string and its explicit terminal, even after space."""
    buf = []
    for val in text:
        buf.append(val)
        if val in BOUNDARIES or len(buf) == limit:
            yield tuple(buf)
            buf.clear()
    yield (*buf, END)
