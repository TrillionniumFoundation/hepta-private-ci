"""Inspect source blobs only after the separate tip_sources index is sealed. Never import inspected code."""
from collections import Counter,defaultdict
from hashlib import sha1,sha256
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
DEFINITIONS={
    "role":b"enum CellRoleV1",
    "kernel":b"trait CellKernelV1",
    "credit":b"struct CellMemCreditOwnerV1",
    "split":b"struct CellSplitPlanV1",
    "owner":b"struct AgentdLearningOwnerV1",
    "iteration":b"struct LearningIterationCoordinatorV1",
    "execution":b"fn run_intelligence_with_learning",
}
LINKS={
    "role":b"CellRoleV1",
    "kernel":b"CellKernelV1",
    "credit":b"CellMemCreditOwnerV1",
    "split":b"CellSplitPlanV1",
    "owner":b"AgentdLearningOwnerV1",
    "iteration":b"LearningIterationCoordinatorV1",
    "execution":b"run_intelligence_with_learning",
    "forecast":b"intelligence_forecast_read",
    "noupdate":b"NoUpdate",
    "assembler":b"hepta.hia.program.",
    "temporal":b"TemporalCredit",
    "verifier":b"AuthenticatedOutcomeV2",
    "publish":b"LearningIterationDispositionV1",
    "service":b"25000 100000",
}
SCOPE=("role","kernel","credit","split","owner","iteration","execution")


def read(repo,path,out):
    index=json.loads((HERE/"tip_sources.json").read_bytes())
    if sha256(path.read_bytes()).hexdigest()!=index["index"]:
        raise ValueError("source set")
    ids=dict(line.split() for line in path.read_bytes().splitlines())
    if len(ids)!=index["unique"]:
        raise ValueError("count")
    summary=Counter()
    groups=defaultdict(Counter)
    definitions=Counter()
    links=defaultdict(Counter)
    pairs=defaultdict(Counter)
    evidence=sha256()
    with tempfile.TemporaryFile() as listing,out.open("xb") as cache:
        listing.write(b"".join(oid+b"\n" for oid in sorted(ids)))
        listing.seek(0)
        with subprocess.Popen(["git","-C",repo,"--no-lazy-fetch","cat-file","--batch"],stdin=listing,
                              stdout=subprocess.PIPE) as reader:
            for k in sorted(ids):
                h,typ,n=reader.stdout.readline().split()
                body=reader.stdout.read(int(n))
                if (h!=k or typ!=b"blob" or reader.stdout.read(1)!=b"\n" or
                        sha1(b"blob "+n+b"\0"+body).hexdigest().encode()!=h):
                    raise ValueError("object")
                evidence.update(h+n+b"\0"+sha256(body).digest())
                summary.update(objects=1,bytes=len(body))
                targets={s.split(b".")[0].decode() for s in ids[k].split(b",")}
                suffixes={s.split(b".")[1].decode() for s in ids[k].split(b",")}
                for family in targets:
                    groups[family].update(objects=1,bytes=len(body))
                if b"\0" in body:
                    summary["binary"]+=1
                    continue
                if body.startswith(b"version https://git-lfs.github.com/spec/"):
                    summary["pointer"]+=1
                    continue
                summary["text"]+=1
                category=("rust" if "rs" in suffixes else "hia" if suffixes&{"hia","hepta"}
                          else "docs" if suffixes&{"md","mdx","rst"} else "python" if "py" in suffixes else "other")
                links[category]["total"]+=1
                found=[key for key,v in LINKS.items() if v in body]
                links[category].update(found)
                pairs[category].update("+".join(items) for items in combinations(found,2))
                if category=="rust":
                    declared=[key for key,v in DEFINITIONS.items() if v in body]
                    definitions.update(declared)
                    if declared or found:
                        mask=sum(1<<i for i,key in enumerate(SCOPE) if key in declared)
                        mentioned=sum(1<<i for i,key in enumerate(LINKS) if key in found)
                        cache.write(h+b" "+str(mask).encode()+b" "+str(mentioned).encode()+b"\n")
                if category=="hia":
                    versions=[x for x in range(1,11) if b"hepta.hia.program.v"+str(x).encode()+b" " in body]
                    links[category].update("v"+str(v) for v in versions)
            if reader.stdout.read() or reader.wait():
                raise ValueError("coverage")
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),index=index["index"],summary=summary,
                verified=evidence.hexdigest(),groups=groups,mentions=links,pairs=pairs,definitions=definitions,
                cache=sha256(out.read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(read(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
