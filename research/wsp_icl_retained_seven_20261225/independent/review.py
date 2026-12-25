"""Read-only independent rescoring of66 retained ICL generation conditions."""
import ast
import hashlib
import json
from pathlib import Path
import random
import time
import unicodedata
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
REPLAY = ROOT / "root/icl_replay_v2"
CLOUD = REPLAY / "cloud_v2/extracted"
UP = ROOT / "root/literature_refresh_v2/upstream/icl"
OUT = Path(__file__).resolve().parent
def load(p): return json.loads(p.read_text())
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(text):
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    text = text.strip().lower().split("\n", 1)[0].strip()
    return text.rstrip('.,;:!?"“”‘’').strip().strip("'\"")
def author_score(raw, answers):
    g = norm(raw)
    return bool(g) and any(g == norm(a) or g.startswith(norm(a)+" ") or g.startswith(norm(a)+",") for a in answers)

def main():
    cpu = time.process_time(); wall = time.perf_counter()
    protocol = load(REPLAY/"PROTOCOL.json"); pins = load(REPLAY/"INPUT_PINS.json")
    result = load(CLOUD/"RESULT.json"); gens = load(CLOUD/"GENERATIONS.json")
    assert sha(REPLAY/"driver.py") == protocol["driver_sha256"]
    assert sha(REPLAY/"PROTOCOL.json") == result["protocol_sha256"]
    assert sha(REPLAY/"INPUT_PINS.json") == protocol["input_pins_sha256"] == result["input_pins_sha256"]
    sources = []
    for rel in ["wsp/common.py","wsp/tasks.py","edit_demo.py"] + ["results/v2/"+n+".json" for n in protocol["runs"]]:
        pin = next(p for p in pins["files"] if p["path"] == "upstream/"+rel)
        raw = (UP/rel).read_bytes()
        blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        assert len(raw) == pin["bytes"] and blob == pin["git_blob"], rel
        sources.append({"path":rel,"Git_blob_sha1":blob,"sha256":sha(UP/rel)})
    names = {"ANTONYM":"antonym","CAPITAL":"capital","PAST_TENSE":"past_tense","EN_FR":"en_fr"}; data = {}
    for n in ast.parse((UP/"wsp/tasks.py").read_text()).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            key = n.targets[0].id
            if key in names and isinstance(n.value,ast.List): data[names[key]] = ast.literal_eval(n.value)
    assert set(data) == set(names.values())
    data["times_2"] = [(str(n),[str(2*n)]) for n in range(11,200)]
    data["add_7"] = [(str(n),[str(n+7)]) for n in range(10,200)]
    def test_rows(key):
        seen = set(); rows = []
        for x, answers in data[key[0]]:
            if x.lower() not in seen: rows.append((x,list(answers))); seen.add(x.lower())
        random.Random(key[1]).shuffle(rows)
        return rows[46:]
    author = {n:load(UP/"results/v2"/(n+".json")) for n in protocol["runs"]}
    conditions = {}; bases = {}; lengths = {}
    for base in result["baselines"]:
        key = (base["task"],base["seed"]); bases[key]=base; lengths[key]=base["decoding_length"]
        assert len(test_rows(key)) == base["test_rows"]
        for c in base["conditions"]+[base["icl_first_author_order"]]:
            assert c["label"] not in conditions; conditions[c["label"]] = (c,key)
    for run in result["runs"]+result["ablations"]:
        a=author[run["run"]];key=(a["task"],a["seed"])
        for c in run["conditions"]:
            assert c["label"] not in conditions;conditions[c["label"]]=(c,key)
    assert len(gens)==len(conditions)==66 and len({g["label"] for g in gens})==66
    scored=[];prefix_examples=[];forward_bound=0
    for g in gens:
        c,key=conditions[g["label"]];test=test_rows(key);raw=g["raw_generations"]
        normalized=[norm(t) for t in raw]
        a=[author_score(t,ys) for t,(_,ys) in zip(raw,test)]
        s=[t in {norm(y) for y in ys} for t,(_,ys) in zip(normalized,test)]
        assert len(raw)==len(test)==len(g["normalized_generations"])==len(g["author_correct"])==len(g["strict_correct"])
        assert normalized==g["normalized_generations"] and a==g["author_correct"] and s==g["strict_correct"],g["label"]
        assert hashlib.sha256(json.dumps(g,sort_keys=True,separators=(",",":")).encode()).hexdigest()==c["generation_record_sha256"]
        n=len(test);ac=sum(a);sc=sum(s);prefix=sum(x and not y for x,y in zip(a,s))
        assert c["n"]==n and c["author_accuracy"]==ac/n and c["strict_normalized_exact_accuracy"]==sc/n and c["prefix_only_acceptances"]==prefix
        scored.append({"label":g["label"],"task":key[0],"seed":key[1],"n":n,"author_correct":ac,"strict_correct":sc,"prefix_only":prefix,"author_accuracy":ac/n,"strict_accuracy":sc/n})
        forward_bound += ((n+31)//32)*lengths[key]
        for i,(x,y) in enumerate(zip(a,s)):
            if x and not y:prefix_examples.append({"label":g["label"],"index":i,"input":test[i][0],"answers":test[i][1],"normalized":normalized[i]})
    assert sum(row["n"] for row in scored)==result["counts"]["generation_scored_rows"]==9612
    by_label={row["label"]:row for row in scored};comparisons=[]
    for run in result["runs"]:
        ref=author[run["run"]];base=bases[(ref["task"],ref["seed"])]
        current=by_label[run["run"]+"/train"]
        diff={"base_accuracy":base["conditions"][0]["author_accuracy"]-ref["acc_zero_shot_base"],
              "edited_accuracy":current["author_accuracy"]-ref["acc_zero_shot_edited"],
              "ICL_first_order_accuracy":base["icl_first_author_order"]["author_accuracy"]-ref["acc_icl_base_perms"][0],
              "baseline_perplexity":result["baseline_perplexity"]-ref["wikitext_ppl"]["base"],
              "perplexity":run["perplexity"]-ref["wikitext_ppl"]["edited"]}
        assert diff==run["author_comparison_differences"]
        assert all(abs(v)<=(protocol["perplexity_tolerance"] if "perplexity" in k else protocol["accuracy_tolerance"]) for k,v in diff.items())
        assert run["changed_words"]==ref["edit_stats"]["n_changed"]
        comparisons.append({"run":run["run"],"changed_words":run["changed_words"],"differences":diff,
                            "strict_train_accuracy":current["strict_accuracy"],"perplexity":run["perplexity"]})
    rollback=[run["rollback"] for run in result["runs"]+result["ablations"]]
    total_words=sum(r["words"] for r in rollback);count=result["counts"]
    assert len(rollback)==9 and all(r["all_edited_words_identical"] for r in rollback)
    assert total_words==count["restored_parameter_words"]==count["parameter_write_words"]
    assert sum(r["tensors"] for r in rollback)==count["parameter_write_tensors"]
    assert result["baseline_parameter_sha256"]==result["final_parameter_sha256"]
    assert count["forward_attempts"]==count["forward_completions"]==2307
    assert count["perplexity_evaluations"]==10 and count["forward_completions"]<=forward_bound+240
    assert result["completed"] and result["mismatches"]==[]
    report={"schema":"hepta-icl-independent-text-review-v1","at_utc":datetime.now(timezone.utc).isoformat(),
            "qualified":True,"audit_source_sha256":sha(Path(__file__)),
            "input_hashes":{n:sha(CLOUD/n) for n in ["RESULT.json","GENERATIONS.json"]},
            "protocol_sha256":sha(REPLAY/"PROTOCOL.json"),"verified_public_sources":sources,
            "conditions_recomputed":66,"generation_rows_recomputed":9612,
            "all_normalization_author_strict_vectors_equal":True,"rows":scored,
            "prefix_only_examples":prefix_examples,"author_alignment":comparisons,
            "all35_author_comparison_values_exactly_equal":all(v==0 for row in comparisons for v in row["differences"].values()),
            "rollback_receipts_checked":9,"total_parameter_write_events":total_words,
            "full_parameter_digest_receipts_equal":True,"forward_counter":2307,
            "generation_forward_upper_bound":forward_bound,"fixed_perplexity_forward_count":240,
            "scope":"Independent text correctness from raw generations and pinned tasks. Receipt consistency only for GPU parameter rollback and perplexity; no new GPU parameter rehash or perplexity execution.",
            "new_model_calls":0,"new_parameter_edits":0,"new_optimizer_updates":0,
            "CPU_seconds":time.process_time()-cpu,"wall_seconds":time.perf_counter()-wall}
    (OUT/"REVIEW.json").open("x").write(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:report[k] for k in ["qualified","conditions_recomputed","generation_rows_recomputed","all35_author_comparison_values_exactly_equal","rollback_receipts_checked","generation_forward_upper_bound","CPU_seconds"]}))
    for row in comparisons:
        cases=[by_label[row["run"]+"/"+w] for w in protocol["wordings"]]
        print(json.dumps({"run":row["run"],"author":[r["author_accuracy"] for r in cases],"strict":[r["strict_accuracy"] for r in cases]}))

if __name__=="__main__":
    main()


