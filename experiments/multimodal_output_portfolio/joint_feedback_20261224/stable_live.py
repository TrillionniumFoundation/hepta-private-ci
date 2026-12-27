"""Real compacted batches with text preservation checked against the original forced delivery."""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np
import torch
from audience_bank import load
from audience_data import read, dates
from audience_live import Stream, decode_text
from av_data import digest, dump, weights
from debit import UNIT
from exit_eval import support
from exit_fit import keys, LABELS
from exit_live import sample
from exit_tree import POLICY, propose
from native_debit import bind as debit, ELF as DEBIT
from resource_opt import require
from stable import stable, workload
from stable_eval import lock
from stable_guard import gate, postpone, schedule_limit, verify_profile

ROOT = Path(__file__).resolve().parent
ELF = "aa68a813bf5b7e4659d2d15257c4503539f6b03703a609d1f86eb2e82adaeb11"


def bind(path):
    m = json.loads((ROOT/"stable-build.json").read_bytes())
    cases = (json.dumps(workload(), separators=(",", ":"))+"\n").encode()
    require(m["core_admitted"] and not m["adopted"] and m["backend"] == "hia-direct"
            and not m["llvm"] and not m["external_assembler"]
            and [r["claim"] for r in m["checks"] if r["status"] == "proved"] ==
            ["core_admission", "encoding_check", "lowering_refinement"]
            and m["shared"] == ELF == digest(path) and m["bytes"] == path.stat().st_size
            and m["source"] == digest(ROOT/"stable.hia")
            and m["workload"] == sha256(cases).hexdigest(), "stable binary")
    lib = ctypes.CDLL(str(path.resolve()))
    fn = lib.stable
    fn.argtypes = [ctypes.c_uint32]*3
    fn.restype = ctypes.c_uint32
    require(digest(path) == ELF, "changed")
    return fn


def validate(fn):
    cnt = 0
    def see(a, b, c):
        nonlocal cnt
        require(fn(a, b, c) == stable(a, b, c), "threshold")
        cnt += 1
    for row in workload()["cases"]:
        see(*row["arguments"])
    rng = np.random.default_rng(887600)
    for a, b, c in rng.integers(0, 2**32, size=(8192, 3)).tolist():
        see(a, b, c)
    for v in rng.integers(0, UNIT, size=8192).tolist():
        for a in (UNIT-v-1, UNIT-v):
            for b in (4*v+3, 4*v+4, 4*v+5):
                see(a, b, v)
    return cnt


def run(root, bill, guard):
    torch.set_num_threads(1)
    rules = lock()
    book = json.loads(Path("stable-results.json").read_bytes())
    require(all(digest(k) == v for k, v in book["sources"].items()), "outer pricing")
    stage = "outer"
    d = load(root, stage)
    x = read(root, stage)["x"]
    n, w = len(x), weights(d["ids"])
    pathlog = json.loads(Path("audience-live.json").read_bytes())["panels"][stage]["models"]
    fn, pay = bind(guard), debit(bill)
    unit_tests = validate(fn)
    calls, paid = 0, 0
    def native(*args):
        nonlocal calls
        calls += 1
        return fn(*args)
    def charge(*args):
        nonlocal paid
        paid += 1
        return pay(*args)
    engine = Stream(root, charge)
    stats = {}
    rng = np.random.default_rng(119881)
    for name in LABELS:
        table = schedule_limit(engine.tables.get(name))
        def approve(t, history, policy, draft, amount, cash):
            if t == 3:
                return np.ones(len(draft), bool)
            requested = POLICY[policy, history << (2-t)] <= t
            ok = np.zeros(len(draft), bool)
            if requested.any():
                ok[requested] = gate(t, history[requested], draft[requested],
                    engine.prior, amount[requested, 0], cash[requested], table, native)
            return ok
        menu = sorted({k for option in rules.values() for rule in option[name].values()
                       for k, _ in support(rule)})
        log = {str(k): dict(rows=0, steps=0, gates=0, mismatches=0, paid=0, saved=0., seconds=0.,
                            content=0., delivery=[0]*4) for k in menu}
        for key in keys(name):
            path = root/"audience"/(stage+"-live-"+key+".npz")
            require(pathlog[key]["trace"] == digest(path), "snapshots")
            with np.load(path, allow_pickle=False) as z:
                target, receipts = z["out"], z["receipts"]
            _, safe, _ = verify_profile(target, receipts, d["dist"], d["lookup"][:, 4], table)
            when = postpone(safe)
            orders = {k: propose(d["dist"], k) for k in menu}
            approval = {k: when[np.arange(n), request] for k, request in orders.items()}
            for k in menu:
                log[str(k)]["saved"] += float(w @ np.array([1.5, .75, .25, 0.])[approval[k]])/len(keys(name))
            for deadline in range(4):
                for start in range(0, n, 96):
                    ix = slice(start, min(n, start+96))
                    for k in rng.permutation(menu).tolist():
                        before, fee = calls, paid
                        result, end, ledger, ns = sample(engine, key, x[ix], deadline, k, approve)
                        expected = approval[k][ix].clip(max=deadline)
                        mask = np.arange(4) <= end[:, None]
                        need = mask & (np.arange(4) >= orders[k][ix, None]) & (np.arange(4) < 3)
                        require(np.array_equal(end, expected) and calls-before == int(need.sum()) and
                                paid-fee == 4*mask.sum() and np.array_equal(ledger[mask], receipts[ix][mask])
                                and (ledger[~mask] == -1).all(), "timing, gate and budget")
                        err = float(abs(result-target[ix][np.arange(len(end)), end]).max())
                        mismatches = int((decode_text(result) != decode_text(target[ix, deadline])).sum())
                        require(err < 1.e-10 and mismatches == 0, "cut and exact text at forced deadline")
                        row = log[str(k)]
                        row["content"] = max(row["content"], err)
                        row["rows"] += len(end)
                        row["delivery"] = (np.array(row["delivery"])+np.bincount(end, minlength=4)).tolist()
                        row["steps"] += int(mask.sum())
                        row["seconds"] += ns*1.e-9
                        row["gates"] += calls-before
                        row["paid"] += paid-fee
                        row["mismatches"] += mismatches
        for fee in rules:
            for spec, policy in rules[fee][name].items():
                actual = sum(log[str(k)]["saved"]*p for k, p in support(policy))
                require(abs(actual-book["models"][fee][name]["measures"][spec]["saved"]) < 1.e-10,
                        "reported savings")
        stats[name] = log
        print(name, menu, calls, paid, flush=True)
    return dict(elf=ELF, debit=DEBIT, cases=unit_tests, gates=calls, paid=paid, rows=n, models=stats,
                sources={k: digest(k) for k in ("stable_live.py", "stable.py", "stable_guard.py",
                         "stable.hia", "stable-build.json", "exit_live.py", "stable-results.json",
                         "native_debit.py", "audience-live.json")})


if __name__ == "__main__":
    dump(Path("stable-live.json"), run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]), Path(sys.argv[2])))
