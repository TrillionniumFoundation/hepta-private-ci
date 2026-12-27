"""After-only counts from every fixed B generation, using its frozen scorer."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import hashlib, importlib.util, json, os, resource, sys, time

FORMATS = ("train", "qa", "arrow", "word_answer")
METRICS = ("correct", "strict_firstline_exact", "strict_fullgeneration_exact")
checks = 0
def need(ok, label):
    global checks
    checks += 1
    if not ok: raise ValueError(label)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def enc(x): return (json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",", ":"))+"\n").encode()
def put(p,x):
    b=enc(x); need(len(b)<=4*1024**2,"bounded_output")
    with p.open("xb") as f: f.write(b); f.flush(); os.fsync(f.fileno())
    return {"bytes":len(b),"sha256":sha(b)}
def tab(pairs):
    c=Counter((int(a),int(b)) for a,b in pairs)
    return {"neither":c[0,0],"second_only":c[0,1],"first_only":c[1,0],"both":c[1,1]}

def analyze(plan,artifacts,scorer):
    data={}
    for name,pin in plan["inputs"].items():
        raw=(artifacts/name).read_bytes()
        need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"input:"+name)
        need(len(raw)<=4*1024**2,"input_bound"); data[name]=raw
    index={r["name"]:r for r in json.loads(data["OUTPUT_INDEX.json"])["artifacts"]}
    keys=tuple((c,f) for c in ("baseline","candidate") for f in FORMATS)+(("restored","train"),)
    grouped={k:{} for k in keys}
    for name in plan["generation_files"]:
        need(index[name]["sha256"]==sha(data[name]) and index[name]["bytes"]==len(data[name]) and not index[name]["not_produced"],"output_index")
        for line in data[name].splitlines():
            row=json.loads(line); key=row["condition"],row["template"]; i=row["row"]
            need(key in grouped and i in range(114) and i not in grouped[key] and row["split"]=="test","unique_row")
            first,full=scorer.normalize(row["decoded_raw"]),scorer.full_normalize(row["decoded_raw"])
            values=[scorer.is_correct(row["decoded_raw"],row["answers"]),any(first==scorer.normalize(a) for a in row["answers"]),any(full==scorer.full_normalize(a) for a in row["answers"])]
            need(row["normalized"]==first and row["full_normalized"]==full,"normalization")
            for metric,value in zip(METRICS,values): need(type(row[metric]) is bool and row[metric]==value,"score:"+metric)
            need(1<=len(row["generated_suffix_ids"])<=8,"suffix_width"); grouped[key][i]=row
    need(all(set(rows)==set(range(114)) for rows in grouped.values()),"all1026_original_rows")
    fields=("row","input","answers","prompt","input_ids","attention_mask")
    for i in range(114):
        anchor=grouped["baseline","train"][i]
        for key in keys: need(all(grouped[key][i][x]==anchor[x] for x in ("row","input","answers")),"paired_examples")
        for f in FORMATS: need(all(grouped["baseline",f][i][x]==grouped["candidate",f][i][x] for x in fields),"paired_prompt_tokens")
        restored=grouped["restored","train"][i]
        need(all(anchor[x]==restored[x] for x in fields+("generated_suffix_ids","decoded_raw","normalized","full_normalized",*METRICS)),"saved_restoration")
    per_format={}
    for f in FORMATS:
        b,c=grouped["baseline",f],grouped["candidate",f]
        changed={i:b[i]["generated_suffix_ids"][0]!=c[i]["generated_suffix_ids"][0] for i in range(114)}
        per_format[f]={"rows":114,"first_stored_suffix_token_id_changed":sum(changed.values()),"metrics":{}}
        for metric in METRICS:
            per_format[f]["metrics"][metric]={"baseline_correct":sum(b[i][metric] for i in range(114)),
                "candidate_correct":sum(c[i][metric] for i in range(114)),"axes":["baseline","candidate"],
                "paired_table":tab((b[i][metric],c[i][metric]) for i in range(114)),
                "improved_same_first_token_id":sum(not b[i][metric] and c[i][metric] and not changed[i] for i in range(114)),
                "regressed_same_first_token_id":sum(b[i][metric] and not c[i][metric] and not changed[i] for i in range(114))}
    joint={}
    for condition in ("baseline","candidate"):
        joint[condition]={"metrics":{},"lexical_prediction_agreement":{}}
        for metric in METRICS:
            hist=Counter(sum(grouped[condition,f][i][metric] for f in FORMATS) for i in range(114))
            joint[condition]["metrics"][metric]={"number_correct_formats_histogram":{str(n):hist[n] for n in range(5)},
                "all_four_formats_correct":hist[4],"at_least_one_format_correct":114-hist[0],
                "all_six_format_pairs":{a+"|"+b:{"axes":[a,b],"paired_table":tab((grouped[condition,a][i][metric],grouped[condition,b][i][metric]) for i in range(114))} for a,b in combinations(FORMATS,2)}}
        for field in ("normalized","full_normalized"):
            hist=Counter(len({grouped[condition,f][i][field] for f in FORMATS}) for i in range(114))
            joint[condition]["lexical_prediction_agreement"][field]={"distinct_string_count_histogram":{str(n):hist[n] for n in range(1,5)},
                "agreement_is_not_correctness_or_alias_equivalence":True}
    rows=[]
    for i in range(114):
        rows.append({"row":i,"input":grouped["baseline","train"][i]["input"],
            "metric_vectors":{condition:{metric:[int(grouped[condition,f][i][metric]) for f in FORMATS] for metric in METRICS} for condition in ("baseline","candidate")},
            "first_suffix_token_id_changed":[grouped["baseline",f][i]["generated_suffix_ids"][0]!=grouped["candidate",f][i]["generated_suffix_ids"][0] for f in FORMATS]})
    return {"complete":True,"source_rows":1026,"country_rows":114,"format_order":list(FORMATS),"per_format":per_format,
        "cross_format":joint,"all_paired_country_rows":rows,"after_only_descriptive_analysis":True,
        "new_model_editor_graph_training_or_cloud_calls":0,"new_acceptance_gate_or_candidate_selection":False,
        "original_B_failed_gate_unchanged":True,"D8_results_inferred":False,"C_quality_read":False,
        "limits":["All114 examples were already exposed; no new holdout.","All-four-format correctness is post-hoc descriptive, not a new acceptance gate.","First suffix token IDs do not identify activations or weight circuits.","No candidate/mask selection, repair, hypothesis test or target call."]}

def main():
    need(len(sys.argv)==3,"usage: source_artifacts new_output_directory")
    here=Path(__file__).resolve().parent
    plan_raw=(here/"POSTHOC_PLAN.json").read_bytes(); plan=json.loads(plan_raw)
    scorer_path=here.parent/"source/scoring.py"; scorer_raw=scorer_path.read_bytes()
    need(sha(scorer_raw)==plan["frozen_scorer_sha256"],"same_frozen_primary_and_secondary_rules")
    spec=importlib.util.spec_from_file_location("frozen_B_scorer",scorer_path)
    scorer=importlib.util.module_from_spec(spec); spec.loader.exec_module(scorer)
    output=Path(sys.argv[2]); output.mkdir(exist_ok=False)
    put(output/"INTENT.json",{"script_sha256":sha(Path(__file__).read_bytes()),"plan_sha256":sha(plan_raw),"input_pins":plan["inputs"],"after_only":True,"new_target_calls":0})
    wall,cpu=time.monotonic(),time.process_time()
    try:
        result=analyze(plan,Path(sys.argv[1]),scorer)
    except BaseException as error:
        result={"complete":False,"error_type":type(error).__name__,"error":str(error),"after_only":True,"new_target_calls":0}
    result["checks_before_output_write"]=checks
    result["local_analysis_cost"]={"wall_seconds":time.monotonic()-wall,"own_cpu_seconds":time.process_time()-cpu,"peak_rss_KiB":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    identity=put(output/"RESULT.json",result)
    fd=os.open(output,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print(json.dumps({"complete":result["complete"],"result":identity,"checks_before_output_write":result["checks_before_output_write"],"local_analysis_cost":result["local_analysis_cost"],"new_target_calls":0}),flush=True)
    return 0 if result["complete"] else 2

if __name__=="__main__": raise SystemExit(main())
