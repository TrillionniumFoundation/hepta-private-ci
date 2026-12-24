"""Trusted archive fixture. Raw inputs, labels and timestamps never enter the gate."""
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

from transfer_domain.freeze import empty_audit
from transfer_domain.visibility import agent_view
from ..policy import PINS, archive, panel, split
from ..selector import check


DOMAINS = tuple(PINS)
NATURAL = ("recorded", "delay60", "sparse", "none")
SERIAL = ("immediate", "reverse", "blinded", *(f"random_{s}" for s in range(2412435,2412443)))
CLOCKS = (*NATURAL, *SERIAL)


@dataclass(frozen=True)
class Event:
    key: str
    domain: str
    start: datetime
    end: datetime
    panel: object
    observed: np.ndarray


def visible_actions(episode):
    """Read only assistant call-versus-reply after an agent-visible prefix."""
    messages = agent_view([episode])[0]["messages"]
    previous = None
    observed = []
    for message in messages:
        role = message["role"]
        if role == "assistant" and previous in ("user", "tool"):
            observed.append(int(bool(message.get("tool_calls"))))
        previous = role
    return np.array(observed, dtype=np.int64)


def records(repo):
    streams = [[] for _ in range(4)]
    audit = empty_audit()
    latest = None
    for domain in DOMAINS:
        keys, by_trial = archive(repo, domain)
        fit, val, tests = split(keys)
        stop = max(datetime.fromisoformat(by_trial[k,t]["end_time"]) for k in fit+val for t in range(4))
        latest = stop if latest is None else max(latest,stop)
        for k in tests:
            for t in range(4):
                source = by_trial[k,t]
                start, end = (datetime.fromisoformat(source[x]) for x in ("start_time","end_time"))
                original = panel([source], audit)
                seen = visible_actions(source)
                check(start < end and len(seen) and np.array_equal(seen, original.y), "time or visible drift")
                streams[t].append(Event(k,domain,start,end,original,seen))
        del by_trial
    counts = {}
    for series in streams:
        check(len(series) == len(set(e.key for e in series)) == len(set(e.start for e in series)) == 93,
              "task or timestamp collision")
    for domain in DOMAINS:
        all_cases = [e for s in streams for e in s if e.domain == domain]
        counts[domain] = dict(trials=len(all_cases),actions=sum(len(e.observed) for e in all_cases),
                              start_before_last_training_end=sum(e.start < latest for e in all_cases))
    check(audit["user_invocations"] == 0 and audit["empty_episodes"] == 0, "visibility")
    return streams, dict(counts=counts, audit=audit)


@dataclass(frozen=True)
class Schedule:
    order: tuple
    release: tuple
    info: dict


def schedule(events, clock):
    check(clock in CLOCKS, "unknown clock")
    order = sorted(range(len(events)), key=lambda k: events[k].start)
    if clock == "reverse":
        order.reverse()
    elif clock == "blinded":
        order.sort(key=lambda k: events[k].key)
    elif clock.startswith("random_"):
        order = np.random.default_rng(int(clock.split("_")[1])).permutation(order).tolist()
    pending = set()
    batches, feedback, observed, outstanding = [], [], 0, []
    switches = 0
    for t,i in enumerate(order):
        if t and events[order[t-1]].domain != events[i].domain:
            switches += 1
        delay = timedelta(seconds=60 if clock == "delay60" else 0)
        ready = sorted(k for k in pending if clock in SERIAL or
                       events[order[k]].end+delay < events[i].start)
        pending.difference_update(ready)
        observed += len(ready)
        feedback.append(observed)
        batches.append(tuple(ready))
        if clock != "none" and (clock != "sparse" or (t+1)%4==0):
            pending.add(t)
        outstanding.append(len(pending))
    info = dict(starts=len(order),before_final_start=observed,
                never_available=len(order)-observed-len(pending),remaining=len(pending),
                mean_prior_feedback=float(np.mean(feedback)),peak_pending=max(outstanding),
                domain_changes=switches)
    return Schedule(tuple(order),tuple(batches),info)
