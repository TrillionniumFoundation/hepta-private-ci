"""Consistency checks for the two-repository arithmetic and utility evidence."""
from datetime import datetime
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from evidence_followup import join,read
from history_20h import history,check

ROOT = Path(__file__).resolve().parent
HEPTA = "cb1b234f3035be92a037964b35a05c4a87fee6a0"
CHAIN = "1f1275b2f37bca47af339f44ae5adbd4b24ba556"
OTHER = {"calc_outcome","calc_credit","calc_external","calc_settle","calc_pool"}


def audit(receipt,folder):
    paths = {row["file"]:row for row in receipt["files"]}
    check(receipt["verified"]==len(paths)==14 and not receipt["production"] and not receipt["external_model"])
    check({k for k in paths if k in OTHER}==OTHER)
    check(sha256((ROOT/"calc_sources.json").read_bytes()).hexdigest()==receipt["sources_sha256"])
    out = {}
    for k,v in paths.items():
        check(k.startswith("calc_") and k.replace("_","").isalpha())
        raw = ((folder if k in OTHER else ROOT)/(k+".json")).read_bytes()
        check(sha256(raw).hexdigest()==v["archived_sha256"])
        check(v["digest_scope"]==("selection and counts" if k=="calc_edit" else "all bytes"))
        out[k] = json.loads(raw)
        check(not out[k].get("production") and not out[k].get("settlement"))
    return out


def arithmetic(m):
    s = m["calc_stream"]
    z = m["calc_outcome"]
    a = m["calc_sdk"]
    check(s["total"]==z["scores"] and len(a["batch_receipts"])==z["sdk_matches"]==8)
    check(sum(r[1] for r in a["counts"].values())==a["runners"] and sum(r[4] for r in a["counts"].values())==a["commands"])
    check(not s["passed"] and not m["calc_match"]["passed"] and not m["calc_handoff"]["passed"])
    check(s["total"]["shared"][1:5]==m["calc_match"]["panels"]["requested"]["scores"]["rotate0"])
    q = m["calc_wire"]
    check(q["passed"] and all(v["withdrawal"]==s["source_drop_checks"] for v in q["modes"].values()))
    c = m["calc_credit"]
    check(c["requests"]==s["total"]["shared"][0])
    credits = [sum(F(x) for x in col) for col in zip(*c["by_source"],strict=True)]
    check(credits==[s["total"]["shared"][i]-s["total"]["local"][i] for i in (3,4)])
    u = m["calc_handoff"]["tables"]["0"]["shared"][0]
    check(u[1][1]==s["total"]["shared"][3])
    check(not m["calc_edit"]["passed"] and m["calc_edit"]["scores"]["selected"]["nearest"]["correct"]==s["total"]["combined"][3])
    return dict(sdk=[a["runners"],a["commands"]],credit=list(map(int,credits)),with_teacher_then_without=[u[1][1],u[0][1]],
                bytes=[q["modes"][k]["actual"] for k in ("all","width","1024","4096")])


def transfer(m):
    a,b,c = m["calc_transfer"],m["calc_external"],m["calc_actions"]
    full = b["panels"]["all"]["scores"]
    check(all(full[k]==v["correct"] for k,v in a["full"]["methods"].items()))
    check(a["transfer"] and not a["expansion"] and b["simple_stronger"] and not c["passed"])
    for k,group in c["panels"].items():
        r = group["results"]
        check(r["base"]["hits"]==full["difference"] and group["oracle"]==b["any_arithmetic"])
        check(m["calc_settle"]["joint"]["raw"][k][15][0]==r["joint"]["receiver"])
    q = m["calc_replicate"]
    pool = m["calc_pool"]
    check(not q["passed"] and q["primary"]["new_agreement_possible"])
    check(min(q["primary"]["after"])<0 and q["primary"]["worst_surplus"]>0)
    check(pool["choices"]==[a["questions"]*12,q["n"]*24,q["n"]*3])
    for name,panel in q["panels"].items():
        for mask in (11,10,9,3):
            cost = pool["paths"]["cc"][name+"-"+str(mask)]
            check((cost["net"]+cost["audits"])*500==sum(panel["masks"][str(mask)]["net"]))
    check(F(pool["prior"][0]["sum"])<0 and pool["worst"]>0 and pool["capital"]>0)
    return dict(external=[full["write"],full["difference"]],heldout_n=q["n"],
        heldout_trained=[q["panels"][k]["masks"]["11"]["hits"] for k in ("source","reverse","shuffled")],
        fixed_works=False,conditional=pool["keep"],reserve_200=pool["capital"])


def report(folder,repos=()):
    timeline = join(join(read("commits_20h"),read("commits_after_20h")),read("commits_numeric"))
    check([row["tip"] for row in timeline]==[HEPTA,CHAIN])
    h = history(timeline,repos)
    span = (datetime.fromisoformat(h["last"])-datetime.fromisoformat(h["first"])).total_seconds()
    check(span>20*3600 and h["counts"]==[446,99])
    before,snap = read("scan161"),read("scan172")
    check(all(a["end"]==b["start"] and a["main"]==b["main"] for a,b in zip(before,snap,strict=True)))
    data = audit(read("calc_reproduced"),folder)
    return dict(history=h,through=[HEPTA,CHAIN],publication_seconds=int(span),reproduced=len(data),
                heads=[x["heads"] for x in snap],arithmetic=arithmetic(data),transfer=transfer(data),production=False)


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1]),sys.argv[2:]),sort_keys=True,separators=(",",":")))
