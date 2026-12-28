"""Post-disclosure visibility ablation. No user-side tool events in agent_view."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np

from prefix import DOMAINS, read, root, task_root
from .adapt import LEVELS, WORKFLOW, blocks, update
from .freeze import HERE, TARGETS, TEACHERS, empty_audit, matrix, project, train
from .score import decide, evaluate, extract, models, read_target, readout
from .plastic import performance
from .switch import FILES

ARCHIVE_COMMIT = "f125e68a2cdc6161f11a4c611413ea4a0918edac"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def keep(message):
    role = message["role"]
    if role == "user":
        return not message.get("tool_calls")
    if role == "tool":
        check(message.get("requestor") in ("assistant", "user"), "unknown tool recipient")
        return message["requestor"] == "assistant"
    check(role == "assistant", "unknown participant")
    return True


def agent_view(episodes):
    """Return a projection of the original messages, preserving episode order and metadata."""
    return [dict(e, messages=[m for m in e["messages"] if keep(m)]) for e in episodes]


def visible_groups(folder):
    data = {}
    for teacher in TEACHERS:
        episodes, _ = read_target(folder, teacher)
        keys = set()
        for ep in agent_view(episodes):
            k = task_root("telecom", ep["task_id"])
            keys.add(k)
            batch = data.setdefault(k, [])
            if ep["reward_info"]["reward"] == 1:
                batch.extend(project(ep, empty_audit()))
        check(set(data) == keys and len(keys) == 114, "source roster")
    return data


def visible_fit(folder, source):
    data = visible_groups(folder)
    keys = sorted(data)
    models = {}
    stamp = json.loads((HERE / "adapt_freeze.json").read_bytes())
    check(root(source) == stamp["prior"], "source head identity")
    for n in LEVELS:
        inventory = keys[:n]
        rows = [row for k in inventory for row in data[k]]
        original = stamp["checkpoints"][str(n)]
        check(root(inventory) == original["task_set"] and len(rows) == original["rows"] and
              sum(not data[k] for k in inventory) == original["no_success"], "budget drift")
        total = sum(blocks(data[k]) for k in inventory)
        check(np.array_equal(total, blocks(rows)), "aggregate")
        models[str(n)] = update(total, source)
    return dict(models=models, keys=keys)


def aligned(episodes):
    visible = agent_view(episodes)
    bus_rows, keys, audit = extract(episodes)
    agent_rows, other, control = extract(visible)
    full, target = matrix(bus_rows)
    reduced, labels = matrix(agent_rows)
    # Same decisions, same task assignment and immediate predecessor roles.
    check(keys == other and np.array_equal(target, labels) and
          np.array_equal(full[:, 0], reduced[:, 0]), "changed scoring population")
    check(control["user_invocations"] == 0, "retained private calls")
    differences = full != reduced
    counts = Counter(m["role"] for e in episodes for m in e["messages"] if not keep(m))
    audit.update(excluded_user_requests=counts["user"], excluded_user_returns=counts["tool"],
                 decisions=len(keys), modified=int(differences.any(axis=1).sum()),
                 changed_bits=np.flatnonzero(differences.any(axis=0)).tolist(),
                 distinct_bus=len(np.unique(full, axis=0)), distinct_agent=len(np.unique(reduced, axis=0)))
    return dict(bus=full, agent=reduced), target[:, 1], np.asarray(keys), audit


def provenance(folder, teacher, pattern, sha):
    [path] = [p for p in Path(folder).glob(teacher + "-*.json") if pattern in p.name]
    raw = path.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == sha, "target changed")
    info = json.loads(raw)["info"]
    check(info["git_commit"] == ARCHIVE_COMMIT, "unknown generator")
    return dict(agent=info["agent_info"]["implementation"], user=info["user_info"]["implementation"])


def archive_pair(folder, teacher, workflow):
    pins = WORKFLOW if workflow else TARGETS
    pattern = "_telecom-workflow_default_" if workflow else "_telecom_default_"
    episodes, sha = read_target(folder, teacher, pins, pattern)
    implementation = provenance(folder, teacher, pattern, sha)
    check(implementation["agent"] == "llm_agent", "unknown archive profile")
    matrices, labels, keys, audit = aligned(episodes)
    audit.update(sha256=sha, blob=pins[teacher], implementation=implementation)
    return matrices, labels, keys, audit


def comparison(results, name):
    return dict(equal_task={k: v["equal_task"] for k, v in results.items()},
                abstentions={k: v["abstain"] for k, v in results.items() if v["abstain"]},
                primary={k: results[name][k] for k in
                         ("steps", "delta", "win", "tie", "loss", "bootstrap_95")})


def zero_shot(folder, source, counts, binary):
    prior = json.loads((HERE / "results.json").read_bytes())
    output = {}
    for teacher in TARGETS:
        views, y, keys, audit = archive_pair(folder, teacher, False)
        report = {}
        for view, x in views.items():
            z, idx = np.unique(x, axis=0, return_inverse=True)
            predictions = {k: p[idx] for k, p in models(binary, source, z, counts).items()}
            metrics = evaluate(predictions, y, x[:, 0], keys)
            if view == "bus":
                check(metrics == prior[teacher]["results"], "original zero-shot drift")
            report[view] = comparison(metrics, "routed")
        output[teacher] = dict(audit=audit, **report)
    return output


def adaptation(folder, full, visible, binary):
    check(full["keys"] == visible["keys"], "adaptation roster")
    output = {}
    for teacher in WORKFLOW:
        prior = json.loads((HERE / f"workflow_{teacher}.json").read_bytes())
        views, y, keys, audit = archive_pair(folder, teacher, True)
        check(set(keys) == set(full["keys"]), "workflow task mismatch")
        report = {}
        for n in LEVELS:
            level = str(n)
            panels = {}
            for applied, x in views.items():
                z, idx = np.unique(x, axis=0, return_inverse=True)
                for trained, fit in (("bus", full), ("agent", visible)):
                    pred = {k: decide(readout(binary, h, z))[idx]
                            for k, h in fit["models"][level].items()}
                    pred.update(always_tool=np.ones(len(x), int), always_reply=np.zeros(len(x), int))
                    summaries = {}
                    for name, exclude in (("remaining", n), ("common", max(LEVELS))):
                        mask = ~np.isin(keys, full["keys"][:exclude])
                        metrics = evaluate({k: v[mask] for k, v in pred.items()},
                                           y[mask], x[mask, 0], keys[mask], reference="local")
                        if trained == applied == "bus":
                            check(metrics == prior["levels"][level][name]["results"],
                                  "original workflow drift")
                        summaries[name] = comparison(metrics, "centered")
                    panels[f"{trained}_to_{applied}"] = summaries
            report[level] = panels
        output[teacher] = dict(audit=audit, levels=report)
    return output


def first_action(episode):
    messages = episode["messages"]
    check(messages and messages[0]["role"] == "assistant", "no unscored initial action")
    first = int(bool(messages[0].get("tool_calls")))
    audit = empty_audit()
    pairs = [(label, first) for _, label in project(episode, audit)]
    check(pairs and audit["unscored_assistant"] == 1, "ambiguous scoring start")
    return first, pairs


def first_control(folder, excluded):
    published = json.loads((HERE / "switch.json").read_bytes())
    report = {}
    for teacher in ("o4", "gpt"):
        stream, details = [], {}
        for variant, pins in FILES.items():
            pattern = "_telecom-workflow_" + variant + "_"
            episodes, sha = read_target(folder, teacher, pins, pattern)
            implementation = provenance(folder, teacher, pattern, sha)
            batches = defaultdict(list)
            initial = Counter()
            for ep in agent_view(episodes):
                key = task_root("telecom", ep["task_id"])
                if key in excluded:
                    continue
                first, pairs = first_action(ep)
                initial[first] += 1
                batches[key].extend(pairs)
            prior = published[teacher]["blocks"][variant]
            check(root(sorted(batches)) == prior["task_set"] and sha == prior["archive"],
                  "switch population")
            pieces = [tuple(np.asarray(batches[k]).T) for k in sorted(batches)]
            check(sum(len(y) for y, _ in pieces) == prior["steps"], "switch coverage")
            details[variant] = dict(initial_reply=initial[0], initial_tool=initial[1],
                                    sha256=sha, blob=pins[teacher], implementation=implementation,
                                    **performance(pieces))
            stream.extend(pieces)
        report[teacher] = dict(blocks=details, overall=performance(stream))
    return report


def run(archive, folder, source_file, model_file, binary, *, write_visible=None):
    source = json.loads(Path(source_file).read_bytes())
    model = json.loads(Path(model_file).read_bytes())
    check(root(model) == json.loads((HERE / "adapt_freeze.json").read_bytes())["payload"],
          "original local weights")
    generated, meta = train(archive)
    check(generated == source and meta == json.loads((HERE / "freeze.json").read_bytes()),
          "source model drift")
    for domain in DOMAINS:
        for teacher in TEACHERS:
            _, episodes = read(archive, domain, teacher)
            check(episodes == agent_view(episodes), "source view differs")
    filtered = visible_fit(folder, source)
    results = dict(archive_generator=ARCHIVE_COMMIT, prior=meta["model"], training_steps=sum(meta["sizes"].values()),
                   source_unchanged=True, bus_fit=root(model), agent_fit=root(filtered),
                   zero_shot=zero_shot(folder, source, meta["role_counts"], binary),
                   workflow=adaptation(folder, model, filtered, binary),
                   first_bit=first_control(folder, set(model["keys"][:16])))
    if write_visible is not None:
        with Path(write_visible).open("x") as handle:
            json.dump(filtered, handle)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "folder", "source_file", "model_file", "binary"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--write-visible", type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True, separators=(",", ":"), allow_nan=False))
