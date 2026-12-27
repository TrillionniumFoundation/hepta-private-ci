from hashlib import sha256
from pathlib import Path
import json,sys
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_graph.run import lock as graph_lock
from ..direct_cancel_graph.edges import CELLS
from ..direct_cancel_graph.replay import PANELS
from .schedule import JOINT,SEPARATE,check_plan,exchange,serialize,verify


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","schedule.py","test_sum.py",
         "../direct_cancel_graph/fit.json","../direct_cancel_graph/edges.py",
         "../direct_cancel_cells/model.py","../../../prefix.py")
REPEAT = 128


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","timing") and direction in ("0","1"),"arguments")
    old = json.loads((HERE.parent/"direct_cancel_graph/fit.json").read_bytes())
    check(old["source"]==graph_lock(),"previous")
    t = now()
    plans = {"joint":JOINT,"separate":SEPARATE,"joint_serial":serialize(JOINT),
             "separate_serial":serialize(SEPARATE)}
    panels = {name:[{k:tuple(v) for k,v in row.items()}
                    for row in old["training"]["panels"][name]["trained"]] for name in PANELS}
    build = now()-t
    t = now()
    stats = {name:check_plan(plan) for name,plan in plans.items()}
    setup = now()-t
    outputs = {}
    total = {}
    tags = list(plans)
    if direction=="1":
        tags.reverse()
    runs = REPEAT if stage=="timing" else 1
    for trial in range(runs):
        order = tags[trial%4:]+tags[:trial%4]
        if trial%8>=4:
            order.reverse()
        for choice in order:
            plan = plans[choice]
            data = {}
            t = now()
            for j,(key,rows) in enumerate(panels.items()):
                data[key] = exchange(rows,plan,32*((4*trial+tags.index(choice))*3+j))
            elapsed = now()-t
            t = now()
            for key,(received,wire) in data.items():
                verify(panels[key],received,wire,stats[choice])
            verify_time = now()-t
            total.setdefault(choice,[]).append((elapsed,verify_time))
            for key,(received,wire) in data.items():
                digest = sha256(encoded(received)).hexdigest()
                check(outputs.setdefault(key,digest)==digest,"matched tables")
    if stage=="timing":
        return dict(build_ns=build,check_plan_ns=setup,runs=total,outputs=outputs)
    maxima = {name:max(sum(row[k][j] for row in rows) for k in rows[0] for j in range(3))
              for name,rows in panels.items()}
    check(all(len(rows)==len(CELLS) for rows in panels.values()),"parties")
    return dict(source=source,stats=stats,outputs=outputs,max_count=maxima)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())