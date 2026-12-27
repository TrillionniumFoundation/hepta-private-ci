"""Compare the two seven-declaration roots and main without compiling or importing their code."""
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import subprocess
import sys

from dec27_repeat import AT_HEADS,names,require
from main_inventory import tree

AREA=b"codex-rs/hepta-agentd/src/"
GUARDS=(b"learning_owner",b"learning_terminal",b"learning_runtime",b"learning_iteration",
        b"learning_iteration_ports",b"learning_iteration_stage_router",b"intelligence_forecast")
PICKS=("lib","learning_owner","learning_iteration","learning_iteration_ports",
       "learning_iteration_stage_router","learning_terminal","learning_forecast","learning_runtime",
       "intelligence_forecast","intelligence_forecast_read","intelligence_forecast_owner",
       "intelligence_product","intelligence_cell")
TERMS=("fit_selected_forecast","AgentdForecastTrialV1","AgentdForecastReadV1",
       "selected_forecast","LearningIterationCoordinatorV1","AgentdLearningOwnerV1",
       "AgentdLearningRuntimeV1","AgentdPreparedCellRunV1","NoUpdate","RetainedModelNextUse",
       "AgentdLearningPortsV1","LearningIterationPorts","run_intelligence_with_learning")


def get(repo,*args):
    return subprocess.check_output(["git","-C",repo,"--no-lazy-fetch",*args])


def detail(repo,items):
    out={}
    for label in PICKS:
        entry=items.get(AREA+label.encode()+b".rs")
        if not entry:
            continue
        h=entry[1]
        data=get(repo,"cat-file","blob",h.decode())
        require(sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest().encode()==h)
        out[label]=dict(sha256=sha256(data).hexdigest(),bytes=len(data),
                        terms={t:data.count(t.encode()) for t in TERMS if t.encode() in data},
                        modules=[v.decode() for v in GUARDS if re.search(rb"\bmod[ \t]+"+v+rb"[ \t]*;",data)])
    return out


def run(repo,where):
    refs=names().splitlines()
    read=json.loads((where/"dec27_combined.json").read_bytes())
    paired=read["all_seven"]
    require(len(paired)==2 and refs[1].split()[0].decode() in paired)
    found={}
    inventory={}
    for h in [AT_HEADS,*paired]:
        a,stamp=tree(repo,h)
        inventory[h]=a
        found[h]=dict(paths=len(a),manifest=stamp,
                      codex=get(repo,"rev-parse",h+":codex-rs").strip().decode(),
                      rust=sum(x.endswith(b".rs") for x in a),
                      hia=sum(x.endswith((b".hia",b".hepta")) for x in a),
                      files=detail(repo,a))
    def compare(h,k):
        a,b=inventory[h],inventory[k]
        def scope(prefix,suffix):
            x={p for p in a if p.startswith(prefix) and p.endswith(suffix)}
            y={p for p in b if p.startswith(prefix) and p.endswith(suffix)}
            same=sum(a[z]==b[z] for z in x&y)
            return dict(left_only=len(x-y),right_only=len(y-x),changed=len(x&y)-same,same=same)
        return dict(left=h,right=k,all=scope(b"",b""),codex_rs=scope(b"codex-rs/",b".rs"),
                    agentd_rs=scope(AREA,b".rs"),
                    forecast=scope(AREA+b"intelligence_forecast",b".rs"),
                    learning=scope(AREA+b"learning_",b".rs"))
    return dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),commits=found,
                pairs=[compare(*paired),*(compare(AT_HEADS,h) for h in paired)])


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
