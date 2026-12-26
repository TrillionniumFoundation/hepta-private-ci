"""Inventory selected research subtrees in six concurrently moving branches. No upstream code execution."""
import ast
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile

SCOPES={
    "e4462018edaecb40c7bff13aecd52b2e09747fce":"research/cell_utility/",
    "244050a584f3b1cf2849ad104fd3c8c41cd5cd79":"tools/hcsn/strict_output_20261225/",
    "652448383eac1aa4e76608d9079ae123aa42da9f":"tools/hcsn/paired_renewal_20261225/",
    "b94a0e9c3eddd5e7b89ecb8b5e0c4d23303b062e":"experiments/multimodal_output_portfolio/adaptive_codec_",
    "6b38fe7be9bba092396e97a25fc0b05dc3f0f4e6":"experiments/multimodal_output_portfolio/",
    "d46125a04187da46225608e354421c4c005e3aca":"experiments/multimodal_output_portfolio/",
}
SKIP=("originals/","raw/","private/","logs/")
TYPES=(".md",".hia",".hepta",".rs",".py")


def run(trees,files):
    groups={}
    manifest=defaultdict(list)
    for rev,prefix in SCOPES.items():
        records=subprocess.check_output(["git","-C",trees,"--no-lazy-fetch","ls-tree","-rz",rev])
        types=Counter()
        skip=0
        selection=[]
        for record in records.split(b"\0")[:-1]:
            meta,k=record.split(b"\t",1)
            p=k.decode()
            if not p.startswith(prefix) or not p.endswith(TYPES):
                continue
            if any(s in p.lower() for s in SKIP):
                skip+=1
                continue
            _,kind,h=meta.split()
            if kind!=b"blob":
                raise ValueError("ordinary file expected")
            manifest[h].append((rev,p))
            selection.append(record)
            types[Path(p).suffix]+=1
        groups[rev]=dict(prefix=prefix,skipped=skip,selected=sum(types.values()),types=types,checks=Counter(),
                         manifest=sha256(b"\0".join(selection)).hexdigest())
    terms=(b"hostile",b"0.25 cpu",b"cpu.max",b"25000 100000",b"4s/16")
    mentions=Counter()
    size=0
    with tempfile.TemporaryFile() as ids:
        keys=sorted(manifest)
        ids.write(b"\n".join(keys)+b"\n")
        ids.seek(0)
        with subprocess.Popen(["git","-C",files,"--no-lazy-fetch","cat-file","--batch"],
                              stdin=ids,stdout=subprocess.PIPE) as reader:
            for key in keys:
                oid,kind,n=reader.stdout.readline().split()
                data=reader.stdout.read(int(n))
                if oid!=key or kind!=b"blob" or reader.stdout.read(1)!=b"\n" or sha1(kind+b" "+n+b"\0"+data).hexdigest().encode()!=oid:
                    raise ValueError("object")
                size+=len(data)
                lowered=data.lower()
                for term in terms:
                    mentions[term.decode()]+=int(term in lowered)
                for rev,p in manifest[oid]:
                    checks=groups[rev]["checks"]
                    checks["bytes"]+=len(data)
                    if p.endswith(".py"):
                        try:
                            ast.parse(data)
                        except (ValueError,SyntaxError,UnicodeError):
                            checks["parse_failure"]+=1
                        else:
                            checks["parsed"]+=1
            if reader.stdout.read() or reader.wait():
                raise ValueError("reader")
    return dict(tracks=groups,source=sha256(Path(__file__).read_bytes()).hexdigest(),unique=len(manifest),
                unique_bytes=size,mentions=mentions,skipped=SKIP,types=TYPES)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
