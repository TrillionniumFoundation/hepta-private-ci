"""Project only development record fields from an existing offline evidence directory."""
from pathlib import Path
import gzip
import hashlib
import json
import sys


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def project(root):
    hashes = {}

    def load(path):
        raw = (root / path).read_bytes()
        hashes[path] = digest(raw)
        return json.loads(gzip.decompress(raw) if path.endswith(".gz") else raw)

    declaration = load("recap206/declared.json")
    summary = load("recap206/result.json")
    run = load("recap206/receipts.json.gz")
    logs = run["logs"]
    require(all(logs[k]["code"] == 0 for k in ("native", "relay", "apply", "again")), "development run")
    header, relay, handoff = logs["relay"]["lines"]
    require(header == logs["native"]["lines"][0] == declaration["reference"], "declared version")
    require(not declaration["production_authorized"], "local only")
    first, = logs["apply"]["lines"]
    second, = logs["again"]["lines"]
    require(second == dict(first, first=False, height_before=1), "same development history")
    require(first["first"] and first["reopened"] and first["height_after"] == 1, "reopen")
    joint = run["joint"]
    require(joint["tree"] == summary["tree"] == declaration["expected_tree"], "tree")
    require(joint["job_sha256"] == summary["job_sha256"], "job digest")
    require(first["tip"] == summary["history_tip"], "local history")
    require(summary["relay"]["payload"] == relay["payload"], "delivery size")
    require(first["pin"] == header["pin"], "local namespace")
    require(summary["local_receipts"] == 1 and joint["second_process_same_history"], "local receipt")
    delivery = dict(version=header, ledger=relay, handoff=handoff, job=joint["job_sha256"],
                    intent=joint["intent"], receipts=joint["receipts"], credits=joint["credits"],
                    local_tip=first["tip"], packet_sha256=first["packet_sha256"],
                    local_fee=first["fees"], packet_bytes=first["packet_bytes"],
                    tree=joint["tree"], unit_rate=declaration["units_per_payload_byte"])
    expected = load("recap210/results.json")
    openings = []
    catalogs = []
    for prefix in ("recap194/paired/original", "recap194/paired/reuse", "recap201"):
        catalog = load(prefix + "/catalog.json")
        trials = [load(prefix + "/trial%d.json" % i)["result"] for i in (0, 1)]
        summary = load(prefix + "/summary.json")
        require(summary["settled"] is False, "local record only")
        catalogs.append([dict(id=r["id"], payload=r["payload"], closure=r["closure"],
                              env=r["env"], wire=t["wire"]) for r, t in zip(catalog, trials, strict=True)])
        for mode in ("evaluate", "reopen"):
            file = prefix + "/" + mode + ".json"
            item = load(file)
            require(item["initial"] == (mode == "evaluate"), "phase")
            used = item["guarded"]["result"]
            require(used["wire"] == trials[0]["wire"] and used["state"] == "initial", "guarded version")
            require(not item["comparison"]["positive_on_both"], "scope of comparison")
            decisions = []
            for step, index in zip(item["decisions"], (0, 1, 0), strict=True):
                require(step["candidate"] == catalog[index]["id"], "candidate")
                decisions.append(dict(request=step["request"], candidate=step["candidate"],
                                      action=step["action"], wire=trials[index]["wire"],
                                      full_record_sha256=digest(canon(step)),
                                      review=step["review"], evidence=step["evidence"],
                                      evidence_set=step["set"],
                                      floor_sha256=digest(bytes.fromhex(step["floor"]))))
            records = sorted([name, r["key"], r["features"], r["logits"], r["windows"]]
                             for name, task in used["tasks"].items() for r in task["records"])
            openings.append(dict(file=file, decisions=decisions, reads=records,
                                 guarded_wire=used["wire"], settled=summary["settled"],
                                 positive_on_both=item["comparison"]["positive_on_both"]))
    require(all(c == catalogs[0] for c in catalogs), "identical version inventory")
    return dict(hashes=hashes, delivery=delivery, inventory=catalogs[0],
                openings=openings, decision_summary=expected)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -ISB project_inputs.py EVIDENCE_DIRECTORY")
    value = project(Path(sys.argv[1]))
    target = Path(__file__).with_name("local_inputs.json")
    if target.exists():
        require(json.loads(target.read_bytes()) == value, "matching projection")
    else:
        with target.open("xb") as stream:
            stream.write(canon(value) + b"\n")
    print(json.dumps({"source_files": len(value["hashes"]), "projection_sha256": digest(canon(value))}))
