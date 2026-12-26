"""Verify the publication and scope of the 24th main update without importing peer code."""
import ast
from fractions import Fraction as F
import gzip
from struct import pack,unpack
import json
from pathlib import Path
import subprocess
import sys

from .milestone23 import HEAD as PREV,ROOT,pin,need

HEAD = "5f995823f87f0f07b0587ab6e0e8b4d28a8f995e"
NAME = "MILESTONE_24_PUBLICATION.json"


def material(root):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(root),*args])
    need(git("cat-file","commit",HEAD).splitlines()[1]==b"parent "+PREV.encode())
    rows = git("diff-tree","-r","--no-renames",PREV,HEAD).decode().splitlines()
    files = {}
    for row in rows:
        _,_,_,oid,mode,path = row.split()
        need(mode in ("A","M") and path.startswith(ROOT))
        files[path[len(ROOT):]] = oid
    manifest = json.loads(git("cat-file","blob",files.pop(NAME)))
    need(len(files)==len(manifest["files"])==174)
    need(set(files)=={r["path"] for r in manifest["files"]})
    need(not manifest["checkpoint_or_individual_TRAIN_inputs_included"])
    need(not manifest["new_scientific_execution_during_publication"])
    content = {}
    source = 0
    for row in manifest["files"]:
        k = row["path"]
        need(files[k]==row["git_blob"])
        raw = git("cat-file","blob",files[k])
        need(pin(raw)==dict(bytes=row["bytes"],sha256=row["sha256"]))
        content[k] = raw
        if k.endswith(".py"):
            need(pin(raw)==row["original"])
            ast.parse(raw.decode("utf8"),filename=k)
            source += 1
    need(source==manifest["python_AST_files"])
    return content,manifest


EVENT = "milestone24_evidence/event_scan/"
RADIUS = "e6_actual_radius_frontier_local_v2/"


def rational(x):
    return F(int(x["numerator"]),int(x["denominator"]))


def metrics(x):
    v = {name:rational(x[name]) for name in ("mean","risk","calls","J")}
    need(v["J"]==v["mean"]-v["risk"]/4-v["calls"]/100)
    return v


def patch(raw,s):
    bias = json.loads(gzip.decompress(raw))["network"]["b2"]
    original = pack("<4d",*bias)
    need(list(unpack("<4Q",original)[:3])==s["original_bias3_words"])
    def verify(row,key):
        t = unpack("<d",pack("<Q",row[key]))[0]
        modified = [v-t for v in bias[:3]]
        buf = pack("<4d",*modified,bias[-1])
        need(buf==pack("<3Qd",*row["new_bias3_words"],bias[-1]))
        squared = sum((F(a)-F(b))**2 for a,b in zip(bias[:3],modified))
        need(squared==rational(row["distance_squared"]))
        return buf,squared,t
    buf,sq,t = verify(s["selected"],"parameter_word")
    _,bad,_ = verify(s["first_infeasible_left_endpoint"],"word_start")
    need(sq<=rational(s["radius_squared"])==1<bad)
    return dict(original=pin(original),candidate=pin(buf),word=s["selected"]["parameter_word"],
                first_excluded=s["first_infeasible_left_endpoint"]["word_start"],penalty=t,
                squared=str(sq),excluded_squared=str(bad),checkpoint=pin(raw))


