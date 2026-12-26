"""Reconstruct two successive publications without executing their scripts."""
from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from struct import pack,unpack
import subprocess
import sys

from budget159.stopping.inverse.lattice import inverse
from .milestone20 import HEAD as PREV,pin,ROOT,need

MID = "702ac320c106ad03c19a03aef0370b80bd9ebb7d"
HEAD = "6676030d85cabd2f1ea0a691e264920f0113d78e"
STOP = "native_stopping_threshold_v1/"
PATCH = "native_bias3_patch_v1/"


def publication(root,start,end,number):
    def git(*args):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(root),*args])
    need(git("cat-file","commit",end).splitlines()[1]==b"parent "+start.encode())
    paths = set(git("diff-tree","-r","--no-commit-id","--no-renames","--name-only",start,end).decode().splitlines())
    objects = {}
    name = f"MILESTONE_{number}_PUBLICATION.json"
    for line in git("ls-tree","-r",end,"--",ROOT).decode().splitlines():
        record,path = line.split("\t")
        if path in paths:
            objects[path[len(ROOT):]] = record.split()[-1]
    need(len(paths)==len(objects))
    manifest = json.loads(git("cat-file","blob",objects[name]))
    files = manifest["files"]
    need(len(files)+1==len(paths) and {r["path"] for r in files}==set(objects)-{name})
    need(not any(manifest[k] for k in ("checkpoint_or_individual_TRAIN_arrays_included",
                                       "new_scientific_execution_during_publication","unresolved_private_path_files")))
    raw = {}
    for row in files:
        key = row["path"]
        need(objects[key]==row["git_blob"])
        b = git("cat-file","blob",objects[key])
        need(pin(b)=={k:row[k] for k in ("bytes","sha256")})
        raw[key] = b
    return raw,dict(head=end,previous=start,manifest=objects[name],paths=len(paths),
                    files=len(raw),bytes=sum(map(len,raw.values())),
                    projected=sum(bool(f["path_projection"]) for f in files))


def threshold(raw,prior):
    """Compute the answer on the integer subnormal lattice, then check each branch separately."""
    if len(raw)!=40 or len(prior)!=16:
        return 3,prior
    u,b,t,tie,e = unpack("<dddQQ",raw)
    if not all(map(isfinite,(u,b,t))):
        return 1,prior
    if tie>1 or e>1020 or abs(u)>2**e or abs(b)>2**e or not 0<=t<=1:
        return 4,prior
    answer = inverse(*unpack("<QQQ",raw[:24]),bool(tie))
    def yes(word):
        x, = unpack("<d",pack("<Q",word))
        y = u+(b-x)
        return y<t if tie else y<=t
    lo,hi,count = 0,(e+1026)<<52,1
    need(0<=answer<=hi and yes(hi) and yes(answer) and (answer==0 or not yes(answer-1)))
    while lo<hi:
        m = (lo+hi)//2
        count += 1
        if yes(m):
            hi = m
        else:
            lo = m+1
    need(lo==answer)
    return 0,pack("<QQ",answer,count)


def verify_threshold(raw):
    def load(name):
        return json.loads(raw[STOP+name+".json"])
    saved = load("CASE_OBSERVATION_READBACK")["cases"]
    cases = load("ORACLE.saved")["cases"]
    report = load("PUBLIC_RESULT")
    counts = Counter()
    steps = predicates = observations = 0
    for i,(row,x) in enumerate(zip(cases,saved,strict=True)):
        need(x["index"]==i and row["id"]==x["id"])
        body,prior = (bytes.fromhex(b["bytes_hex"]) for b in row["arguments"])
        status,out = threshold(body,prior)
        need(status==row["contract_expected_status"] and out.hex()==x["expected_output_hex"])
        if status==0:
            word,n = unpack("<QQ",out)
            need(row["hand_threshold_word"]==word)
            predicates += n
        else:
            need(out==prior)
        counts[str(status)] += 1
        expected = row["expected_observation"]
        need(expected["status"]=="returned" and expected["values"]==[status])
        for j,b in enumerate((body,out)):
            y = expected["buffers"][j]
            need(y["argument"]==j and y["byte_length"]==len(b) and y["sha256"]==sha256(b).hexdigest())
        actual = x["actual_observations"]
        need(set(actual)=={"baseline_vm","baseline_native","candidate_vm","candidate_native"})
        for k,v in actual.items():
            need(all(v[t]==expected[t] for t in ("status","values","buffers")))
            observations += 1
            if k.endswith("_vm"):
                steps = max(steps,v["Core_steps"])
    need(len(cases)==60 and report["passed"] and counts==report["status_counts"])
    need(steps==report["max_Core_steps"]<report["static_Core_upper"])
    return dict(status=counts,reported_observations_checked=observations,buffer_checks=2*observations,
                max_saved_steps=steps,artificial_predicates=predicates)


