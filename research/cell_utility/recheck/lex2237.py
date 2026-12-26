"""Compare lexical bags, not Rust semantics, on the formatting branch."""
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys

from .verify import require
from .variants import MARKERS

LEX = re.compile(rb"[A-Za-z_][A-Za-z0-9_]*|[0-9]+|[^\s]")


def count(old,new):
    result = {}
    for label, take in (("lex", lambda b:LEX.findall(b)),
                        ("comments_and_string_words_included",lambda b:re.findall(rb"[A-Za-z0-9_]+",b))):
        x,y = (Counter(t.decode("latin1") for t in take(data)) for data in (old,new))
        result[label] = dict(removed=dict(x-y),added=dict(y-x))
    return result


def review(repo):
    def call(*a):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",repo,*a])
    a,b,omit=json.loads(Path(__file__).with_name("moved2237.json").read_bytes())["hepta"][3]
    require(not omit and b.startswith("b85b77869"),"scope")
    paths=call("diff-tree","--name-only","-r","--no-commit-id","-z",a,b).split(b"\0")
    require(paths.pop()==b"" and len(paths)==37,"paths")
    focus=MARKERS["admission"].encode()
    choices=[]
    changed={}
    for p in paths:
        path=p.decode()
        require(path.endswith(".rs"),"non Rust")
        old,new=[call("show",rev+":"+path) for rev in (a,b)]
        changed[path]=count(old,new)
        if focus in old or focus in new:
            choices.append([path,old.count(focus),new.count(focus)])
    return dict(files=changed,admission=choices)


if __name__=="__main__":
    print(json.dumps(review(sys.argv[1]),sort_keys=True,indent=2))