def review(bundle,raw):
    files,manifest = bundle
    def load(p):
        return json.loads(files[p])
    y,z = load(EVENT+"RESULT.public.json"),load(EVENT+"first_failure/RESULT.public.json")
    need(not z["passed"] and z["component_state"]["completed_worlds"]==0)
    w = load("milestone24_evidence/wire_repair/QUALIFICATION_RESULT.public.json")
    menu = w["menu"]
    need(w["passed"] and w["source_after_equal"] and menu["failures"]==menu["errors"]==0)
    need(menu["api"]==menu["expected_api"]==dict(attempts=72,expected_refusals=55,returns=17))
    need(w["structural_counts"]["positive_physical_rows_joined"]==9)
    need(y["passed"] and y["source_and_inputs_after_equal"] and y["scientific_component_completed"])
    summary,counters = y["summary"],y["counters"]
    need(counters["event_graphs_completed"]==summary["worlds"]==128)
    need(counters["exact_tail_queries"]==summary["curve_cells"]==y["output_counters"]["curve_rows"]==887)
    need(summary["physical_rows"]==counters["positive_physical_rows_joined"]==1386)
    need(not any(summary[k] for k in ("new_independent_root_forward_calls","new_model_or_Actor_forwards",
                                       "TEST_queries","new_worlds","adoption_authorized")))
    x = load(RADIUS+"run_q1/RESULT.json")
    r = load(RADIUS+"CANDIDATE_ORIGIN_RECEIPT.json")
    need(r["passed"] and r["radius_predeclared"] and r["checkpoint_untouched"])
    copy = next(row for row in manifest["files"] if row["path"]==RADIUS+"run_q1/RESULT.json")
    need(copy["original"]==r["result"] and copy["bytes"]==51219 and r["result"]["bytes"]==51549)
    need(copy["path_projection"]==[dict(occurrences=22,rule="<WORKSPACE_ROOT>")])
    need(files[copy["path"]].count(b"<WORKSPACE_ROOT>")==22)
    need(x["passed"] and x["proposal_emitted"] and x["source_and_inputs_after_equal"])
    need(y["artifacts_before_result"]["CURVE.private.jsonl.gz"]==x["curve"])
    need(not any(x[k] for k in ("full_Actor_equivalence","fresh_holdout_quality_evaluated","adoption_authorized",
                                 "TEST_queries","checkpoint_writes","production_eligible")))
    s = x["selection"]
    need(s["full_curve_cells_validated"]==summary["curve_cells"])
    need(s["feasible_left_endpoints"]==s["first_infeasible_left_endpoint"]["cell_index"]==885)
    need(s["selected"]["cell"]["word_start"]==s["selected"]["parameter_word"])
    rebuilt = patch(raw,s)
    need(rebuilt["original"]==r["original_bias4"]==x["original_bias4"])
    need(rebuilt["candidate"]==r["candidate"]==x["proposal_identity"])
    old,new = metrics(x["baseline_metrics"]),metrics(s["selected"]["cell"])
    need(old==metrics(summary["baseline_metrics"]))
    delta = {k:new[k]-old[k] for k in old}
    need(delta["J"]==rational(s["objective_improvement_from_zero"])>0)
    need(all(delta[k]<0 for k in ("mean","risk","calls")))
    state = load("e6_fresh_holdout_prepare_v1/FREEZE_PREPARED.json")["state"]
    need(state=="prepared_unbound_no_execution")
    return dict(head=HEAD,previous=PREV,entries=len(files),bytes=sum(map(len,files.values())),
                python=sum(x.endswith(".py") for x in files),failed=z["component_state"],wire=menu["api"],
                upstream={k:counters[k] for k in ("event_graphs_completed","positive_physical_rows_joined",
                           "generated_event_endpoints","generated_net_event_items","exact_tail_queries")},
                rebuilt=rebuilt,selection_copy=pin(files[copy["path"]]),selection_original=r["result"],
                original_verified_from_bytes=False,selection_path_replacements=22,selected=s["selected"]["cell_index"],holdout=state,
                metrics={k:{name:float(u) for name,u in v.items()} for k,v in
                         (("before",old),("after",new),("change",delta))},
                derived_from_recorded_metrics=True,full_curve_recomputed=False,fresh_evidence=False)


if __name__=="__main__":
    print(json.dumps(review(material(Path(sys.argv[1])),Path(sys.argv[2]).read_bytes()),indent=2,sort_keys=True))
