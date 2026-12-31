"""Restore historical question fingerprints without a candidate or answer file."""
from pathlib import Path
import sys,types,tempfile,ast,re
from itertools import product
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import E,verified,previous,sha,need,pack,display,paths,json
from quantity_external import history,assembly,protocol
from quantity_bridge import verify,boundaries
from quantity_chain import tests

def old(w):
    previous(w)
    private,_=paths(w)
    private.mkdir(mode=0o700,parents=True,exist_ok=True)
    # Use the unchanged previous algorithm with local scratch storage only.
    tf=history.tempfile
    try:
        history.tempfile=types.SimpleNamespace(TemporaryDirectory=lambda **kw:tempfile.TemporaryDirectory(dir=private))
        past,_=history.restore(w)
    finally:history.tempfile=tf
    need(len(past)==14870)
    groups={"earlier":dict(count=len(past),digest=sha(pack(past)))}
    def add(name,items):
        items=list(items)
        need(all(type(x) is str for x in items))
        groups[name]=dict(count=len(items),digest=sha(pack(items)))
        past.extend(items)
    for group in ["primary","challenge"]:
        src,area=protocol.paths(w,group)
        raws=[]
        for spec in protocol.sources(group):
            items=assembly.rows(w,spec,protocol.read_blob(src,spec))
            for rec in items:
                t=assembly.question(rec)
                if type(t) is str:raws.append(t)
                if rec.get("question")!=t and type(rec.get("question")) is str:raws.append(rec["question"])
        add(group,raws)
        meta=json.loads((E/"quantity_external"/(group.upper()+"_PANEL.json")).read_bytes())
        add(group+"_released",json.loads(verified(area/"heldout.json",meta["questions"])))
    literal=set()
    for pkg in ("quantity_external","quantity_bridge","quantity_chain","quantity_tal"):
        for f in sorted((E/pkg).glob("*.py")):
            if pkg=="quantity_tal" and f.name not in ("fixed.py","acquire.py","prior.py","prepare.py","audit.py","predict.py","assess.py","smoke.py"):continue
            for node in ast.walk(ast.parse(f.read_bytes())):
                if not isinstance(node,ast.Constant) or type(node.value) is not str:continue
                s=node.value
                if 6<=len(s)<=1400 and re.search("[0-9]",s) and re.search("[一-龥]",s):literal.add(s)
    add("code_strings",sorted(literal))
    add("bridge_generated",[q for _,q,_ in verify.examples()]+[q for q in verify.BAD if q])
    add("core_and_suffix",(s+tail for _,s,_ in boundaries.probes()
                           for tail in ("","为何","是几","的两倍","的相反数","的倒数")))
    add("ordered_pairs",(tests.sentence(s,[i,j]) for _,s,_ in tests.cores() for i,j in product(tests.OPS,repeat=2)))
    series=[f"等差数列第2项与第5项的和为{2*a+5*d}，公差为{d}，求第8项"
            for a,d in product(range(1,5),range(-2,3))]
    for a,d in product([1,4],[-2,0,2]):
        t=f"等差数列第2项与第5项的和为{2*a+5*d}，"
        series.extend([t+f"公差为{d}，求首项",t+f"首项为{a}，求公差"])
    series.extend([f"等比数列第1项与第2项之和为{a*(1+d)}，首项为{a}，求公比"
                   for a,d in product([1,4],[-2,1,2])])
    add("series",(tests.sentence(s,[op]) for s in series for op in tests.OPS))
    return past,dict(count=len(past),groups=groups,digest=sha(pack(past)))

if __name__=="__main__":
    print(display(old(Path(sys.argv[1]).resolve())[1]).decode(),end="")
