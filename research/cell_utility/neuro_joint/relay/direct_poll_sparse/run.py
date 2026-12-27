from hashlib import sha256
from tempfile import TemporaryDirectory
import sys,json
from prefix import root,encoded
from ..direct_repeated.study import check
from ..direct_poll_native.run import lock as native_lock
from ..direct_poll_native.corpus import corpus
from .interface import HERE,Path,both,stamp,elapsed
from .timing import artificial,measure,summary,SEED,REPEAT


FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_sparse.py","next.c","next.hepta",
         "interface.py","timing.py","../../../inputs.json","../../../prefix.py",
         "../direct_poll_native/run.py","../direct_poll_native/results.json",
         "../direct_poll_native/corpus.py","../direct_poll_native/interface.py",
         "../direct_poll_edge/results.json","../direct_repeated/study.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order,target):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"program lock")
    check(stage=="replay" and order in ("0","1"),"arguments")
    old = json.loads((HERE/"../direct_poll_native/results.json").read_bytes())
    check(old["source"]==native_lock(),"native")
    original = json.loads((HERE/"../direct_poll_edge/results.json").read_bytes())
    check(old["prior"]==root(original),"archive")
    reverse = order=="1"
    with TemporaryDirectory() as temp:
        ops,built,build_clock = both(Path(temp),reverse)
        check(json.loads(json.dumps(built["base"]))==old["built"],"matched binaries")
        datasets = [("archive",None,False),("sparse",False,False),("shuffled_sparse",False,True),
                    ("dense",True,False),("shuffled_dense",True,True)]
        stats,construction,timings = {},{},{}
        for name,dense,shuffle in (datasets[::-1] if reverse else datasets):
            if dense is None:
                x,y,baseline,clock = corpus(archive,original,reverse)
                check(baseline==old["records"],"identical baseline")
                construction[name] = clock
            else:
                t = stamp()
                x,y = artificial(dense,shuffle)
                construction[name] = elapsed(t)
            stats[name] = summary(x,y)
            timings[name] = measure(ops,x,y,reverse)
    result = dict(source=source,prior=root(old),built=built,records=stats,seed=SEED,repeat=REPEAT)
    Path(target).write_bytes(encoded(dict(parent=root(result),reverse=reverse,
        build=build_clock,construction=construction,measure=timings))+b"\n")
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
