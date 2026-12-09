"""Recover a development-selected public observation strategy in a new software checker."""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import random
import subprocess
import sys

from perc_literal_grounding import grounded, substitute, typed_literals
from verify_software_credit import canonical, cost, difference, put, sha

PROTOCOL = "7f956fa2d3c3d669fa1e9bab68c2715b8424fde5"
HERE = Path(__file__).resolve()

def immutable(node):
    try:
        return type(ast.literal_eval(node)) in (int, str)
    except (ValueError, SyntaxError):
        return False

def measure(view, mask):
    tree = ast.parse(view["source"])
    referenced = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    class Filter(ast.NodeTransformer):
        def visit_Expr(self, node):
            if mask & 1 and immutable(node.value):
                return None
            return self.generic_visit(node)
        def visit_If(self, node):
            if mask & 2 and isinstance(node.test, ast.Constant) and node.test.value is False:
                return [self.visit(stmt) for stmt in node.orelse]
            node = self.generic_visit(node)
            if not node.body:
                node.body = [ast.Pass()]
            return node
        def visit_Assign(self, node):
            if mask & 4 and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if node.targets[0].id not in referenced and immutable(node.value):
                    return None
            return self.generic_visit(node)
    filtered = Filter().visit(tree)
    return grounded(ast.unparse(filtered), view["specification"])[0]

def generate(tasks, mp, run, shard):
    rng = random.Random(int(sha(("hepta-syntax-dead-literal-v1/"+shard).encode()), 16))
    cases = []
    for family, builder in tasks.BUILDERS.items():
        for style in ("expr", "false", "store"):
            for placement in (("changed",) if shard == "development" else ("neither","original","changed","both")):
                for replication in range(1 if shard == "development" else 2):
                    slot = (520 if shard == "development" else 800)+len(cases)
                    template = builder(rng, slot)
                    clean = template["sources"][0]
                    changed = substitute(family, clean, template["parameters"])
                    pool = sorted(typed_literals(template["spec"]))
                    constant = repr(pool[rng.randrange(len(pool))][1])
                    statement = {"expr": "    "+constant+"\n",
                                 "store": "    ignored_local = "+constant+"\n",
                                 "false": "    if False:\n        discarded = "+constant+"\n"}[style]
                    variants = []
                    for label, source in (("original",clean),("changed",changed)):
                        first, rest = source.split("\n",1)
                        if placement in (label, "both"):
                            source = first+"\n"+statement*4+rest
                        public = {"schema":"hepta.software-view.v1","source":source,"specification":template["spec"],"context":tasks.CONTEXTS[family]}
                        variants.append({"public":public, "task_id":mp.digest(public), "family":family,
                                         "inputs":template["inputs"],"parameters":template["parameters"],"generator_version":label})
                    rng.shuffle(variants)
                    cases.append({"family":family,"style":style,"placement":placement,"replication":replication,"cases":variants})
    put(run/(shard+"-PANEL.json"),cases)
    return cases

def checked(case,tasks,mp):
    obs = tasks.execute(case)
    assert obs["returncode"] == 0 and obs["task_id"] == mp.digest(case["public"])
    assert obs["operation_id"] == mp.digest({k:v for k,v in obs.items() if k!="operation_id"})
    return obs

def choice(pair,mask):
    return min(range(2),key=lambda i:(-measure(pair[i]["public"],mask),pair[i]["task_id"]))

def develop(dev,run,tasks,mp,source):
    tick = cost()
    records, by_family = [], [Counter() for _ in range(8)]
    for group in dev:
        pair = group["cases"]
        decisions = [choice(pair,mask) for mask in range(8)]
        out = [checked(c,tasks,mp) for c in pair]
        assert all((not o["goal_error"]) == (c["generator_version"] == "original") for c,o in zip(pair,out,strict=True))
        for mask,selected in enumerate(decisions):
            by_family[mask][group["family"]] += int(not out[selected]["goal_error"])
        records.append({"choices":decisions,"observations":out})
    digest = put(run/"DEVELOPMENT-ORIGINALS.json",records)
    winner = min(range(8), key=lambda m:(-sum(by_family[m].values()),m.bit_count(),m))
    permitted = sum(by_family[winner].values())>sum(by_family[0].values()) and all(by_family[winner][k]>=by_family[0][k] for k in tasks.BUILDERS)
    return put(run/"ADMISSION.json",{"mask":winner if permitted else 0,"winner":winner,"baseline":0,
                "source_sha256":source,"development_sha256":digest,"scores":by_family,"permitted":permitted,"cost":difference(tick)})

