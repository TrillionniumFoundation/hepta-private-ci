"""Actual public metadata only. No historical menu is inferred from a current simulator."""
import json
from pathlib import Path

from ..telemetry import corpus, teach
from .policy import frequency, SPACES, TRAINED

HERE = Path(__file__).resolve().parent


def config(info):
    env = info["environment_info"]
    assert env["tool_defs"] is None
    role = info["agent_info"]["implementation"]
    user = info["user_info"]["implementation"]
    allowed = {"llm_agent", "llm_agent_gt", "llm_agent_solo", "llm_agent_solo_gt"}
    if role not in allowed or env["domain_name"] not in ("telecom", "telecom-workflow"):
        return 255
    solo = "_solo" in role
    if user != ("dummy_user" if solo else "user_simulator"):
        return 255
    return int(solo)+2*int(role.endswith("_gt"))+4*int(env["domain_name"] == "telecom-workflow")


def configuration(repo):
    metadata = {}
    for name, oid in corpus.catalogue(repo).items():
        info = json.loads(corpus.git(repo, "cat-file", "blob", oid))["info"]
        metadata[name] = config(info)
    return metadata


def matched(key):
    if key in corpus.PRIMARY:
        return corpus.PRIMARY[(corpus.PRIMARY.index(key)+2) % len(corpus.PRIMARY)]
    fields = key.split("-", 1)
    return ("gpt" if fields[0] == "o4" else "o4")+"-"+fields[1]


def reduce_trial(episode, limit):
    remaining, groups = limit, []
    for batch in episode:
        if not remaining:
            break
        groups.append(batch[:remaining])
        remaining = max(0, remaining-len(batch))
    return tuple(groups)


def sources(key, name):
    if name == "P":
        return [matched(key)]*74
    if name == "LP":
        return [key]*37+[matched(key)]*37
    return corpus.select(key, "LL" if name == "static" else name)


def prepare(key, training, codes, name, clip=0):
    if name not in TRAINED:
        return []
    owners = sources(key, name)
    if name in ("P", "LP"):
        assert codes[key] == codes[matched(key)] != 255
    if clip:
        related = [key, *corpus.remote(key)]
        if clip == 4:
            if key in corpus.PRIMARY:
                related = list(corpus.PRIMARY)
            else:
                related.append(matched(key))
        assert len(set(related)) == clip and set(owners).issubset(set(related))
    buffers = {k: [] for k in sorted(set(owners))}
    for position, owner in enumerate(owners):
        for i, episode in enumerate(training[owner][position]):
            if clip:
                limit = min(teach.length(training[k][position][i]) for k in related)
                episode = reduce_trial(episode, limit)
            buffers[owner].append(episode)
    return [(int(owner != key), codes[owner], frequency(v)) for owner, v in buffers.items()]


def totals(parts):
    return tuple(map(sum, zip(*(v for _, _, v in parts)))) if parts else None


def load(repo):
    training, audit = corpus.load(repo, True)
    assert teach.train(training, audit) == json.loads((HERE.parent/"telemetry"/"lock.json").read_text())
    codes = configuration(repo)
    entries = {}
    for key in training:
        costs = {}
        for name in TRAINED:
            sources_here = prepare(key, training, codes, name)
            stats = totals(sources_here)
            assert len(stats) == 2*SPACES
            costs[name] = dict(training=sum(stats[::2]), errors=sum(stats[1::2]), sources=len(sources_here),
                               matched4=sum(totals(prepare(key, training, codes, name, 4))[::2]))
        entries[key] = dict(version=codes[key], historical_menu=False, peer=matched(key), methods=costs)
    return training, codes, entries
