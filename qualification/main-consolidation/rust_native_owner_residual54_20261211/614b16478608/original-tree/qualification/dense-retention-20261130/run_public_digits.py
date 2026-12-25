"""Replay the fixed public digits retention experiment through native Q24 code.

This recovery runner uses the same byte-pinned input and deterministic splits.
Earlier final scores were observed; this is reproduction, not a fresh test.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

SOURCE_SHA = "09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22"
WEIGHTS = [0.0, 0.25, 1.0, 4.0, 16.0, 64.0, 256.0]

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def save(path, value):
    with path.open("xb") as stream:
        stream.write(canonical(value) + b"\n")

def native_child(root, name, command):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    tick = time.perf_counter()
    with (root / "commands" / (name + ".stdout")).open("xb") as out, (root / "commands" / (name + ".stderr")).open("xb") as err:
        try:
            code = subprocess.run(list(map(str, command)), stdout=out, stderr=err, timeout=180).returncode
        except subprocess.TimeoutExpired:
            code = 124
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    save(root / "commands" / (name + ".json"), dict(
        argv=list(map(str, command)), exit_code=code, wall_seconds=time.perf_counter()-tick,
        child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        scope="owned synchronous native child; no GPU or remote worker"))
    return code

def native_eval(root, compare, name, artifact, data):
    out = root / "evaluations" / name
    code = native_child(root, name, [compare, "eval", data, artifact, "unused", out, "all"])
    if code:
        return dict(refused=True, exit_code=code)
    return json.loads((out / "result.json").read_bytes())

def read_source(path):
    raw = path.read_bytes()
    if digest(raw) != SOURCE_SHA:
        raise ValueError("public source digest differs")
    rows = [[int(float(value)) for value in row]
            for row in csv.reader(io.StringIO(gzip.decompress(raw).decode()))]
    if len(rows) != 1797 or any(len(row) != 65 for row in rows):
        raise ValueError("source dimensions differ")
    if len({tuple(row[:64]) for row in rows}) != len(rows):
        raise ValueError("duplicate source inputs")
    return rows

def run(args):
    started = time.perf_counter()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    for name in ("commands", "fits", "evaluations"):
        (root / name).mkdir()
    protocol = dict(
        schema="hepta.digits-native-retention-protocol.v1", seed=20261130,
        source_sha256=SOURCE_SHA, anchor_weights=WEIGHTS, ridge=1.0,
        split_order="sha256(hepta-digits-retention-v1|20261130|zero-based-row-index), within label",
        per_class_counts=dict(parent_old=25, training_all=16, anchors_old=12,
                             development_new=12, development_old=20, final_all=25, final_old=30),
        selection="eligible iff no formerly correct old-dev prediction regresses and new-dev accuracy >=0.8; choose most new-dev correct, then minimum old-dev MSE, then smallest anchor weight",
        final_gate="report no-regression on old final and >=0.8 new-class final accuracy; do not reselect",
        anchor_targets="actual parent Q24 outputs; old labels absent from fit children",
        evidence_scope="replay of an already observed public-data experiment; V1-disjoint splits overlap earlier repository experiments; not a new independent final")
    save(root / "PROTOCOL.json", protocol)
    values = read_source(args.source_gzip)
    layout = [("parent", range(5), 25), ("training", range(10), 16),
              ("anchors", range(5), 12), ("development_new", range(5,10), 12),
              ("development_old", range(5), 20), ("final_all", range(10), 25),
              ("final_old", range(5), 30)]
    order = {label: sorted((i for i,row in enumerate(values) if row[-1] == label),
                           key=lambda i: digest(f"hepta-digits-retention-v1|20261130|{i}".encode()))
             for label in range(10)}
    position = dict.fromkeys(range(10), 0)
    indices, rows = {}, {}
    for name, labels, count in layout:
        indices[name] = []
        for label in labels:
            begin = position[label]
            selected = order[label][begin:begin+count]
            if len(selected) != count:
                raise ValueError("insufficient split rows")
            indices[name].extend(selected)
            position[label] += count
        rows[name] = [dict(index=i, label=values[i][-1], pixels=values[i][:64]) for i in indices[name]]
    joined = [i for group in indices.values() for i in group]
    if len(joined) != len(set(joined)):
        raise ValueError("overlapping split identities")
    save(root / "SPLIT_INDICES.json", indices)
    save(root / "FROZEN_ROWS.json", rows)
    parent_data, development, final_data = (root/name for name in ("parent-input.json", "development.json", "final.json"))
    save(parent_data, dict(parent=rows["parent"], dev=rows["parent"]))
    save(development, dict(heldout=rows["development_new"], retention=rows["development_old"]))
    save(final_data, dict(heldout=rows["final_all"], retention=rows["final_old"]))
    save(root / "INPUTS_FROZEN.json", dict(
        files={p.name:digest(p.read_bytes()) for p in root.iterdir() if p.is_file()},
        binaries={str(p.resolve()):digest(p.read_bytes()) for p in (args.compare,args.retained)},
        runner_sha256=digest(Path(__file__).read_bytes()), runtime=dict(python=sys.version),
        recovery="new stdlib runner; same declared rows and native numerical algorithm; complete old timing is not recreated"))
    parent_dir = root / "fits/parent"
    if native_child(root, "parent", [args.compare,"parent",parent_data,"unused","unused",parent_dir,"fit"]):
        raise RuntimeError("parent fit refused")
    parent = parent_dir / "artifact.json"
    parent_dev = native_eval(root,args.compare,"parent-development",parent,development)
    if parent_dev.get("refused"):
        raise RuntimeError("parent development refused")
    original = {p["index"]:p for p in parent_dev["retention"]["predictions"]}
    attempts = []
    for index, weight in enumerate(WEIGHTS):
        name = f"weight-{index}"
        data, out = root/(name+"-input.json"), root/"fits"/name
        save(data, dict(schema="hepta.digits-retention-fit.v1", anchor_weight=weight,
                        training=rows["training"], anchors=[{k:row[k] for k in ("index","pixels")} for row in rows["anchors"]]))
        code = native_child(root,name,[args.retained,data,parent,out])
        attempt = dict(name=name,anchor_weight=weight,fit_exit=code,eligible=False)
        if code == 0:
            score = native_eval(root,args.compare,name+"-development",out/"artifact.json",development)
            attempt["development"] = score
            if not score.get("refused"):
                lost = sum(original[p["index"]]["predicted"] == p["actual"] and p["predicted"] != p["actual"]
                           for p in score["retention"]["predictions"])
                attempt.update(old_regressions=lost,eligible=lost == 0 and score["heldout"]["accuracy"] >= .8)
        attempts.append(attempt)
        save(root/(name+"-ATTEMPT.json"),attempt)
    eligible = [a for a in attempts if a["eligible"]]
    chosen = min(eligible,key=lambda a:(-a["development"]["heldout"]["correct"],a["development"]["retention"]["mse"],a["anchor_weight"])) if eligible else None
    selection = dict(selected=chosen["name"] if chosen else None,eligible_names=[a["name"] for a in eligible],
                     status="selected_by_development" if chosen else "no_eligible_candidate",
                     attempts_sha256={a["name"]:digest((root/(a["name"]+"-ATTEMPT.json")).read_bytes()) for a in attempts})
    save(root/"SELECTION.json",selection)
    final = {"parent":native_eval(root,args.compare,"parent-final",parent,final_data)}
    for attempt in attempts:
        if attempt["fit_exit"] == 0:
            name=attempt["name"]
            final[name]=native_eval(root,args.compare,name+"-final",root/"fits"/name/"artifact.json",final_data)
    gate=dict(passed=False,reason="no candidate met frozen development requirements")
    if chosen:
        candidate=final[chosen["name"]]
        if candidate.get("refused") or final["parent"].get("refused"):
            gate=dict(passed=False,reason="native final evaluation refused")
        else:
            old={p["index"]:p for p in final["parent"]["retention"]["predictions"]}
            lost=sum(old[p["index"]]["predicted"] == p["actual"] and p["predicted"] != p["actual"] for p in candidate["retention"]["predictions"])
            new=[p for p in candidate["heldout"]["predictions"] if p["actual"]>=5]
            correct=sum(p["predicted"] == p["actual"] for p in new)
            gate=dict(passed=lost == 0 and correct/len(new)>=.8,old_final_regressions=lost,new_final_correct=correct,new_final_rows=len(new),selection_changed_after_final=False)
    result=dict(schema="hepta.digits-native-retention-result.v1",protocol=protocol,selection=selection,
                final_gate=gate,attempts=attempts,final=final,complete_wall_seconds=time.perf_counter()-started,
                scope="fixed public-data replay; no fresh final, authenticated users, adoption or settlement")
    save(root/"RESULT.json",result)
    print(json.dumps(dict(selection=selection,final_gate=gate,
        scores={n:{k:s[k]["correct"] for k in ("heldout","retention")} if not s.get("refused") else s for n,s in final.items()}),indent=2))

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("compare","retained","source-gzip","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    run(parser.parse_args())
