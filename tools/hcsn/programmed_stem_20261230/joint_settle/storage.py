"""Interruptions affect disposable descendants and one local, transactional test object."""
import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

from pipes_local import bootstrap, compare, data, digest, identity, observe, route, workers

D = Path(__file__).resolve().parent


def submit(cwd, proposal, mode="normal"):
    cmd = [sys.executable, "-IB", D/"writer.py", mode]
    p = subprocess.run(cmd, input=data(proposal), cwd=cwd, stdout=subprocess.PIPE, timeout=90)
    if p.returncode in (74, 75):
        assert not p.stdout
        return p.returncode
    p.check_returncode()
    return p.stdout.decode().strip()


def compete(cwd, proposal):
    cmd = [sys.executable, "-IB", D/"writer.py", "normal"]
    attempts = [subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                for _ in range(2)]
    assert attempts[0].pid != attempts[1].pid
    for p in attempts:
        p.stdin.write(data(proposal))
        p.stdin.close()
    answers = []
    for p in attempts:
        assert p.wait(timeout=90) == 0
        answers.append(p.stdout.read().decode().strip())
        p.stdout.close()
    return sorted(answers)


def verify(cwd, seq, state):
    con = sqlite3.connect(cwd/"trial.sqlite3", timeout=30)
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    n, raw, count = con.execute("SELECT seq,state,count FROM head").fetchone()
    assert (n, count) == (seq, seq-3) and json.loads(raw) == state
    rows = list(con.execute("SELECT seq,receipt FROM effects ORDER BY seq"))
    assert [r[0] for r in rows] == list(range(4, seq+1))
    for number, receipt in rows:
        assert json.loads(receipt)["candidate"]["seq"] == number
    con.close()
    return count


def proof(origin, prior, raw, proposal, truth):
    return dict(candidate={k: proposal[k] for k in ["context", "total", "seq", "state"]},
                state=truth["state"], total=truth["total"],
                context=identity(origin, prior, raw, truth["seq"]))


def restart(exe, stream, count):
    # No previous worker memory or post-split output is given to any of the new processes.
    with workers(exe, "witness", "left", "right") as p:
        root = bootstrap(p[0], stream)
        prior = root["state"]
        for age in range(3, count):
            raw = stream[age]
            candidate = route(p[1:], root, prior, raw, age+1)
            truth = observe(p[0], age, raw)
            assert compare(candidate, root, prior, raw, truth)["joint"]
            packet = proof(root, prior, raw, candidate, truth)
            prior = candidate["state"]
    return packet


def durability(exe, stream, root, packets, stale, wrong, aligned_error, altered_input, expected_events):
    checkpoints = []
    with tempfile.TemporaryDirectory(dir=D) as path:
        cwd = Path(path)
        # Only original inputs, before any action by this isolated application. No outcomes.
        plan = dict(root=[root["model"], root["digest"]], state=root["state"],
                    events=list(expected_events))
        assert submit(cwd, plan, "init") == "initialized"
        with workers(exe, "left", "right") as pair:
            aborted = route(pair, root, root["state"], stream[3], 4, "stop")
            assert aborted == {"refusal":"peer interrupted"}
        checkpoints.append(verify(cwd, 3, root["state"]))
        assert submit(cwd, stale) == "wrong origin"
        assert submit(cwd, wrong) == "mismatch"
        assert submit(cwd, packets[1]) == "wrong predecessor"
        assert submit(cwd, packets[0], "interrupt") == 74
        checkpoints.append(verify(cwd, 3, root["state"]))
        replay = restart(exe, stream, 4)
        assert replay == packets[0]
        assert submit(cwd, replay) == "committed"
        checkpoints.append(verify(cwd, 4, packets[0]["state"]))
        assert submit(cwd, aligned_error) == "not requested"
        assert verify(cwd, 4, packets[0]["state"]) == 1
        assert submit(cwd, packets[1], "lost_ack") == 75
        checkpoints.append(verify(cwd, 5, packets[1]["state"]))
        replay = restart(exe, stream, 5)
        assert replay == packets[1] and submit(cwd, replay) == "replayed"
        checkpoints.append(verify(cwd, 5, packets[1]["state"]))
        race = compete(cwd, packets[2])
        assert race == ["committed", "replayed"]
        assert submit(cwd, packets[0]) == "replayed"
        altered = copy.deepcopy(packets[1])
        altered["context"][3] = altered["candidate"]["context"][3] = "different event"
        assert submit(cwd, altered) == "conflict"
        checkpoints.append(verify(cwd, 6, packets[2]["state"]))
    # Fresh negative control. All sources, including the admission record, now agree on the wrong event.
    with tempfile.TemporaryDirectory(dir=D) as path:
        cwd = Path(path)
        plan["events"][1] = digest(altered_input)
        assert submit(cwd, plan, "init") == "initialized"
        assert submit(cwd, packets[0]) == "committed"
        assert submit(cwd, aligned_error) == "committed"
        assert aligned_error["state"] != packets[1]["state"]
        assert verify(cwd, 5, aligned_error["state"]) == 2
    assert checkpoints == [0, 0, 1, 2, 2, 3]
    return dict(effect_counts=checkpoints, interrupts=["after_mass", "before_commit", "after_commit"],
                replayed_from_input=[4, 5], competing=race, old_record_idempotent=True,
                rejected=["wrong origin","mismatch","wrong predecessor","conflict","not requested"],
                common_event_rejected_by_original_plan=True, common_event_accepted_by_changed_plan=True)
