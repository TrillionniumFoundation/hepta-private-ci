"""Extend only the four affected 2025 cases using verified first-week masks."""
from pathlib import Path
import sys
import tempfile

from day_wealth import Evidence, probabilities
from day_wealth_extend import mask, path
from day_wealth_review import join
from delay_cycle import choose_actions, locks, parse
from delay_stream import Kernel, check, inputs, wire
from spring_choose import SITES, period, read


def run(center,wealth,ab,c,pre):
    k=Kernel(center)
    e=Evidence(wealth)
    original=join()
    prior=locks()
    prefix=read("spring_pre.json")
    cases={}
    for n,fitted,visible,data,_ in inputs(ab,c):
        site,y=n.rsplit("-",1)
        if y!="2025":
            continue
        check(site in SITES)
        _,meta=period(site,"pre",pre)
        check(meta==read("spring_lock.json")["sites"][site]["b"])
        name=site+"-2026A"
        raw=(pre/(site+"-202601.csv")).read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            (folder/(name+".csv")).write_bytes(raw)
            archive=mask(folder,site,2025,{name:prefix[site+"-202601.csv"]})
        a,b=[parse(ab/(n+t+".csv"),site,2025,t)[0] for t in "AB"]
        forecast=probabilities(a+b,visible)
        moves=choose_actions(k,fitted,visible)
        pick=prior["cases"][n]["search"]["M"]["result"]
        row={"mask":len(archive),"tests":{}}
        for key,p,q in [("M_over_L","auto","auto.28.16"),("M_over_E",pick["E"],"auto.28.16"),
                        ("H_over_E",pick["E"],pick["H"]),("probability","auto",None)]:
            report=original["cases"][n]["panel"][key]
            row["tests"][key]=path(e,visible,data,archive,moves[p],moves.get(q),forecast,report)
        cases[n]=row
    check(len(cases)==4)
    return dict(cases=cases,daywealth=e.calls,daycenter=k.calls)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
