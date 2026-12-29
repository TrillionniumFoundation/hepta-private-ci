"""Audit every imported byte, remaining HSD2 request, cold view, switch and cost."""
from base64 import b64decode
import gzip
from hashlib import sha256
import json
from pathlib import Path
import runpy
from struct import pack
import tempfile

P = Path(__file__).resolve().parent
ROLES = ({"A":3,"B":5,"C":6},{"A":8,"C":8},{"B":16,"C":16},{"A":32,"B":32})
SLOTS = ([[0,7,2],[1,7,2],[2,7,2]],[[3,5,2]],[[4,6,2]],[[5,3,2]])
WIDTHS = (231,231,230,195,159,405)


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return sha256(b).hexdigest()


def load(name):
    return json.loads((P/name).read_bytes())


def accounting(inputs, directory):
    groups = []
    index = directory
    for n,masks in enumerate(ROLES):
        items = []
        check(set(masks) == set(inputs["steps"][n]), "roles")
        for role,mask in masks.items():
            q,r = [b64decode(v) for v in inputs["steps"][n][role]]
            check(q == pack(">4s32scI", b"HSQ2",index,role.encode(),mask), "original masks")
            check(r[:41] == b"HSR2"+q[4:], "response")
            need = sum(w for j,w in enumerate(WIDTHS) if mask & (1<<j))
            check(need == len(r)-41, "payload width")
            items.append((n+1,role,q,r))
        groups.append(items)
    return groups


def ledger(rows):
    q = sum(len(r[2]) for r in rows)
    v = sum(len(r[3]) for r in rows)
    return dict(batches=len(rows),request_B=q,response_B=v,wire_B=q+v,payload_B=v-q,new_share_B=v-q)


def verify():
    report = load("observed425.json")
    backups = load("backups425.json")
    inputs = load("inputs419.json")
    check(digest((P/"inputs419.json").read_bytes()) == report["source"] ==
          "1e07b9307ebda22bef4f94b068976a6f74f79f3dbd9dca47cccf2e19bba6425a", "P414 material")
    check(report["modules"] == {k:digest((P/k).read_bytes()) for k in
          ("reader408.py","worker419.py","stripe412.py","requests412.py","resume425.py")}, "reader files")
    live = runpy.run_path(str(P/"resume425.py"))
    runs = report["trials"]
    keyed = {(r["prefix"],r["mode"]):r for r in runs}
    check(len(keyed)==len(runs)==len(backups)==10, "cold starts")
    directory = b64decode(inputs["index"])
    expected = json.loads(b64decode(inputs["pins"]))
    root = sha256(directory).digest()
    static = root + bytes.fromhex(expected["expected_sha256"]+expected["pin"])
    groups = accounting(inputs,root)
    all_wire = ledger(sum(groups,[]))["wire_B"]
    rows = []
    readbacks = switches = 0
    with tempfile.TemporaryDirectory(dir=P) as temp:
        for n in range(5):
            past = sum(groups[:n],[])
            later = sum(groups[n:],[])
            spent = ledger(past)
            due = ledger(later)
            check(spent["wire_B"]+due["wire_B"] == all_wire == 3640,"wire sum")
            last = bytes.fromhex(expected["frame_sha256"][n-1]) if n else bytes(32)
            trust = static+bytes([n])+last
            check(len(trust)==129, "current trust")
            metrics = {}
            for mode in ["compact","sqlite"]:
                tag = mode+str(n)
                sample = keyed[(n,mode)]
                cold = sample["cold"]
                zipped = b64decode(backups[tag])
                data = gzip.decompress(zipped)
                metrics[mode] = dict(bytes=len(data),gzip9=len(zipped))
                check(cold["storage"]==dict(**metrics[mode],sha256=digest(data)), "file bytes")
                check(cold["trust_sha256"]==digest(trust) and cold["applied"]==spent, "opening tally")
                check(all(bytes.fromhex(x) not in data+trust and x.encode() not in data+trust
                          for x in expected["frame_sha256"][n:]), "no later full-frame identity")
                if mode == "compact":
                    check(data==directory+b"".join(q+r for _,_,q,r in past), "compact bytes")
                path = Path(temp)/tag
                path.write_bytes(data)
                found_index, actual, r, frames = live["stored"](path,trust,mode)
                check(found_index==directory and actual==past and len(frames)==n, "cold contents")
                check(r.ledger==spent, "only prefix restored")
                for j,item in enumerate(frames):
                    ref = expected["frames"][j]
                    check((item["seq"],item["us"]) == (ref["sequence"],ref["micros"]), "stamp")
                    check(all(item[k]==ref[k] for k in ("checkpoint","checkpoint_id","hidden","visible")),
                          "independent per-frame references")
                check(sample["exit"]==0 and cold["n"]==n and len(sample["steps"])==4-n, "complete run")
                for i,event in enumerate(sample["steps"],n):
                    query = {role:q.hex() for _,role,q,_ in groups[i]}
                    check(event["request"]==dict(seq=i+1,queries=query,slots=SLOTS[i]), "only missing stripes")
                    check(event["expected"]==expected["frame_sha256"][i], "future trust update")
                    after = event["after"]
                    check(after["seq"]==i+1 and after["storage"]==keyed[(i+1,mode)]["cold"]["storage"],
                          "new backup equals independently cold-materialized edition")
                    check(after["applied"]==ledger(sum(groups[:i+1],[])), "new payload")
                    check(after["old_readbacks"]==i+1-n, "every earlier backup")
                    readbacks += after["old_readbacks"]
                    switches += 1
                check(sample["final"]==dict(seq=4,identity=expected["expected_sha256"],prior_reads=4-n),
                      "complete archive")
            control = (4-n)*32
            tail = due["wire_B"]
            check(metrics["compact"]["bytes"]+tail==4268, "raw migration equivalence")
            rows.append(dict(n=n,remaining_bands=[q[0] for q in sum(SLOTS[n:],[])],
                        needed=due, trusted_new_B=control, wire_saved_local_B=spent["wire_B"],
                        storage_before_trust_B=metrics,
                        migrate_plus_wire_B={mode:{key:size+tail for key,size in vals.items()}
                                              for mode,vals in metrics.items()},
                        restarts_to_beat_same_628B_directory_if_cost_per_byte_equal={
                            mode: (1+(vals["bytes"]-628)//spent["wire_B"] if n else None)
                            for mode,vals in metrics.items()}))
    total = {m:{k:sum(t["storage_before_trust_B"][m][k] for t in rows) for k in ("bytes","gzip9")}
             for m in ("compact","sqlite")}
    return dict(verified_cold_starts=len(runs),new_publications=switches,old_generation_reads=readbacks,
                request_groups=9, archive=expected["expected_sha256"], p414=inputs["source"],
                rows=rows, current_trust_B=129,index_B=628,prefix_plus_transfer_B=4268,
                total_if_archiving_all_five_backups_B=total, compact_append_only_one_series_B=4268,
                trust_if_saving_all_five_heads_B=5*129, identity=digest((P/"observed425.json").read_bytes()),
                versions={k:report[k] for k in ("python","sqlite","zlib")})


if __name__ == "__main__":
    print(json.dumps(verify(),sort_keys=True,indent=2))
