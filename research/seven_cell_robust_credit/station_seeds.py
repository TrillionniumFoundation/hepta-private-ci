"""Replay 64 fixed streams against the same history. Online weights never use the realized coin."""
import json
from pathlib import Path
import sys
import numpy as np
from sense_prepare import HERE,check,digest,pin
from station_data import public
from station_online import ACTION,SEED
from year_clock import outcome

COUNT = 64


def run(mode,repo,path):
    original = HERE/("station_stream_"+mode+".json")
    report = json.loads(original.read_bytes())["trial"]
    r = json.loads((HERE/("station_replay_"+mode+".json")).read_bytes())
    check(mode in ("B","C") and digest(original)==r["trial"],"replay")
    values = public(repo,int(mode=="C"))
    raw = (path/"issued").read_bytes()
    check(pin(raw)==report["actions"],"orders")
    n = r["points"]
    stream = np.asarray(list(ACTION.iter_unpack(raw)),dtype=np.int64).reshape(n,7,8)
    levels = stream[:,:,1]
    base = stream[:,:,3]
    gain = np.zeros((n,7),dtype=np.int64)
    for j,x in enumerate(zip(*values,strict=True)):
        scale = max(1,sorted(abs(x[i]-x[i-1]) for i in range(1,168))[83])
        gain[:,j] = [outcome(*x[t-1:t+2],scale)[2] for t in range(report["start"],len(values)-1)]
    coins = np.empty((n,COUNT,7),dtype=np.uint16)
    for i in range(COUNT):
        coins[:,i] = (np.random.PCG64(SEED+i).random_raw(n*7)&4095).reshape(n,7)
    check(np.array_equal(coins[:,0],stream[:,:,2]),"random source")
    # Alternate balance sheet. Debit the actual difference immediately in this retrospective
    # replay, but remove the as-yet-unknown difference and its worst-case liability before choosing.
    cash = np.full((COUNT,7),4096,dtype=np.int64)
    min_seen = cash.copy()
    pending = np.zeros_like(cash)
    withhold = np.zeros_like(cash)
    changes = np.zeros_like(cash)
    attempted = np.zeros_like(cash)
    blocks = np.zeros_like(cash)
    for t in range(n):
        proposal = (coins[t]<levels[t]).astype(np.int64)
        old = base[t]
        request = proposal-old
        available = cash-pending-withhold
        need = np.maximum(1088*request,-960*request)
        accept = available>=need
        delta = request*accept
        withhold = need*accept
        pending = delta*gain[t]
        cash += pending
        min_seen = np.minimum(min_seen,cash)
        attempted += request*gain[t]
        changes += delta!=0
        blocks += ~accept
        check(np.all(available>=0) and np.array_equal((delta+old)[0],stream[t,:,5]),"realized action")
        check(np.array_equal((available-withhold)[0],stream[t,:,7]),"live balance")
    check(np.all(min_seen>=0),"floor")
    relative = cash-4096
    check(relative[0].tolist()==[d["relative"] for d in report["reports"]],"net")
    check(blocks[0].tolist()==[d["interceptions"] for d in report["reports"]],"blocks")
    check(np.all(changes[0]==[d["changes"] for d in r["saturation"]]),"change")
    def describe(table):
        total = table.sum(axis=1)
        return dict(values=total.tolist(),min=int(total.min()),max=int(total.max()),
                    positive=int((total>0).sum()),sum=int(total.sum()),
                    by_column_positive=(table>0).sum(axis=0).tolist())
    return dict(code=digest(Path(__file__)),trial=digest(original),n=COUNT,start=SEED,
                proposal=describe(attempted),actual=describe(relative),minimum=int(min_seen.min()),
                changes=[int(changes.sum(1).min()),int(changes.sum(1).max())],
                blocks=[int(blocks.sum(1).min()),int(blocks.sum(1).max())])


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
