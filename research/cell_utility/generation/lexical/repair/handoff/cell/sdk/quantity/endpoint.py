"""Public task custody, explicit consent, isolated mock updates, final checks."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from .......data import require
from ..observation.fixture import Fixtures, reason
from ..cachebit.endpoint import trial as read_line
from ..transfer.roster import gather, HERE as PRIOR
from ..outcome import protocol as p
from ..outcome.simulated import boot, extend, training_amount
from ..outcome.verify import guard
from .learner import COMMIT, ARMS
from .simulation import SCRIPTS, Trial, score


def play(trial, receive, send):
    while True:
        step, = receive(1)
        if step == p.SEAL:
            trial.complete()
            require(receive(1)[0] == len(trial.steps), "verified operation count")
            send(b"K")
            if trial.method == "demo":
                require(trial.actual & 2 and trial.approved and guard(trial), "approved adjustment only")
                send(bytes([trial.quantity]))
            return trial
        if step == COMMIT:
            trial.commit(receive(1)[0])
            send(b"C")
        else:
            reply = trial.proposal(receive(1)[0]) if step == p.PROPOSE else trial.invoke(step)
            send(bytes([reply]))


def run(repo, receive, send):
    times = Counter()
    t = wall()
    data = Fixtures(repo, "train")
    data.lib = extend(repo, data.lib)
    require(training_amount(data) == 2, "original training mode")
    selected = [item for item in data.items if data.reasons[reason(item)] == 2 and data.label(item) & 2]
    times["train_inputs_ns"] = wall()-t
    send(b"T")
    cache, unit = boot(data.sample(data.items[0])[1], receive, send)
    send(bytes([len(selected)]))
    for item in selected:
        _, site = data.sample(item)
        for key in ("low", "high"):
            play(Trial(site, cache, unit, "demo", SCRIPTS[key]), receive, send)
        site.unchanged()
    report = {}
    choice = receive(1)
    require(choice in (b"A", b"E"), "host verified training")
    if choice == b"A":
        t = wall()
        tasks, _, panel = gather(repo)
        require(panel == json.loads((PRIOR/"panel.json").read_text()), "unchanged panel")
        speed = [x for x in tasks if data.reasons[reason(x)] == 2]
        require(len(speed) == p.N, "same speed requests")
        times["roster_ns"] = wall()-t
        send(b"R")
        sites, count = [], Counter()
        for item in speed:
            _, site = data.sample(item)
            x, _ = read_line(site, "full", cache, receive, send, count, times)
            require(x in range(8), "complete screening")
            if x & 1:
                sites.append((item, site))
        require(count["full"] == 2*p.N, "independent screening cost")
        send(bytes([len(sites)]))
        stored = []
        for item, site in sites:
            for key, script in SCRIPTS.items():
                for method in ARMS:
                    trial = Trial(site, cache, unit, method, script)
                    stored.append((item, key, method, play(trial, receive, send)))
            site.unchanged()
        t = wall()
        scores = {key: {method: Counter() for method in ARMS} for key in SCRIPTS}
        primary = {method: Counter() for method in ARMS}
        for item, key, method, trial in stored:
            row = score(trial, item, data.label(item))
            scores[key][method].update(row)
            if trial.script.accepts:
                primary[method].update(row)
        report = dict(scores=scores, primary=primary, screened=len(speed), eligible=len(sites))
        times["evaluation_ns"] = wall()-t
    return dict(report=report, clocks=times)


def main(repo):
    def receive(n):
        raw = sys.stdin.buffer.read(n)
        require(len(raw) == n, "complete request")
        return raw

    def send(raw):
        require(sys.stdout.buffer.write(raw) == len(raw), "complete response")
        sys.stdout.buffer.flush()

    result = run(repo, receive, send)
    send(json.dumps(result, sort_keys=True, separators=(",", ":")).encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
