"""Postseal gate accounting on the frozen exact statistic, plus audits."""
from collections import Counter,defaultdict
from pathlib import Path
import argparse,json,hashlib,os
from babi_release import PROGRAM,SEAL,ARMS,PAIRS
from babi_judge import verify,validate_input,decode_labels,keys,write_new,jsonb,sha,check
from babi_project import project
from babi_stat import contrast

QA=["qa%02d"%i for i in range(1,21)]

def summarize(data):
    arms=data["arms"]
    pairs=data["contrasts"]
    comparisons={}
    for pair in PAIRS:
        h=pairs[pair]
        comparisons[pair]={"exact_delta":h["all"]["delta"],"gains":h["all"]["gain"],"losses":h["all"]["loss"],
             "different_outputs":h["all"]["changed_strings"],
             "improved_tasks":[k for k in QA if h[k]["delta"]>0],
             "regressed_tasks":[k for k in QA if h[k]["delta"]<0],
             "task_with_at_least_one_damage":[k for k in QA if h[k]["loss"]],
             "strictly_more_correct":h["all"]["delta"]>0,
             "no_task_regression":all(h[k]["delta"]>=0 for k in QA),
             "no_individual_loss":h["all"]["loss"]==0,
             "all_paired_p":h["all"]["cluster"]["p_two_sided"],
             "all_paired_log10_p":h["all"]["cluster"]["log10_p_two_sided"]}
    strict={g:pairs["main/seed"][g]["delta"]>0 for g in ("all","train_unseen","unique_unseen")}
    a=comparisons["main/seed"]
    checks={"strict_vs_seed":strict,"no_task_regression_vs_seed":a["no_task_regression"],
            "visit_no_item_loss":comparisons["visit/seed"]["no_individual_loss"],
            "main_no_item_loss_over_visit":comparisons["main/visit"]["no_individual_loss"],
            "main_vs_host_same_answers":comparisons["main/host"]["different_outputs"]==0,
            "main_vs_host_byte_identical":data["prediction_sha256"]["main"]==data["prediction_sha256"]["host"]}
    return {"comparisons":comparisons,"component_checks":checks}

def diagnostics(archive,private,folder,out):
    data=json.loads((out/"babi_primary.json").read_bytes())
    check((SEAL,PROGRAM)==(data["seal"],data["program"]),"score digest")
    _,pred=verify(folder,SEAL,PROGRAM)
    order=validate_input(archive,private)
    labels=decode_labels(archive)
    train=defaultdict(set)
    for t,j,r in project(archive,"train"):
        train[keys(r)].add(r["answer"])
    rows=[]; sets=defaultdict(Counter)
    refs=defaultdict(set); clusters=defaultdict(set)
    qc=defaultdict(Counter)
    for i,(t,j,r) in enumerate(order):
        c,k,y=labels[t,j]
        check(k==keys(r),"context mismatch")
        sets[k][y]+=1
        refs[k].add(t)
        clusters[k].add(c)
        rows.append((c,k,y))
    extra={
        "multiple_labels":sum(len(d)>1 for d in sets.values()),
        "multiple_tasks":sum(len(d)>1 for d in refs.values()),
        "multiple_stories":sum(len(d)>1 for d in clusters.values()),
        "rows_multilabel":sum(sum(d.values()) for d in sets.values() if len(d)>1),
        "train_and_test_any_label_disagreement":sum(k in train and len(train[k]|set(d))>1 for k,d in sets.items()),
        "test_label_absent_from_seen_train":sum(k in train and y not in train[k] for c,k,y in rows),
        "train_unseen_unique":sum(k not in train for k in sets),
        "test_multilabel_per_task":dict(Counter(t for k,d in sets.items() if len(d)>1 for t in refs[k])),
        "all_context_max_exact":sum(max(v.values()) for v in sets.values()),
        "prediction_inconsistency_by_arm":{}
    }
    for a,yhat in pred.items():
        choices=defaultdict(set)
        for i,(_,k,y) in enumerate(rows):
            choices[k].add(yhat[i])
        extra["prediction_inconsistency_by_arm"][a]=sum(len(x)>1 for x in choices.values())
    # Changes that do not fix a reference can still hide swaps of two wrong answers.
    flips={}
    for p in PAIRS:
        a,b=p.split("/")
        mismatch=defaultdict(Counter)
        for i,((t,_),k,y) in enumerate(rows):
            u=pred[a][i]; v=pred[b][i]
            if u==v:
                continue
            category="fix" if u==y else ("damage" if v==y else "changed_but_both_wrong")
            mismatch["qa%02d"%t][category]+=1
        flips[p]=dict(mismatch)
        check(sum(sum(q.values()) for q in mismatch.values())==data["contrasts"][p]["all"]["changed_strings"],"flip count")
    return {**summarize(data),"context_overlap":extra,"changed_output_breakdown":flips}

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ["keras","private","predictions","out"]:
        p.add_argument(k,type=Path)
    a=p.parse_args()
    r=diagnostics(a.keras,a.private,a.predictions,a.out)
    print(write_new(a.out/"babi_diagnostics.json",jsonb(r)))
