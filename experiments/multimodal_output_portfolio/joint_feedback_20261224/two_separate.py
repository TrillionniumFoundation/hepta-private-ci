"""The same transformed mixture test with two independent pair fractions."""
from two_pair import (np,torch,time,read,check_sources,initialize,digest,dump,Law,Book,Pairs,Path)
from fluid_separate import comparison, require


@torch.no_grad()
def run():
    out=Path("two-separation.json")
    require(not out.exists(),"fresh")
    begin=time.monotonic()
    net,panel,_=initialize(False)
    book=Book(net,panel,Law(panel.tree))
    frozen=read("two-training.json")
    check_sources(frozen)
    rows=[]
    for i,item in enumerate(frozen["reports"]):
        report=comparison(Pairs(book,i),item)
        rows.append(report)
        print(i,report["separation"],report["proof"]["linear"],time.monotonic()-begin,flush=True)
    files=("two-training.json","two_pair.py","two_separate.py","fluid_separate.py","fluid.py","TWO_PAIR.md")
    dump(out,dict(reports=rows,sources={k:digest(k) for k in files},seconds=time.monotonic()-begin))


if __name__=="__main__":
    run()
