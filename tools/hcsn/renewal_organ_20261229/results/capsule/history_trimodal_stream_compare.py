"""Verify aggregate-only historical closed-loop and constrained-arm receipts."""
import argparse, hashlib, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent
RUN = "744f1e98d08cd056899a25abf40166aa0ccfe1a2f8d466ff73f8a24212c39066"
LOCK = "34add14e54033ebe9d343d6852b7baa3ab8b53b0"


def check(ok):
    if not ok:
        raise ValueError("sealed replay disagreement")


def sealed(name,digest):
    data = (ROOT/name).read_bytes()
    check(hashlib.sha256(data).hexdigest()==digest)
    return json.loads(data)


def summarize(rows):
    result = []
    for m in range(3):
        a = [x[0]["metrics"][m] for x in rows]
        b = [x[1]["metrics"][m] for x in rows]
        count = sum(t["examples"] for t in a)
        tokens = sum(t["tokens"] for t in a)
        d = dict(examples=count,tokens=tokens)
        for tag,col in (("original",a),("constrained",b)):
            d[tag] = {k:sum(t[k] for t in col) for k in ("hits","exact","legal")}
        d.update({k:sum(t[k] for t in b) for k in ("token_wins","token_losses","sequence_wins",
                                                   "sequence_losses","changed_sequences")})
        result.append(d)
    return result


def report():
    old = sealed("history_trimodal.json","6455dc798f4d5bce5799a55599f0ebe0de05449021bdec29a8fba5078db03d31")
    x = sealed("history_trimodal_stream.json",RUN)
    control = sealed("history_trimodal_stream_control.json",
                     "62ce98e5e95c53fb241b2f475667613913cad76664f281ac45ec96e34c2aee79")
    check(not x["synthetic"] and control["synthetic"])
    check(x["commit"]==old["commit"] and x["inputs"]==old["inputs"])
    check(x["archive_sha256"]==old["archive_sha256"])
    check(x["script_sha256"]=="3ed86187a73bde47d8e82403c7c889ed8e9e2d51b195723ed9329243a791969c")
    check(all(x[k]==control[k] for k in ("script_sha256","base_sha256","hia","batch","floor","gain")))
    previous = {r["model"]:r for r in old["rows"]}
    constrained = {r["model"]:r for r in x["constrained"]}
    baseline = {r["model"]:r for r in x["autonomous"]}
    check(len(previous)==len(baseline)==len(x["autonomous"])==30 and set(previous)==set(baseline))
    check(len(constrained)==len(x["constrained"])==15)
    check(set(constrained)=={k for k in previous if previous[k]["selected"]})
    changes = {}
    pairs = []
    for name,v in baseline.items():
        before = previous[name]
        check(v["rows"]==3933 and before["selected"]==v["selected"])
        check(v["width"]==before["width"])
        check(v["base_cost"]["output_dot_products"]==90*v["base_cost"]["decisions"])
        dt = v["archive_token_changes"]
        ds = v["archive_sequence_changes"]
        check(0<=ds<=dt<=17*ds)
        if ds:
            changes[name] = dict(positions=dt,sequences=ds)
        for a,b in zip(v["metrics"],before["metrics"],strict=True):
            check(a["tokens"]==b["tokens"] and a["examples"]==b["examples"]==1311)
            check(abs(a["hits"]-b["correct"])<=dt and abs(a["exact"]-b["exact"])<=ds)
        if not v["selected"]:
            continue
        w = constrained[name]
        check(w["weights_sha256"]==v["weights_sha256"])
        head = w["edit"]
        cost = head["cost_per_arm"]
        check(head["origin_unchanged"] and head["mask_edit_disagreements"]==0)
        check(head["distinct_heads"]==46 and head["mask_new_scalars"]==0)
        check(head["new_scalars"]==46*90*(v["width"]+1))
        check(head["storage_f64_bytes"]==8*head["new_scalars"] and head["rows"]==v["rows"])
        check(cost["min_legal"]>x["floor"] and cost["output_dot_products"]==90*cost["decisions"])
        check(1311*(34+4)<=cost["decisions"]<=1311*(34+8))
        for a,b in zip(v["metrics"],w["metrics"],strict=True):
            check(a["tokens"]==b["tokens"] and a["examples"]==b["examples"]==b["legal"])
            check(a["hits"]+b["token_wins"]-b["token_losses"]==b["hits"])
            check(a["exact"]+b["sequence_wins"]-b["sequence_losses"]==b["exact"])
            check(b["sequence_wins"]+b["sequence_losses"]<=b["changed_sequences"]<=b["examples"])
        pairs.append((v,w))
    per_arm = {}
    for arm in sorted({n.split("-")[0] for n in constrained}):
        sub = [p for p in pairs if p[0]["model"].split("-")[0]==arm]
        check(len(sub)==3 and {p[0]["model"].split("-")[1] for p in sub}=={"137","311","557"})
        per_arm[arm] = summarize(sub)
    check(len(per_arm)==5)
    totals = dict(autonomous_rows=sum(r["rows"] for r in baseline.values()),
                  autonomous_decisions=sum(r["base_cost"]["decisions"] for r in baseline.values()),
                  constrained_rows_per_arm=sum(r["edit"]["rows"] for r in constrained.values()),
                  constrained_decisions_per_arm=sum(r["edit"]["cost_per_arm"]["decisions"]
                                                     for r in constrained.values()),
                  min_legal=min(r["edit"]["cost_per_arm"]["min_legal"] for r in constrained.values()),
                  mask_edit_sequence_differences=0)
    return dict(lock=LOCK,receipt=RUN,archive_discrepancies=changes,totals=totals,
                modalities=["visual","audio","text"],all_selected=summarize(pairs),by_family=per_arm)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    opts = parser.parse_args()
    out = report()
    body = json.dumps(out,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    dest = pathlib.Path(__file__).with_suffix(".json")
    if opts.check:
        check(dest.read_bytes()==body)
    else:
        with dest.open("xb") as f:
            f.write(body)
    print(body.decode())
