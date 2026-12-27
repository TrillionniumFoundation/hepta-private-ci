"""Rebuild a standalone, offline research input from pinned Agentd inventory fixtures."""
from hashlib import sha256
import base64
import json
import lzma
from pathlib import Path
import subprocess
import sys
from .residual2355 import REV
from .verify import require


def collect(repo):
    data = {}
    for path,want in [
        ("qualification/memory-cell-adapters/tensor_cell.py","2421dc985a74b7b4edb80029a2b486d599ab8cf4409263e894aeb15878c289b4"),
        ("qualification/memory-cell-adapters/export_native.py","3994eb8459687e417e2479a9d704a0af761cbaf9ad119a2dd88bd7617b639a18"),
        ("qualification/memory-cell-adapters/train_native_inventory.py","e67a987d0f720cadb4bbaf2f1a4d0d07cfb2b2afc5160c9c675daab59f2afd21"),
        ("codex-rs/hepta-agentd/src/inventory_cell_learning_tests.rs","d95578bfe4541e96497727570a0b6888edbb06798f92b55a81d10de49a61eaa0"),
        ("codex-rs/hepta-agentd/tests/fixtures/inventory/formal-731-owner.json","c34f604d00da3ab14060e7a5da95e2905925efd4d1e507781d14146fa024f7a6")]:
        raw = subprocess.check_output(["git","--no-lazy-fetch","-C",repo,"show",REV+":"+path])
        require(sha256(raw).hexdigest()==want,"input identity")
        data[Path(path).name] = raw.decode()
    return data


def encode(v):
    return json.dumps(v,separators=(",",":"),sort_keys=True,allow_nan=False).encode()


def digest(v):
    return sha256(encode(v)).hexdigest()


def build(files,task,changed):
    specs = {"semantic":("entity",dict(reserve=2,pack=5,limit=9)),
             "skill":("workflow",dict(program=[4,5,3,6]))}
    address,fix = specs[task]
    raw = json.loads(files["formal-731-owner.json"])
    model = json.loads(raw[task+"_json"])
    require(sha256(raw[task+"_json"].encode()).hexdigest()==raw[task+"_artifact_sha256"],"owner artifact")
    records = [v for v in raw["records"] if v["kind"] in specs]
    features = [dict(kind=b["kind"],key=b["key"],features=b["features"]) for b in raw["bindings"]]
    require(len(features)==len(records)==16,"one row per address")
    expected = {("inventory:"+v[0]+":"+str(i),k) for k,v in specs.items() for i in range(8)}
    for rows in (records,features):
        require({(r["key"],r["kind"]) for r in rows}==expected,"key set")
    current = []
    for rec in records:
        update = changed and rec["kind"]==task and rec["key"]=="inventory:"+address+":0"
        if update:
            require(rec["value"]!=fix,"not a correction")
            rec["value"] = fix
            rec["training_origin"] = digest(["offline-derived-origin",task,fix])
        sid = digest(["research-only-owner-item-v1",rec])
        current.append(dict(source_id=sid,record=rec))
    ids = sorted(v["source_id"] for v in current)
    owner = dict(schema="hepta.memory.inventory-owner-snapshot.v1",owner_agent_id="offline-fixture-only",
                 scope="offline-fixture-only",owner_cut_digest=digest(["research-only",ids]),
                 records=current,current_source_ids=ids)
    return encode(dict(schema="hepta.memory.inventory-training-input.v1",owner_snapshot=owner,
                       encoder_sha256=model["encoder_sha256"],feature_rows=features))


def prepare(repo):
    files = collect(repo)
    suite = {p:files[p] for p in files if p.endswith(".py")}
    for kind in ("semantic","skill"):
        for changed in (0,1):
            suite[kind+str(changed)+".json"] = build(files,kind,changed).decode()
    for p in ("owner_fit.py","owner_compare.py"):
        suite[p] = Path(__file__).with_name(p).read_text()
    return suite


if __name__=="__main__":
    fs = prepare(Path(sys.argv[1]))
    if sys.argv[2:]==["--pack"]:
        print(base64.b64encode(lzma.compress(encode(fs))).decode())
    else:
        root = Path(sys.argv[2])
        root.mkdir(exist_ok=False)
        for k,v in fs.items():
            (root/k).write_text(v)