def engage(arm,run,tasks,mp,worker,admission,panel_sha):
    start = cost()
    raw = (run/"ADMISSION.json").read_bytes()
    assert sha(raw) == admission
    policy = json.loads(raw)
    assert sha(HERE.read_bytes()) == policy["source_sha256"]
    raw = (run/"panel-PANEL.json").read_bytes()
    assert sha(raw) == panel_sha
    rows = json.loads(raw)
    mask = {"base":0, "recovered":policy["mask"], "ordinary":7}[arm]
    dest = run/arm
    dest.mkdir()
    observations = []
    for i,row in enumerate(rows):
        pair = row["cases"]
        views = [x["public"] for x in pair]
        def feature(view):
            val = measure(view,mask)
            return {"values":val,"operation_id":mp.digest([mask,view,val])}
        path = dest/(str(i)+"-BEFORE.json")
        def register(decision):
            put(path,decision)
        def oracle(j,decision_sha):
            assert mp.digest(json.loads(path.read_bytes())) == decision_sha
            return checked(pair[j],tasks,mp)
        obs = worker.rank_and_check(views,"model_raw_then_exact",feature,lambda v:-v,oracle,register)
        observations.append(obs)
    put(dest/"OBSERVATIONS.json",observations)
    put(dest/"RESULT.json",{"mask":mask,"calls":sum(o["oracle_calls"] for o in observations),
               "first":sum(o["oracle_calls"]==1 and o["success"] for o in observations),
               "solved":sum(o["success"] for o in observations),"input_checks":sum(o["checked_inputs"] for o in observations),
               "source_sha256":policy["source_sha256"],"actual_recovered_checkpoint_sha256":admission,"cost":difference(start)})

def parent(repo,run,tasks,mp,worker):
    start = cost()
    run.mkdir(mode=0o700)
    source = sha(HERE.read_bytes())
    execution = {m.__name__:sha(Path(m.__file__).read_bytes()) for m in (tasks,mp,worker)}
    put(run/"PLAN.json",{"protocol":PROTOCOL,"program_sha256":source,"source":execution})
    development = cost()
    dev = generate(tasks,mp,run,"development")
    admit = develop(dev,run,tasks,mp,source)
    dev_cost = difference(development)
    panel = generate(tasks,mp,run,"panel")
    panel_sha=sha((run/"panel-PANEL.json").read_bytes())
    results={}
    for arm in ("base","recovered","ordinary"):
        t=cost()
        cmd=[sys.executable,str(HERE),str(repo),str(run),"--arm",arm,"--admission",admit,"--panel",panel_sha]
        child=subprocess.run(cmd,capture_output=True)
        wall=difference(t)
        put(run/(arm+"-PROCESS.json"),{"returncode":child.returncode,"stderr":child.stderr.decode(),"cost":wall})
        child.check_returncode()
        result=json.loads((run/arm/"RESULT.json").read_bytes())
        result["whole_cold_process"]=wall
        results[arm]=result
    census_start=cost()
    census=[]
    for row in panel:
        outcomes=[checked(c,tasks,mp) for c in row["cases"]]
        assert all((not o["goal_error"])==(c["generator_version"]=="original") for c,o in zip(row["cases"],outcomes,strict=True))
        census.append(outcomes)
    census_sha=put(run/"INDEPENDENT-CENSUS.json",census)
    census_cost=difference(census_start)
    for arm,r in results.items():
        gains=Counter()
        observations=json.loads((run/arm/"OBSERVATIONS.json").read_bytes())
        for i,(row,o) in enumerate(zip(panel,observations,strict=True)):
            j=json.loads((run/arm/(str(i)+"-BEFORE.json")).read_bytes())["order"][0]
            gains[row["family"]]+=int(not census[i][j]["goal_error"])
            for observed in o["feedback"]:
                a=observed["outcome"];b=census[i][observed["candidate_index"]]
                assert all(a[k]==b[k] for k in ("expected_sha256","observed","tests_sha256","goal_error","returncode"))
        r["first_by_family"]=dict(gains)
        assert sum(gains.values())==r["first"]
    b,r=results["base"],results["recovered"]
    delta=b["whole_cold_process"]["wall_ns"]-r["whole_cold_process"]["wall_ns"]-dev_cost["wall_ns"]
    report={"protocol":PROTOCOL,"source":execution,"admission_sha256":admit,"panel_sha256":panel_sha,"census_sha256":census_sha,
            "development":18,"panel":144,"independent_program_census":288,"arms":results,
            "development_and_selection_cost":dev_cost,"independent_census_cost":census_cost,
            "mechanism":r["first"]>b["first"] and all(r["first_by_family"][k]>=v for k,v in b["first_by_family"].items()),
            "net_saved_wall_ns_including_development":delta,"timing_note":"One fixed-order cold run per policy; observed wall-time is descriptive. No timing confidence interval.",
            "scope":"Public software checker cold recovery and actual selected observation policy. No claim of native cell adoption, neural architecture improvement, or seven-role gain.","cost":difference(start)}
    print(json.dumps({"sha256":put(run/"RESULT.json",report),"mechanism":report["mechanism"],"first":[v["first"] for v in results.values()],"net_ns":delta}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("repo",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--arm",choices=("base","recovered","ordinary"));p.add_argument("--admission");p.add_argument("--panel")
    a=p.parse_args();sys.path.insert(0,str(a.repo.resolve()))
    from experiments.verification_cell_verify1 import software_tasks,model_protocol,software_checker_worker
    args=(a.out.resolve(),software_tasks,model_protocol,software_checker_worker)
    if a.arm:engage(a.arm,*args,a.admission,a.panel)
    else:parent(a.repo.resolve(),*args)
