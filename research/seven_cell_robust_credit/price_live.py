"""Start separated fixed test hosts and aggregate only after every mode completes."""
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from price_peer import HERE, MODES, PIN
from seven_roles import check,encode,names,pin
from stream_votes import load


def quantiles(values):
    ordered=sorted(values)
    return [ordered[math.ceil(len(ordered)*p/100)-1] for p in (50,95)]


def summarize(raw):
    check(raw["package"]==PIN,"bundle")
    meta=load(HERE/"seven_live_predictions.json")
    result={k:v for k,v in raw.items() if k!="modes"}
    totals={}
    for mode in MODES:
        outcome=raw["modes"][mode]
        check(outcome["predictions"]==meta["predictions"] and outcome["orders"]==meta["orders"],"paid replay")
        rows=outcome["rows"]
        check(len(rows)==84,"task count")
        purchases,rounds,amount,sent,received=[sum(x[k] for x in rows) for k in range(5)]
        check(purchases==36 and sent+received==13*84+6*rounds+amount,"traffic")
        check(load(HERE/"batch_price_runs.json")["combined"]["4"][mode]==
              [amount,rounds,4*(rounds+amount)],"expected cost")
        totals[mode]=dict(calls=outcome["calls"],predictions=outcome["predictions"],orders=outcome["orders"],
               tasks=len(rows),purchases=purchases,rounds=rounds,paid_bytes=amount,peer_sent=sent,
               peer_received=received,wire=sent+received,all_ns=quantiles([r[5] for r in rows]),
               paid_after_ack_ns=quantiles([r[6] for r in rows if r[0]]))
    return dict(**result,summary=totals,records=pin(encode(raw)),code=pin(Path(__file__).read_bytes()))


def main(crate,library,visible,store,detail):
    meta=load(HERE/"seven_live_predictions.json")
    check(pin(visible.read_bytes())==meta["visible"] and pin(store.read_bytes())==meta["store"],"inputs")
    table=load(store)
    with tempfile.TemporaryDirectory(prefix="hs-") as tmp:
        root=Path(tmp).resolve()
        payload=bytes(b for name in names for row in table[name] for b in row)
        check(len(payload)==1428,"public table")
        with (root/"public-store.bin").open("xb") as f:
            f.write(payload)
        process=subprocess.Popen([sys.executable,"-B",HERE/"price_peer.py",library,root,visible,detail])
        start=time.monotonic()
        while not all((root/mode).is_socket() for mode in MODES):
            check(process.poll() is None and time.monotonic()-start<30,"order peer")
            time.sleep(0.05)
        env=dict(os.environ,HEPTA_TEST_PAID_HOST=str(root))
        trial=subprocess.run(["just","test","-p","codex-hepta-agentd","--locked"],cwd=crate,env=env,
                             stdout=sys.stderr,stderr=sys.stderr)
        status=process.wait(timeout=125)
        check(trial.returncode==0 and status==0,"host or peer failure")
        return summarize(load(detail))


if __name__=="__main__":
    print(encode(main(*(Path(v).resolve() for v in sys.argv[1:]))).decode(),end="")
