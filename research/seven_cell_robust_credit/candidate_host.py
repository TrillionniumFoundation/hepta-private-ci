"""Run the three Rust packages with one fixed HIA process. Linux only."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

from candidate_peer import HERE,MODES,PIN
from seven_roles import check,encode,names,pin
from stream_votes import load


def audit(raw):
    meta=load(HERE/"seven_live_predictions.json")
    check(raw["package"]==PIN and raw["loaded"]==21 and raw["text"]==57894,"package")
    check(raw["pair"]==load(HERE/"register_restart.json")["pre_format_test"]["runs"],"four stages")
    agreed=load(HERE/"batch_price_runs.json")["combined"]["4"]
    summary={}
    for mode in MODES:
        item=raw["modes"][mode]
        for k in ("orders","predictions"):
            check(item[k]==meta[k],k)
        rows=item["rows"]
        check(len(rows)==84,"all decisions")
        bought,rounds,paid,sent,received=[sum(row[k] for row in rows) for k in range(5)]
        check(bought==36 and sent+received==13*84+rounds-bought+paid,"transport")
        check([paid,rounds,4*(rounds+paid)]==agreed[mode],"forecast charge")
        summary[mode]=dict(tasks=84,bought=bought,rounds=rounds,paid=paid,wire=sent+received,calls=item["calls"])
    return dict(**{k:v for k,v in raw.items() if k!="modes"},modes=summary,
                detail_digest=pin(encode(raw)),orders=meta["orders"],predictions=meta["predictions"],
                fixture=True,production=False,code={p:pin((HERE/p).read_bytes()) for p in
                ("candidate_peer.py","candidate_host.py","pair_peer.py","price_peer.py","agentd_hia.py")})


def main(crate,library,visible,store):
    meta=load(HERE/"seven_live_predictions.json")
    check(pin(visible.read_bytes())==meta["visible"] and pin(store.read_bytes())==meta["store"],"inputs")
    plan=(HERE/"batch_price_lock.json").read_bytes()
    check(pin(plan)=="84aeb4a4388e9581fda06d52789f75f20f531cdabac3c694253097a24743c66e","price table")
    table=load(store)
    with tempfile.TemporaryDirectory(prefix="ha-") as tmp:
        root=Path(tmp).resolve()
        payload=bytes(b for name in names for row in table[name] for b in row)
        check(len(payload)==1428,"size")
        (root/"public-store.bin").write_bytes(payload)
        (root/"schedule.json").write_bytes(plan)
        detail=root/"result.json"
        peer=subprocess.Popen([sys.executable,"-B",HERE/"candidate_peer.py",library,root,visible,detail])
        start=time.monotonic()
        while not all((root/k).is_socket() for k in (*MODES,"scores","pair","finish")):
            check(peer.poll() is None and time.monotonic()-start<30,"peer")
            time.sleep(.04)
        env=dict(os.environ,HEPTA_TEST_PAID_HOST=str(root),HEPTA_TEST_PAID_PROTOCOL="shared-v1",
                 HEPTA_TEST_HIA_SCORE_SOCKET=str(root/"scores"),HEPTA_TEST_PAIR_EDIT="live",
                 HEPTA_TEST_PAIR_SOCKET=str(root/"pair"))
        for k in ("HEPTA_TEST_PAIR_PHASE","HEPTA_TEST_HIA_ORDER_SOCKET","HEPTA_TEST_PAID_BATCH"):
            env.pop(k,None)
        trial=subprocess.run(["just","test","-p","codex-hepta-neuron","-p","codex-hepta-agentd",
                              "-p","codex-hepta-learning-artifacts","--locked"],cwd=crate,env=env,
                             stdout=sys.stderr,stderr=sys.stderr)
        with socket.socket(socket.AF_UNIX) as done:
            done.connect(str(root/"finish"))
            done.sendall(b"D")
        status=peer.wait(timeout=30)
        check(trial.returncode==0 and status==0,"test host or numeric process")
        return audit(load(detail))


if __name__=="__main__":
    print(json.dumps(main(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
