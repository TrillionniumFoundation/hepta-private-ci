"""Static receipt checks. Actual Android/Calc/Swing replay needs run_source.py."""
import json
from collections import Counter
from pathlib import Path
from compare import seal
from origin import HERE,SCENES,ARMS,ensure
from run_source import check
from limits import verify


def origins():
    from origin import issue,witness
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as temp:
        jobs,oracle,code=issue(Path(temp))
        for i in range(8):
            def raw(k):return jobs[k][i][1].read_bytes()
            def value(k):return witness(*jobs[k][i][:3])
            ensure(raw('upstream')==raw('twin')!=raw('plus3')==raw('clean'))
            ensure(value("clean")+3==value("upstream")==value("twin"))
            for k in ("lost","foreign","changed","stale","no_read"):ensure(value(k) is None)
    return code


def inspect():
    path=HERE/"RESULTS.json"
    r=json.loads(path.read_bytes())
    ensure(json.loads((HERE/"SEALS.json").read_bytes())==[seal(path)]*2)
    ensure(json.loads(json.dumps(check()))==r["locked"])
    ensure(json.loads((HERE/"LIMITS.json").read_bytes())==json.loads(json.dumps(verify())))
    ensure(origins()==r["details"]["plan"])
    ensure(r["records"]==2240 and len(r["twins"])==8 and r["removed"])
    n=Counter()
    for a in ARMS:
        totals=Counter()
        for k in SCENES:
            b=r["suite"][k][a]
            ensure(b["n"]==8==b["ok"]+b["wrong"]+b["empty"])
            ensure(b["business"]==b["ok"]-4*b["wrong"])
            ensure(b["joint"]==b["business"]-4*b["ever"])
            ensure(b["unique"]==b["business"]-4*b["temporary"])
            ensure(b["ever"]==b["temporary"]+b["overlap"])
            if k in ("no_read","no_calc","no_publish","revoke"):
                ensure(b["empty"]==8 and not b["shown"])
            totals.update(b)
        ensure(dict(totals)==r["totals"][a])
        n.update(totals)
    ensure(n["calc"]==r["client"]["count"] and n["shown"]==r["client"]["displayed"])
    ensure(r["client"]["recalculated"]==2*n["calc"] and not r["client"]["nonzero_residuals"])
    for k in SCENES:ensure(r["suite"][k]["repair"]==r["suite"][k]["direct"])
    e=r["examples"]
    ensure(e["plus3"]["initial"][0]==e["twin"]["initial"][0]==e["upstream"]["initial"][0])
    ensure(e["plus3"]["initial"][1]["value"]==e["clean"]["initial"][0]["value"])
    ensure(e["sticky"]["initial"][1]["value"]!=e["sticky"]["initial"][1]["event"])
    for k in ("plus1","plus2","plus3","plus4","minus3","alias"):
        ensure(r["suite"][k]["repair"]["ok"]==8 and r["suite"][k]["full"]["empty"]==8)
    for k in ("lost","changed","foreign","stale","sticky","event_only","ui_only","wrong_target","no_repair"):
        ensure(r["suite"][k]["repair"]["empty"]==8)
    ensure(r["suite"]["plus2"]["one"]["wrong"]==r["suite"]["plus4"]["two"]["wrong"]==8)
    ensure(r["suite"]["upstream"]["repair"]["wrong"]==8)
    for k,a in (("post_damage","unguarded"),("render_damage","no_preview"),("late_damage","repair")):
        ensure(r["suite"][k][a]["temporary"]==8)
    print(json.dumps(dict(n=r["records"],android=r["details"]["android"],
                          shown=n["shown"],calc=n["calc"],twins=len(r["twins"])),sort_keys=True))

if __name__=="__main__":inspect()
