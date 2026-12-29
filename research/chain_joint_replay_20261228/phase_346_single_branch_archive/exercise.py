"""Run from a locked source checkout using python3 -IB exercise.py REPO."""
from pathlib import Path
from dataclasses import asdict
from collections import Counter
import json
import sys
import tempfile
import subprocess
import hashlib


def need(x, why):
    if not x:
        raise ValueError(why)


def rejected(fn, owner, problem):
    before = owner.inspect(RUN)
    try:
        fn()
    except BudgetError:
        need(before == owner.inspect(RUN), "refusal changed owner")
        return
    raise ValueError(problem)


def run(archive, directory, mode):
    path = directory / "owner.db"
    schedule = tuple(i % 4 for i in range(20))
    replay = Replay(archive, schedule)
    if mode == "early":
        owner = replay.start(path)
        outputs = []
        for i in range(20):
            old = replay.current(owner, i)
            nxt, word = replay.emit(owner, i, old)
            need(nxt.revision == 1 and len(word) == 4, "early")
            rejected(lambda: replay.emit(owner, i, old), owner, "early repeated")
            outputs.append(word.hex())
        q = owner.inspect(RUN)
        need(q["run"]["remaining"] == asdict(Cost(events=20, output_bytes=80)), "first budget")
        return dict(words=outputs, used=len(q["operations"]), rejected=20, seq=len(q["events"]))
    owner = BudgetOwner(path)
    if mode == "late":
        other = Replay(archive, tuple((j+1) % 4 for j in schedule))
        rejected(lambda: other.current(owner, 0), owner, "schedule")
        outputs = []
        for i, branch in enumerate(schedule):
            old = replay.current(owner, i)
            balances = owner.inspect(RUN)["run"]
            state = owner.restore(old, replay.binding(i)[0])
            need(state.epoch == old.epoch+1 and owner.inspect(RUN)["run"] == balances, "restore")
            rejected(lambda: replay.emit(owner, i, old, branch), owner, "expired")
            rejected(lambda: replay.emit(owner, i, state, (branch+1)%4), owner, "other choice")
            nxt, word = replay.emit(owner, i, state, branch)
            need(nxt.revision == 2 and len(word) == 4, "late")
            rejected(lambda: replay.emit(owner, i, state, branch), owner, "repeat")
            outputs.append(word.hex())
        return dict(words=outputs, used=len(owner.inspect(RUN)["operations"]), rejected=61)
    if mode == "reopen":
        record = owner.inspect(RUN)
        need(len(record["processes"]) == 20, "process count")
        for proc in record["processes"]:
            i = int(proc["process_id"])
            need(proc["status"] == "stopped" and proc["state_digest"] == replay.state(i, 2), "terminal")
            need(proc["epoch"] == 1 and proc["revision"] == 2, "generation")
            rejected(lambda: replay.current(owner, i), owner, "not stopped")
        need(record["run"]["remaining"] == asdict(Cost()), "final budget")
        need(record["run"]["used_operations"] == len(record["operations"]) == 40, "operation count")
        for row in record["operations"]:
            ticket = row["ticket"]
            i = int(row["process_id"])
            rev = ticket["frontier"]["revision"]
            need(ticket["cost"] == asdict(WORD) and rev in (1, 2), "reservation")
            need(row["result_digest"] == replay.state(i, rev), "result")
            need(ticket["action"] == replay.binding(i)[1][rev-1], "action")
        events = Counter(e["kind"] for e in record["events"])
        need(events == dict(create_run=1, register=20, admit=40, complete=40, restore=20), "event count")
        need([e["sequence"] for e in record["events"]] == list(range(1,122)), "order")
        return dict(rejected=20, outcomes=Counter(x["outcome"] for x in record["operations"]),
                    events=events, remaining=record["run"]["remaining"], record=record)
    if mode == "pending":
        hold = replay.start(directory / "pending.db")
        f = replay.current(hold, 0)
        hold.admit(f, "word.0.0", "early", WORD)
        return dict(used=hold.inspect(RUN)["run"]["used_operations"])
    if mode == "check_pending":
        hold = BudgetOwner(directory / "pending.db")
        rejected(lambda: replay.current(hold, 0), hold, "pending should not emit")
        q = hold.inspect(RUN)
        need(q["run"]["remaining"] == asdict(Cost(events=39, output_bytes=156)), "pending retained")
        need(q["operations"][0]["outcome"]=="pending" and len(q["operations"]) == 1, "unconfirmed")
        return dict(rejected=1, reserved_events=1, reserved_bytes=4, outputs=0)
    raise ValueError("mode")


def exercise(src, output):
    with tempfile.TemporaryDirectory(prefix="one-branch-",dir=output) as tmp:
        phases = {}
        for name in ("early", "late", "reopen", "pending", "check_pending"):
            opt = "-IBO" if sys.flags.optimize else "-IB"
            p = subprocess.run([sys.executable, opt, str(Path(__file__).resolve()), str(src), tmp, name],
                               capture_output=True, timeout=120)
            if p.returncode:
                raise RuntimeError(p.stderr.decode()[-480:])
            phases[name] = json.loads(p.stdout)
        record = phases["reopen"].pop("record")
        archive = src / "hia_budget_chain_20261229"
        table = json.loads((archive / "inputs/HIA_CASE_MAP.json").read_bytes())
        need(len(table) == 20, "plans")
        for i,row in enumerate(table):
            early = bytes.fromhex(phases["early"]["words"][i])
            late = bytes.fromhex(phases["late"]["words"][i])
            need(len(early) == len(late) == 4, "encoding")
            need(int.from_bytes(early, "little") == row["early_returned_carry"], "map carry")
            need(int.from_bytes(late, "little") == row["late_returned"][i%4], "map choice")
        return dict(phases=phases, selection="i%4", selected_paths=20, output_bytes=160,
                    independent_process_calls=5, ledger=record, new_native_calls=0,
                    new_model_calls=0, adoption=False, production=False)


if __name__ == "__main__":
    if len(sys.argv) == 4:
        src = Path(sys.argv[1]).resolve(strict=True)
        sys.path[:0] = [str(Path(__file__).resolve().parent), str(src)]
        from observe import Replay, Cost, BudgetOwner, BudgetError, RUN, WORD
        result = run(src / "hia_budget_chain_20261229", Path(sys.argv[2]), sys.argv[3])
    else:
        src = Path(sys.argv[1]).resolve(strict=True) / "experiments/multimodal_output_portfolio"
        result = exercise(src, Path.cwd())
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
