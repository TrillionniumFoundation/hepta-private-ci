from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_purchase.run import HERE as PURCHASE, lock as purchase_lock
from ..direct_flight_visibility.run import HERE as FARE, lock as fare_lock
from ..direct_flight_witness.run import HERE as PRIOR, lock as prior_lock
from ..direct_flight_synergy.run import HERE as SYNERGY, lock as synergy_lock
from ..direct_flight_half.run import HERE as HALF, lock as half_lock
from ..direct_flight_hint.run import HERE as HIST,lock as history_lock
from ..direct_flight_hintcode.run import HERE as SHORT,lock as short_lock
from ..direct_flight_links.run import HERE as LOGICAL,lock as graph_lock
from ..direct_flight_phase.run import HERE as PHASE,lock as phase_lock
from ..direct_flight_carry.run import HERE as SUPPORT,lock as support_lock
from ..direct_flight_mesh.run import HERE as MESH,lock as mesh_lock
from ..direct_flight_withdraw.run import HERE as REMOVED,lock as removal_lock
from ..direct_flight_cooperate.run import HERE as CUBE,lock as cube_lock
from ..direct_flight_monotone.run import HERE as FIXED,lock as fixed_lock
from ..direct_flight_deadline.run import HERE as CALENDAR, lock as calendar_lock
from ..direct_flight_finalize.run import HERE as TARGET,lock as target_lock
from ..direct_flight_windowcode.run import HERE as RANKED,lock as ranked_lock
from ..direct_flight_shortcut.run import HERE as SHORTCUT,lock as shortcut_lock
from ..direct_flight_ordinal.run import HERE as PRIOR_TABLE,lock as table_lock
from .experiment import perform
import gc

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "run.py", "experiment.py", "cache.py","batches.py","test_cache.py",
         "../direct_flight_ordinal/source.json","../direct_flight_ordinal/results.json",
         "../direct_flight_shortcut/source.json","../direct_flight_shortcut/results.json",
         "../direct_flight_windowcode/source.json","../direct_flight_windowcode/results.json",
         "../direct_flight_finalize/source.json","../direct_flight_finalize/results.json",
         "../direct_flight_finalize/end.py","../direct_flight_deadline/retire.py",
         "../direct_flight_deadline/source.json","../direct_flight_deadline/results.json",
         "../direct_flight_period/rollout.py",
         "../direct_flight_monotone/results.json","../direct_flight_monotone/source.json",
         "../direct_flight_cooperate/results.json","../direct_flight_cooperate/source.json",
         "../direct_flight_withdraw/results.json","../direct_flight_withdraw/source.json",
         "../direct_flight_mesh/results.json","../direct_flight_mesh/source.json",
         "../direct_flight_links/results.json","../direct_flight_links/source.json",
         "../direct_flight_phase/results.json","../direct_flight_carry/results.json",
         "../direct_flight_carry/source.json","../direct_flight_ipc/workers.py",
         "../direct_flight_ipc/channel.py","../direct_flight_socket/protocol.py",
         "../direct_flight_fused/channel.py","../direct_flight_delta/codec.py",
         "../direct_flight_credit/replay.py","../direct_flight_stream/state.py",
         "../direct_flight_stream/wire.py","../direct_flight_graph/wire.py",
         "../direct_flight_mux/code.py",
         "../direct_flight_hint/results.json","../direct_flight_hint/source.json",
         "../direct_flight_hintcode/results.json","../direct_flight_hintcode/source.json",
         "../direct_flight_half/results.json", "../direct_flight_half/source.json",
         "../direct_flight_synergy/results.json", "../direct_flight_synergy/source.json",
         "../direct_flight_meter/codec.py", "../direct_flight_bucket/bucket.py",
         "../direct_flight_carry/codec.py", "../direct_flight_grant/grant.py",
         "../direct_flight_witness/selection.json", "../direct_flight_witness/source.json",
         "../direct_flight_evidence/evidence.py",
         "../direct_flight_visibility/source.json", "../direct_flight_visibility/selection.json",
         "../direct_flight_purchase/source.json", "../direct_flight_purchase/selection.json",
         "../direct_flight_retry/source.json", "../direct_flight_retry/selection.json")


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo, order, clock_path):
    source = lock()
    check(source == json.loads((HERE/"source.json").read_bytes()) and
          order in ("0", "1"), "lock")
    t = tick()
    dependencies()
    base = json.loads((RETRY/"selection.json").read_bytes())
    check(base["source"] == retry_lock(), "base")
    prices = json.loads((PURCHASE/"selection.json").read_bytes())
    check(prices["source"] == purchase_lock(), "prices")
    fare = json.loads((FARE/"selection.json").read_bytes())
    check(fare["source"] == fare_lock(), "historical prices")
    witness = json.loads((PRIOR/"selection.json").read_bytes())
    check(witness["source"] == prior_lock(), "witness")
    synergy = json.loads((SYNERGY/"results.json").read_bytes())
    check(synergy["source"] == synergy_lock() and synergy["previous"]==digest(witness),"prior supports")
    previous = json.loads((HALF/"results.json").read_bytes())
    check(previous["source"]==half_lock() and previous["comparison"]==digest(synergy),"previous replay")
    archive = json.loads((HIST/"results.json").read_bytes())
    coded = json.loads((SHORT/"results.json").read_bytes())
    check(archive["source"]==history_lock() and coded["source"]==short_lock()
          and coded["hint"]==digest(archive),"prior service")
    archive2 = json.loads((LOGICAL/"results.json").read_bytes())
    phase = json.loads((PHASE/"results.json").read_bytes())
    carry = json.loads((SUPPORT/"results.json").read_bytes())
    check(archive2["source"]==graph_lock() and archive2["short"]==digest(coded),"logical")
    check(phase["source"]==phase_lock() and carry["source"]==support_lock(),"protocol")
    mesh = json.loads((MESH/"results.json").read_bytes())
    check(mesh["source"]==mesh_lock() and mesh["logical"]==digest(archive2)
          and mesh["phase"]==digest(phase) and mesh["carry"]==digest(carry),"eight processes")
    removed = json.loads((REMOVED/"results.json").read_bytes())
    check(removed["source"]==removal_lock() and removed["mesh"]==digest(mesh),"removal")
    cube = json.loads((CUBE/"results.json").read_bytes())
    check(cube["source"]==cube_lock() and cube["removed"]==digest(removed),"supply")
    fixed = json.loads((FIXED/"results.json").read_bytes())
    check(fixed["source"]==fixed_lock() and fixed["cube"]==digest(cube),"matching")
    calendar = json.loads((CALENDAR/"results.json").read_bytes())
    check(calendar["source"]==calendar_lock() and calendar["fixed"]==digest(fixed),"calendar")
    target = json.loads((TARGET/"results.json").read_bytes())
    check(target["source"]==target_lock() and target["calendar"]==digest(calendar),"final control")
    ranked = json.loads((RANKED/"results.json").read_bytes())
    check(ranked["source"]==ranked_lock() and ranked["target"]==digest(target),"price control")
    shortcut = json.loads((SHORTCUT/"results.json").read_bytes())
    check(shortcut["source"]==shortcut_lock() and shortcut["ranked"]==digest(ranked),"same controls")
    prior_table = json.loads((PRIOR_TABLE/"results.json").read_bytes())
    check(prior_table["source"]==table_lock() and prior_table["shortcut"]==digest(shortcut),"table audit")
    reverse = bool(int(order))
    times = dict(reverse=int(reverse),units="ns [wall,cpu]")
    out = dict(source=source,mesh=digest(mesh),fixed=digest(fixed),calendar=digest(calendar),target=digest(target),ranked=digest(ranked),shortcut=digest(shortcut),table=digest(prior_table))
    for name in ("original","exchanged"):
        clock = {}
        src = provider(repo,name,reverse,False,clock.setdefault("harness",{}))
        before = mesh[name]
        observed = perform(src,reverse,clock,base[name]["observed"],prices[name]["observed"],
                           before["observed"],fixed[name]["observed"],cube[name]["observed"],target[name]["observed"])
        for panel,control in zip(observed["panels"],ranked[name]["observed"]["panels"],strict=True):
            check(panel["pre_exercise"]==control["pre_exercise"],"same exercise outcomes")
            for key,cases in panel["methods"].items():
                for mode,row in cases.items():
                    basis = control["methods"][key][mode]
                    check(all(row[k]==basis[k] for k in ("old","record","saved")),"same bill")
                    check(row["frames"]==basis["fields"]["frames"] and
                          row["prices"]==basis["fields"]["quotes"] and
                          row["mixed"]==basis["fields"]["mixed"],"identical schedule")
        check(observed==prior_table[name]["observed"],"same billed observations")
        physical = src.accounting()
        physical["total_calls"] = physical["calls"]+before["observed"]["replay_calls"]
        physical["total_scans"] = physical["scans"]+before["observed"]["replay_scans"]
        check(physical==before["physical"],"paid replay only")
        out[name] = dict(observed=observed,physical=physical)
        times[name] = {k:clock[k] for k in ("panels","rollout","pricing")}
    c = tick()
    unreachable = gc.collect()
    times["final_cleanup"] = [*elapsed(c),unreachable]
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
