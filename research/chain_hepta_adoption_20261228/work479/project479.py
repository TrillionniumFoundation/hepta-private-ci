"""Optional source-side projector. Reads only known text metadata and static source files."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import runpy
import sys

schedule = runpy.run_path(str(Path(__file__).with_name("verify479.py")))["schedule"]
root = Path(sys.argv[1])
base = Path("research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction")
index = {r["path"]:r for r in json.loads((root/"index.json").read_bytes())}
sha = lambda x: hashlib.sha256(x).hexdigest()
sources = {}
manifest = {}
def check(ok, msg):
    if not ok:
        raise ValueError(msg)
def read(name):
    path = base / name
    data = (root/path).read_bytes()
    identity = index[path.as_posix()]
    git = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    check((git,len(data)) == (identity["sha"],identity["size"]), name)
    h = sha(data)
    if name == "PUBLICATION_GROUPS.json":
        check(h == "5c01b2522ce53dc518cf424ab91865292b01c6b6f29e5dc4716b8deb475ed1b3",name)
    else:
        entry=manifest["speech_reconstruction/"+name]
        check((h,len(data))==(entry["sha256"],entry["bytes"]), name)
    sources[name] = [git,h,len(data)]
    return json.loads(data) if name.endswith(".json") else None

groups=read("PUBLICATION_GROUPS.json")
manifest.update({f["path"]:f for g in groups["groups"] for f in g["files"]})
check(not any(groups[k] for k in ("private_pcm_included","generated_raw_outputs_included","checkpoint_weights_included")),"manifest")
freeze=read("data_qualification_v1/SPEECH_RUN_FREEZE_V2.json")
revision=read("SPEECH_SOURCE_REVISION_V2.json")
read("source_history/speech_models_v1.py")
pins=read("FSDD_RECORDING_PINS.json")
for name in ("ATTRIBUTION.md","SPEECH_PRE_RUN_PROTOCOL.md","UPSTREAM_README.md","speech_models.py","speech_data.py","qualify_speech.py","train_speech.py"):
    read(name)
check(len(freeze["frozen_candidate_files"])==8,"freeze")
for name, entry in freeze["frozen_candidate_files"].items():
    check(sources[name][1:]==[entry["sha256"],entry["bytes"]],name)
check(freeze["source_revision_sha256"]==sources["SPEECH_SOURCE_REVISION_V2.json"][1],"revision")
check(revision["new_speech_model_sha256"]==sources["speech_models.py"][1] and
      revision["old_speech_model_sha256"]==sources["source_history/speech_models_v1.py"][1],"models")
v1=revision["v1_execution"]
check(v1["completed_optimizer_updates"]==v1["checkpoints_created"]==0 and v1["outer_exit_code"]==1,"v1")
receipt=read("actual_rog_v2/RUN_RECEIPT.json")
review=read("actual_rog_v2/INDEPENDENT_REVIEW.json")
d="actual_rog_v2/results/"
a=read(d+"AGGREGATE.json")
partial=read(d+"AGGREGATE.partial.json")
check(a["completed"] and not partial["completed"] and all(partial[k]==a[k] for k in ("source","runs","baselines","configuration")),"partial")
check(review["passed"] and review["aggregate_sha256"]==sources[d+"AGGREGATE.json"][1],"review")
check(freeze["private_input"]["sha256"]==a["subset_sha256"]==revision["fixed_subset_sha256"]==review["subset_sha256"],"subset")
s=a["source"]
check(s["recording_pins_sha256"]==sources["FSDD_RECORDING_PINS.json"][1] and s["publisher_commit"]==pins["publisher_commit"],"source")
check(s["speaker_disjoint"] and not s["standard_publisher_split_used"] and not s["labels_or_speaker_ids_fed_to_model"],"split")
config=freeze["configuration"]
check(config["learning_rate"]==a["configuration"]["lr"] and all(config[k]==a["configuration"][k] for k in ("steps","seed","threads","batch","eval_every")),"config")
check(s["ranking_seed"]==config["subset_selection_seed"]==2961 and s["sample_rate"]==8000 and s["samples_per_example"]==4096,"schedule")
parts=("train","validation","test")
speakers=[s["splits"][k]["speakers"] for k in parts]
check(sha(json.dumps(speakers,separators=(",",":")).encode())=="9bcccea28fd54413da521ad2371f6186a6404010ddba9dd2c0630eee5c51dccf","groups")
people={p for g in speakers for p in g}
all_f={n:(b,h) for n,b,h in pins["records"]}
check(len(people)==6 and len(all_f)==len(pins["records"])==len({h for b,h in all_f.values()})==3000,"distinct")
check(set(all_f)=={f"{j}_{p}_{i}.wav" for p in people for i in range(50) for j in range(10)},"catalog")
z={"commit":"f8348ee430fcb6ec201c673b10bda82125c4d060","sources":sources,"fsdd":[s["publisher_commit"],s["source_license"],len(all_f),sum(b for b,h in all_f.values())],
   "split":{},"arms":{},"metrics":{"validation":{},"test":{}},"subset":a["subset_sha256"],"config":a["configuration"],
   "receipt":{"v1_updates":v1["completed_optimizer_updates"],"v1_exit":v1["outer_exit_code"],
              "v2_exits":[receipt["phase_results"][k]["exit_code"] for k in ("train","qualify_hcsn_state","qualify_mlp")],
              "v2_scientific_seconds":receipt["scientific_elapsed_seconds"],"rss_KiB":receipt["resource_observation"]["child_peak_rss_kib"],
              "review_time_ratio":review["hcsn_training_and_validation_time_ratio_vs_mlp"],"review_mac_ratio":review["hcsn_dense_forward_mac_ratio_vs_mlp"]}}
freq=Counter(schedule())
for name,group in zip(parts,speakers):
    split=s["splits"][name]
    rows=split["records"]
    names=[n for p in group for n in sorted((n for n in all_f if n.split("_")[1]==p),
           key=lambda n:(sha(f"hepta-fsdd-subset-v1:2961:{p}:{n}".encode()),n))[:64]]
    check(len(names)==len(rows)==split["count"]==config["split_counts"][name],"ranking")
    for f,row in zip(names,rows):
        check(f==row["filename"] and f.split("_")[1]==row["speaker"] and int(f[0])==row["digit"] and
              all_f[f]==(row["source_bytes"],row["git_blob_sha1"]),"row")
        check(row["source_start_sample"]==0 and 0<row["valid_samples"]==min(4096,row["original_samples"]) and
              row["discarded_tail_samples"]==row["original_samples"]-row["valid_samples"],"length")
    totals={k:split[k] for k in ("count","valid_samples","discarded_tail_samples","short_utterances","clipped_utterances")}
    check(all(sum(r[k] for r in rows)==totals[k] for k in ("valid_samples","discarded_tail_samples")),"sum")
    check(sum(r["original_samples"]<4096 for r in rows)==totals["short_utterances"] and
          sum(r["original_samples"]>4096 for r in rows)==totals["clipped_utterances"],"clip")
    counts=[sum(r["digit"]==i for r in rows) for i in range(10)]
    valid=[sum(r["valid_samples"] for r in rows if r["digit"]==i) for i in range(10)]
    check(counts==[split["digit_counts"][str(i)] for i in range(10)],"counts")
    z["split"][name]=dict(totals,speakers=len(group),n=counts,w=valid)
    if name=="train":
        z["exposure"]={}
        for lo,hi in [(1,2),*((k,k) for k in range(3,12)),(12,15)]:
            entries=[(freq[i],r["valid_samples"]) for i,r in enumerate(rows) if lo<=freq[i]<=hi]
            z["exposure"][str(lo)+"-"+str(hi)]=[len(entries),sum(v for k,v in entries),sum(k*v for k,v in entries)]
def add(name,label,m):
    t=z["split"][name]
    check((m["utterances"],m["valid_samples"])==(t["count"],t["valid_samples"]),"denominator")
    per=[m["per_digit"][str(i)] for i in range(10)]
    check([x["utterances"] for x in per]==t["n"] and [x["valid_samples"] for x in per]==t["w"],"digit")
    z["metrics"][name][label]={"digit":[x["mse"] for x in per],"mae":m["mae"],"mse":m["mse"],
                                "p90":m["per_utterance_p90_mse"],"power":m["signal_mean_square"],"db":m["snr_from_global_signal_and_error_db"]}
for name, values in a["baselines"].items():
    for label,m in values.items():
        add(name,label,m)
for r in a["runs"]:
    k=r["kind"]
    config_path=d+k+".config.json"
    c=read(config_path)
    q=read(d+k+".qualification.json")
    check(c["checkpoint"]==r["checkpoint"] and r["checkpoint"]["sha256"]==q["checkpoint_sha256"] and
          c["subset_sha256"]==q["subset_sha256"]==a["subset_sha256"] and c["selected_step"]==r["selected_step"] and
          r["seed"]==c["seed"]==config["seed"] and c["model"]["kind"]==q["kind"]==k and
          q["configuration_sha256"]==sources[config_path][1]==r["config"]["sha256"] and
          q["reference_sha256"]==r["reload_reference"]["sha256"],"identity")
    check(q["input_split"]=="first eight frozen training recordings; no selection" and q["passed"] and all(q["gates"].values()),"gates")
    check(all(q["diagnostics"][i]==0 for i in ("independent_reload_max_abs_error","state_only_decode_max_abs_error","swap_matches_donor_output_max_abs_error")),"reload")
    p=r["parameters"]
    check(sum(x["parameters"] for x in p["tensors"])==p["allocated_parameters"] and
          sum(x["parameters"] for x in p["tensors"] if x["trainable"])==p["active_parameters"],"tensors")
    check(r["first_update_gradient"]["passed"] and all(r["selected_parameter_changes"][x] for x in ("all_active_groups_updated","inactive_unchanged")),"updates")
    arm={i:r[i] for i in ("selected_step","train_and_validation_seconds","train_valid_sample_targets","train_utterance_presentations","train_max_padded_samples","training_batch_index_sha256")}
    arm.update({i:p[i] for i in ("active_parameters","allocated_parameters","dense_forward_macs_per_example","inactive_terminal_gate_out_forward_macs_per_example")})
    z["arms"][k]=dict(arm,gates=len(q["gates"]),checkpoint_B=r["checkpoint"]["bytes"],swap_error=r["intervention_effects"]["swap_matches_donor_max_abs_error"],
                       swap_change=r["intervention_effects"]["swapped_output_max_abs_change"])
    for h in r["validation_history"]:
        add("validation",k+"."+str(h["step"]),h["validation"])
    for label,m in r["test"].items():
        add("test",k+"."+label,m)
print(json.dumps(z,indent=2,sort_keys=True,allow_nan=False))
