"""CPU-only prototype writes and sealed inference. Only aggregate readouts are public."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[2] / "research/hcsn_spoken_graph_20261229"
OLD = "1da883117f95638842dca1caa372c1ec0e9cf50bcf386daa9a9b3c69e999fba3"
NEW = "417d5db494f87997c792d0b43cc8768f3b01f8672fa3a7b298f18435772ba6f9"
PRED = "2d7964ab4de181599bed5f6f2902ef481295799d6ddb92b91f70a03cc52610d5"
TAGS = ["0.1B", "0.5B", "1B"]
WEIGHTS = {
    "0.1B": ("d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66",
             "a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca"),
    "0.5B": ("926795d0a9d531885b2dcce9ab1598a4a5b6fe4155bc153e0a9edc6e9aee2be6",
             "e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4"),
    "1B": ("63d28cdb5316bd98f942b9cd0a9619130d3e473733ea17a0f5805d1dc8364700",
           "460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878")}
WEIGHTS["original"] = WEIGHTS["0.1B"][:1] * 2


def need(x, why):
    if not x:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def save(path, obj):
    payload = canonical(obj)
    if obj["schema"].endswith("aggregate.v1"):
        payload = (json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",",":"))+"\n").encode()
    with path.open("xb") as f:
        f.write(payload)
    need(path.read_bytes() == payload, "output readback")
    print(sha(payload))


def array32(path, shape):
    raw = path.read_bytes()
    need(raw[:8] == b"\x93NUMPY\x01\x00", "expected npy version 1.0")
    start = 10 + int.from_bytes(raw[8:10], "little")
    need(10 < start < 1024, "npy header")
    header = ast.literal_eval(raw[10:start].decode("ascii"))
    need(header == dict(descr="<f4", fortran_order=False, shape=shape), "array format")
    need(len(raw) == start + 4*shape[0]*shape[1]*shape[2], "array extent")
    return raw[start:]


def load(data, fresh):
    n = 720 if fresh else 600
    index = NEW if fresh else OLD
    if fresh:
        need(sha((RESEARCH/"INDEX.json").read_bytes()) == NEW, "acquisition order")
    meta = json.loads((data/"INPUT.json").read_bytes())
    front = array32(data/"front.npy", (n,32,16))
    need(meta["count"] == n and meta["index"] == index and
         meta["features"] == sha(front), "front binding")
    names = ["original"] + TAGS
    arrays = [front]
    checks = {"index":index, "front":sha(front)}
    for tag in names:
        record = json.loads((data/tag/"MODEL.json").read_bytes())
        raw = array32(data/tag/"codes.npy", (n,32,32))
        need(record["label"] == tag and record["front"] == sha(front) and
             record["output"] == sha(raw), "codes binding " + tag)
        need((record["base"],record["actual"]) == WEIGHTS[tag], "stream binding " + tag)
        arrays.append(raw)
        checks[tag] = sha(raw)
    return n, names, checks, b"".join(arrays)


def mapper(directory):
    folder = HERE.parent/"spoken_drive_hia_20261229"
    code = (folder/"drive.py").read_bytes()
    need(sha(code) == "27f1dd4587c056de0407f3e0548506bac04bbb541fcab01712a848aa2aa022f5",
         "drive implementation")
    ns = {"__file__":str(folder/"drive.py"), "__name__":"spoken_drive"}
    exec(compile(code, "drive.py", "exec"), ns)
    return ns["Reader"](directory)


def parse(data, directory):
    predictions, edits, breakdown = {}, {}, {}
    for line in data.decode("ascii").splitlines():
        tag, values = line.split(" ", 1)
        if tag.startswith("!"):
            n = int(values)
            need(0 <= n <= 240, "edit count")
            key = tag[1:]
            blob = (directory/(key+".rows")).read_bytes()
            need(len(blob) == 81920, "i16 weight field")
            edits[key] = dict(weights_sha256=sha(blob), bytes=len(blob), support_replacements=240,
                              protected_slots_checked=240*78, changed=n, restored=240)
        elif tag.startswith("@"):
            a, b, k, off, ties = map(int, values.split())
            need(16*360 <= k <= 31*360 and 0 <= off <= k and 0 <= ties <= 360, "path")
            breakdown[tag[1:]] = dict(fast_cost=a, slow_cost=b, path_steps=k,
                                     off_diagonal=off, drive_argmax_changes=ties)
        else:
            need(len(values) == 360 and values.isdigit() and tag not in predictions, "decisions")
            predictions[tag] = values
    inputs = ["raw", "smooth", "original"] + TAGS
    expected = {name+"."+a for name in inputs for a in ("flat","mean","aligned","dual","joint")}
    expected |= {name+"."+a for name in inputs[1:] for a in ("inverse","fast","slow")}
    need(set(predictions) == expected | {"nearest","dtw"} and set(breakdown) == expected and
         set(edits) == {name+".joint" for name in inputs}, "panel")
    need(predictions["raw.dual"] == predictions["raw.joint"], "raw identity")
    return dict(predictions=predictions, edits=edits, breakdown=breakdown,
                hia_calls=len(breakdown)*360)


def predict(data, fresh):
    n, names, checks, buf = load(data, fresh)
    engine = HERE/"field.cpp"
    need(sha(engine.read_bytes()) == "239c3afae7274d72a7bff9148eb6b5e85a9943a89699293eb8382f996afbc5fb", "field kernel")
    flags = ["-O3","-std=c++17","-ffp-contract=off","-Wall","-Wextra","-Werror"]
    result = dict(schema="hepta.hcsn.spoken_graph.decisions.v1", fresh=fresh, bindings=checks,
                  engine=sha(engine.read_bytes()), wrapper=sha(Path(__file__).read_bytes()),
                  flags=flags, folds=[])
    with tempfile.TemporaryDirectory() as td:
        directory = Path(td).resolve()
        native = mapper(directory)
        result["hia"] = native.info
        exe = directory/"field"
        subprocess.run(["g++",*flags,str(engine),"-ldl","-o",str(exe)],check=True)
        result["executable"] = sha(exe.read_bytes())
        result["compiler"] = subprocess.check_output(["g++","-dumpfullversion"],text=True).strip()
        for fold in range(3 if fresh else 1):
            path = directory/str(fold)
            path.mkdir()
            args = [str(exe), str(n), str(fold), str(directory/"spoken_drive.so")]
            raw = subprocess.check_output(args, input=buf, cwd=path)
            row = parse(raw, path)
            if not fresh:
                old = (data/"PREDICTIONS.json").read_bytes()
                need(sha(old) == PRED, "prior prediction identity")
                prior = json.loads(old)["predictions"]
                for key in ("nearest","dtw"):
                    need(list(map(int,row["predictions"][key])) == prior[key], "prior replay")
                for tag in ["raw","smooth"] + names:
                    row["predictions"][tag+".old"] = "".join(map(str, prior[tag]))
            result["folds"].append(row)
    return result


def judge(payload):
    report = json.loads(payload)
    need(report["schema"] == "hepta.hcsn.spoken_graph.decisions.v1" and
         report["engine"] == sha((HERE/"field.cpp").read_bytes()) and
         report["wrapper"] == sha(Path(__file__).read_bytes()), "code binding")
    fresh = report["fresh"]
    need(type(fresh) is bool and len(report["folds"]) == (3 if fresh else 1) and
         report["bindings"]["index"] == (NEW if fresh else OLD), "evaluation split")
    result = {k:v for k,v in report.items() if k not in ("folds","schema")}
    result.update(schema="hepta.hcsn.spoken_graph.aggregate.v1", seal=sha(payload), folds=[])
    controls = ["dtw","nearest","raw.joint","smooth.joint","smooth.inverse",
                "smooth.fast","smooth.slow","original.joint"]
    result["controls"] = controls
    result["gate"] = {k:True for k in TAGS}
    # Each query group contains six recordings per digit. No evaluation truth
    # enters the C++ query encoder or the competition across support positions.
    y = [(j//6)%10 for j in range(360)]
    for fold, record in enumerate(report["folds"]):
        cross = [2*fold, 2*fold+1] if fresh else [4,5]
        people = list(range(6))
        ix = [i for i in range(360) if i//60 in cross]
        row = {k:v for k,v in record.items() if k != "predictions"}
        row.update(cross_speakers=cross, accuracy={}, tests={}, effects={})
        pred = record["predictions"]
        need(len(pred) == (47 if fresh else 53) and len(record["breakdown"]) == 45 and
             record["hia_calls"] == 16200, "panel size")
        ok = {}
        for tag,values in pred.items():
            need(len(values) == 360 and values.isdigit(), "prediction shape")
            hit = [int(int(x) == t) for x,t in zip(values,y)]
            ok[tag] = hit
            correct = [sum(hit[60*s:60*s+60]) for s in people]
            held = sum(correct[s] for s in cross)
            row["accuracy"][tag] = dict(same=sum(correct)-held, cross=held,
                                        correct=correct, sha256=sha(values.encode()))

        def compare(a, b):
            delta = [x-y0 for x,y0 in zip(ok[a],ok[b])]
            by = [sum(delta[60*s:60*s+60]) for s in people]
            gain = sum(delta[i] == 1 for i in ix)
            lost = sum(delta[i] == -1 for i in ix)
            change = gain-lost
            same = sum(delta)-change
            return dict(cross=change, same=same, gain=gain, lost=lost,
                        speakers=by, disagree=sum(x != y0 for x,y0 in zip(pred[a],pred[b])),
                        passed=change>=3 and same>=-2 and min(by[s] for s in cross)>=0)

        for i,size in enumerate(TAGS):
            name = size+".joint"
            level = min(row["accuracy"][name]["correct"][s] for s in cross) >= 30
            trials = {c:compare(name,c) for c in controls}
            passed = level and all(v["passed"] for v in trials.values())
            result["gate"][size] &= passed
            smaller = {t:compare(name,t+".joint") for t in TAGS[:i]}
            row["tests"][size] = dict(level=level, controls_passed=passed, controls=trials,
                                     smaller=smaller, expansion_passed=(
                                         level and all(v["passed"] for v in smaller.values())
                                         if i else None))
        for tag in ["raw","smooth"] + TAGS:
            chain = ["flat","mean","aligned","dual","joint"]
            if not fresh:
                chain.insert(0,"old")
            effects = {b:compare(tag+"."+b,tag+"."+a) for a,b in zip(chain,chain[1:])}
            if tag != "raw":
                for arm in ("inverse","fast","slow"):
                    effects["joint_vs_"+arm] = compare(tag+".joint",tag+"."+arm)
            row["effects"][tag] = effects
        result["folds"].append(row)
    if fresh:
        totals = {}
        for key in result["folds"][0]["accuracy"]:
            same = [0]*6
            cross = [0]*6
            for fold in result["folds"]:
                for speaker, correct in enumerate(fold["accuracy"][key]["correct"]):
                    v = cross if speaker in fold["cross_speakers"] else same
                    v[speaker] += correct
            totals[key] = dict(same_twice=same, cross_once=cross)
        result["speaker_totals"] = totals
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["development","fresh","judge"])
    ap.add_argument("source", type=Path)
    ap.add_argument("destination", type=Path)
    args = ap.parse_args()
    if args.command == "judge":
        obj = judge(args.source.read_bytes())
    else:
        obj = predict(args.source, args.command=="fresh")
    save(args.destination, obj)


if __name__ == "__main__":
    main()