def check_counts(data):
    c,s = data["data_counts"],data["summary"]
    tick = s["positive_rows_by_tick"]
    n = sum(tick)
    need(data["passed"] and c["world_joins_completed"]==tick[0]==s["worlds"]==128)
    need(n==c["physical_rows_solved"]==c["physical_rows_joined"]==s["physical_rows"])
    need(4*n==c["parent_words_verified"]==c["parent_RN_add_attempts"]==c["parent_RN_add_returns"])
    need(n-c["empty_Q_terminal_rows"]==c["state_threshold_attempts"]==c["state_threshold_returns"])
    labels = s["original_action_counts"]
    actions = sum(labels[str(i)] for i in (1,2,3))
    need(actions==s["positive_continuation_thresholds"]==s["unique_positive_thresholds"]
         ==c["rank_lock_attempts"]==c["rank_lock_returns"])
    need(n-actions==c["already_terminal_rows"]==labels["4"]+labels["5"])
    need(c["rank_basis_uniform_rounding_margin"]==c["rank_comparisons"] and not s["unproved_rank_rows"])
    need(c["threshold_verification_predicates"]*2==c["threshold_verification_RN_additions"])
    need(not any(s[k] for k in ("candidate_selected","adoption_authorized","new_evaluation_worlds",
                                 "quality_evaluated","new_graphs_or_PMFs","parameter_writes")))
    return dict(worlds=tick[0],rows=n,by_tick=tick,terminal=n-actions,positive=actions,
                rank_comparisons=c["rank_comparisons"],thresholds=c["single_thresholds_completed"],
                raw_rows_replayed=0)


def run(root):
    first,a = publication(root,PREV,MID,21)
    second,b = publication(root,MID,HEAD,22)
    common = sorted(set(first)&set(second))
    need(common==["Hepta_WSP_Research_20261225_ZH.md","README.zh.md"])
    tiny = {}
    for task in ("e6_bias_radius_frontier_qualification_v1","e6_event_sweep_adapter_v1"):
        t = json.loads(first[task+"/tiny_q1/RESULT.json"])
        m = t["menu"]
        need(t["passed"] and t["source_after_equal"] and t["decision"] is None and m["passed"])
        need(m["api"]==m["expected_api"] and not (m["errors"] or m["failures"] or m["parameter_writes"]))
        call = m["api"]
        need(call.get("requests",call.get("attempts"))==call["returns"]+call["expected_refusals"])
        tiny[task] = call
    patch = json.loads(first[PATCH+"PUBLIC_RESULT.json"])
    audit = json.loads(first[PATCH+"ROOT_SAVED_EVIDENCE_AUDIT.json"])
    need(patch["passed"] and pin(first[PATCH+"BIAS3_PATCH.hia"])==patch["source_HIA"])
    need(sum(patch["status_counts"].values())==patch["independent_reference_cases"]==30)
    need(patch["max_Core_steps"]==audit["Core_steps_max"]<patch["static_Core_upper"])
    need(audit["four_way_observations"]==patch["Core_calls"]+patch["native_calls"]==120)
    need(audit["complete_buffer_records"]==600 and audit["all_inputs_after_equal"])
    need(not any(patch[k] for k in ("owned_calls","actual_model_calls","backward","production_adoption")))
    cloud = check_counts(json.loads(second["e6_bias_threshold_colab_v1/PUBLIC_RESULT.json"]))
    return dict(publications=[a,b],replaced=common,tiny=tiny,patch_summary=patch["status_counts"],
                threshold=verify_threshold(second),cloud=cloud,adoptions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
