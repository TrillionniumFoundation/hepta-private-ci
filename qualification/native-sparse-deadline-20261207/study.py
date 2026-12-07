"""Frozen native deadline follow-on; real native heads and independent readback."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

import numpy as np

ROOT = Path("/Users/qianqi/hepta-native-deadline-b611")
SOURCE = ROOT / "source"
HERE = SOURCE / "qualification/native-sparse-deadline-20261207"
OLD = SOURCE / "qualification/decentralized_learning_20261206/native_sparse_memory_circuit_20261207"
MODELS = Path("/Users/qianqi/hepta-native-circuit-5ff3/runs/fit-attempt01")
BINARY = ROOT / "build-attempt01/native_sparse_memory"
EXPECTED_BINARY = "88dfa903a01ec167545c8b4acee9a293781dabcd4e3104371a45681d6026a23e"
TEMPLATES = (66231, 66239, 66247, 66311, 66319, 66323)
Q = 1 << 24

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")

def command(output, name, argv):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.perf_counter()
    with (output / (name + ".stdout")).open("xb") as so, (output / (name + ".stderr")).open("xb") as se:
        result = subprocess.run([str(x) for x in argv], stdout=so, stderr=se, close_fds=True)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {"argv":[str(x) for x in argv], "returncode":result.returncode,
              "wall_seconds":time.perf_counter()-start,
              "user_seconds":after.ru_utime-before.ru_utime, "system_seconds":after.ru_stime-before.ru_stime,
              "maxrss_platform_units":after.ru_maxrss, "automatic_retry":False,
              "stdout_sha256":sha(output/(name+".stdout")), "stderr_sha256":sha(output/(name+".stderr"))}
    write(output/(name+".command.json"), record)
    if result.returncode:
        raise RuntimeError("native command failed: " + name)
    return record

def source_module():
    sys.path.insert(0, str(OLD))
    spec = importlib.util.spec_from_file_location("original_native_study", OLD/"study.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.BASE[("deadline_fresh", 0)] = 5000000
    module.BASE[("deadline_fresh", 1)] = 5100000
    module.SIZE["deadline_fresh"] = 256
    return module

def reference(row, pair, policy, delay, drop, deadline):
    values = []
    counts = dict.fromkeys(("sent","delivered","lost","late","bytes"), 0)
    latest = 0
    for source in pair:
        active = [t for t in range(40) if row["ticks"][t][source][1] == Q]
        first = active[0] if active else -10
        sends = [t for t in range(40) if policy == 0 or t % 8 == 0
                 or policy >= 2 and t == first+1 or policy == 3 and t == first+2]
        visible = []
        for t in sends:
            counts["sent"] += 1
            counts["bytes"] += 116
            if drop and t == first+1:
                counts["lost"] += 1
            elif t + delay > deadline:
                counts["late"] += 1
            else:
                counts["delivered"] += 1
                visible.append(t)
                latest = max(latest, t+delay)
        prior = [s for s in active if visible and s < visible[-1]]
        values.extend(row["ticks"][prior[-1]][source] if prior else [0,0])
    return values, counts, latest

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    output.mkdir()
    if sha(BINARY) != EXPECTED_BINARY:
        raise RuntimeError("frozen native binary identity")
    if sha(OLD/"original_policy.py") != "bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e":
        raise RuntimeError("original sampler identity")
    model_pins = {str(t):sha(MODELS/("model-"+str(t))/"model.json") for t in TEMPLATES}
    code_files = ["src/sparse_memory_hold.rs","src/sparse_memory_hold/deadline.rs",
                  "src/sparse_memory_hold/deadline_tests.rs","src/lib.rs",
                  "examples/native_sparse_memory.rs","examples/support/native_sparse_deadline.rs"]
    freeze = {"protocol":sha(HERE/"PROTOCOL.md"),"study":sha(__file__),
              "native_source":{p:sha(SOURCE/"codex-rs/hepta-neuron"/p) for p in code_files},
              "models":model_pins,"binary":sha(BINARY),"python":sys.version,"numpy":np.__version__,
              "utc":datetime.now(timezone.utc).isoformat(),"fresh_episodes":3072}
    write(output/"PRE_FRESH_FREEZE.json",freeze)
    old = source_module()
    (output/"sources").mkdir()
    (output/"private").mkdir(mode=0o700)
    records = []
    for template in TEMPLATES:
        for law in (0,1):
            source, labels, owner = old.data(template, "deadline_fresh", law)
            for i, row in enumerate(source["episodes"]):
                domain = "native-deadline-b611/{}/{}/{}".format(template,law,i)
                row["episode_id"] = hashlib.sha256(domain.encode()).hexdigest()
            stem = "{}-{}".format(template,law)
            source_path = output/"sources"/(stem+".json")
            label_path = output/"private"/(stem+"-labels.json")
            owner_path = output/"private"/(stem+"-owner.json")
            write(source_path,source);write(label_path,labels);write(owner_path,owner)
            records.append({"task":str(template),"law":law,"source":str(source_path),
                            "labels":str(label_path),"owner":str(owner_path),"source_sha256":sha(source_path)})
    write(output/"PRE_PREDICT_SEAL.json",{"freeze":sha(output/"PRE_FRESH_FREEZE.json"),
          "sources":records,"private":{p.name:sha(p) for p in sorted((output/"private").glob("*.json"))}})
    profile = output/"PRIVATE_BOUNDARY.sb"
    profile.write_text('(version 1)\n(allow default)\n(deny network*)\n(deny file-read-data (subpath '
                       + json.dumps(str(output/"private")) + '))\n')
    probe = "import sys\nfor p in sys.argv[1:3]:\n with open(p,'rb') as f:f.read(1)\nfor p in sys.argv[3:]:\n try:\n  with open(p,'rb') as f:f.read(1)\n except PermissionError:continue\n raise RuntimeError('private read unexpectedly succeeded')\nprint('model/source allowed; label/owner denied')"
    commands = []
    for record in records:
        model = MODELS/("model-"+record["task"])/"model.json"
        if sha(model) != model_pins[record["task"]]:
            raise RuntimeError("frozen model changed")
        stem = record["task"]+"-"+str(record["law"])
        commands.append(command(output,"probe-"+stem,["/usr/bin/sandbox-exec","-f",profile,
                        "/usr/bin/python3","-I","-S","-c",probe,model,record["source"],record["labels"],record["owner"]]))
        destination = output/("predict-"+stem)
        commands.append(command(output,"native-"+stem,["/usr/bin/sandbox-exec","-f",profile,BINARY,
                        "deadline",model,model_pins[record["task"]],record["source"],
                        record["source_sha256"],destination]))
        record["prediction"] = str(destination/"predictions.json")
        record["prediction_sha256"] = sha(record["prediction"])
    write(output/"PREDICTION_SEAL.json",{"predecessor":sha(output/"PRE_PREDICT_SEAL.json"),
                                       "records":records,"commands":commands,"labels_opened_by_native":0})
    exact_rows = 0
    for record in records:
        model = json.loads((MODELS/("model-"+record["task"])/"model.json").read_text())
        source = json.loads(Path(record["source"]).read_text())
        prediction = json.loads(Path(record["prediction"]).read_text())
        for view in prediction["views"]:
            candidate = model["candidates"][view["candidate_index"]]
            heads = [json.loads(bytes(h)) for h in candidate["heads"]]
            totals = dict.fromkeys(("sent","delivered","lost","late","bytes"),0)
            for i,row in enumerate(source["episodes"]):
                values,counts,latest = reference(row,view["pair"],view["policy"],view["delay"],
                                                view["drop_first_event"],view["deadline"])
                h = heads[int(row["query"] == 1)]
                raw = h["bias_q24"][1]*Q+sum(a*b for a,b in zip(h["weights_q24"][4:8],values))
                exact = abs(raw)//Q * (-1 if raw < 0 else 1)
                ready = values[1] == Q and values[3] == Q
                if (values != view["receiver_q24"][i] or exact != view["prediction_q24"][i]
                    or latest != view["actual_last_arrival"][i] or ready != view["both_sources_observed"][i]):
                    raise ArithmeticError("independent native deadline mismatch")
                for key,value in counts.items():totals[key] += value
                exact_rows += 1
            if any(view["wire"][key] != value for key,value in totals.items()):
                raise ArithmeticError("packet accounting mismatch")
    write(output/"REFERENCE_SEAL.json",{"predecessor":sha(output/"PREDICTION_SEAL.json"),
          "exact_rows":exact_rows,"labels_read":False,"all_rows_exact":True})
    grades = []
    for record in records:
        labels = json.loads(Path(record["labels"]).read_text())
        prediction = json.loads(Path(record["prediction"]).read_text())
        model = json.loads((MODELS/("model-"+record["task"])/"model.json").read_text())
        target = np.array(labels["target_f64"])
        for view in prediction["views"]:
            errors = (np.array(view["prediction_q24"],dtype=np.float64)/Q-target)**2
            ready = np.array(view["both_sources_observed"],dtype=bool)
            grades.append({"task":record["task"],"law":record["law"],"policy":view["policy"],
                "main":view["candidate_index"]==model["selected"],"delay":view["delay"],
                "drop":view["drop_first_event"],"deadline":view["deadline"],"mse":float(errors.mean()),
                "passed":bool(errors.mean() <= .05),"ready":int(ready.sum()),"n":len(target),
                "selective_mse":float(errors[ready].mean()) if ready.any() else None,
                "mean_sent_bytes":view["wire"]["bytes"]/len(target)})
    write(output/"GRADES.json",grades)
    summaries=[]
    for deadline in (39,40,41):
        for drop in (False,True):
            group=[g for g in grades if g["main"] and g["delay"]==3 and g["deadline"]==deadline and g["drop"]==drop]
            summaries.append({"deadline":deadline,"delay":3,"drop_first_event":drop,
                "groups":len(group),"passed":sum(g["passed"] for g in group),
                "max_mse":max(g["mse"] for g in group),"mean_mse":sum(g["mse"] for g in group)/len(group),
                "ready_fraction":sum(g["ready"] for g in group)/sum(g["n"] for g in group)})
    summary={"fresh_unique_episodes":3072,"native_processes":12,"private_read_denials":24,
             "reference_exact_rows":exact_rows,"summaries":summaries,"model_fits":0,"bp_calls":0,
             "old_sla_closed":False,"all_goal_blockers_closed":False,"pouw":False,
             "complete_model_hashes_unchanged":all(sha(MODELS/("model-"+t)/"model.json")==p for t,p in model_pins.items()),
             "native_and_probe_wall_seconds":sum(c["wall_seconds"] for c in commands),
             "native_and_probe_cpu_seconds":sum(c["user_seconds"]+c["system_seconds"] for c in commands)}
    write(output/"SUMMARY.json",summary)
    write(output/"FINAL_SEAL.json",{"reference":sha(output/"REFERENCE_SEAL.json"),
          "summary":sha(output/"SUMMARY.json"),"grades":sha(output/"GRADES.json"),"study":sha(__file__)})
    print(json.dumps(summary,indent=2))

if __name__ == "__main__":
    main()
