"""Direct, clean, numeric-only fit on the offline research inputs."""
from pathlib import Path
import json
import time
import numpy as np
import torch
from tensor_cell import CellConfig,OutputSpec,TensorCell
from export_native import canonical,digest,export_checkpoint,valid_digest


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def data(path,kind):
    raw = Path(path).read_bytes()
    check(0<len(raw)<=4194304 and kind in ("semantic","skill"),"input")
    doc = json.loads(raw)
    o = doc["owner_snapshot"]
    check(doc["schema"]=="hepta.memory.inventory-training-input.v1"
          and o["schema"]=="hepta.memory.inventory-owner-snapshot.v1"
          and o["scope"]==o["owner_agent_id"]=="offline-fixture-only","offline")
    check(valid_digest(doc["encoder_sha256"]),"encoder")
    ids = o["current_source_ids"]
    check(len(ids)==len(set(ids))==len(o["records"])==16 and ids==sorted(ids),"cut size")
    check(sorted(v["source_id"] for v in o["records"])==ids,"current")
    check(o["owner_cut_digest"]==digest(canonical(["research-only",ids])),"cut")
    keys = {(task,"inventory:"+what+":"+str(i)) for task,what in
            (("semantic","entity"),("skill","workflow")) for i in range(8)}
    def key(r):
        return (r["kind"],r["key"])
    features = {key(b):b["features"] for b in doc["feature_rows"]}
    check(len(doc["feature_rows"])==16 and set(features)==keys==
          {key(v["record"]) for v in o["records"]},"one-to-one")
    x,y,s = [],[],[]
    for v in sorted(o["records"],key=lambda v:key(v["record"])):
        r = v["record"]
        check(r["schema"]=="hepta.memory.inventory-cell-record.v1" and
              v["source_id"]==digest(canonical(["research-only-owner-item-v1",r])),"record")
        if r["kind"]!=kind:
            continue
        s.append(v["source_id"])
        x.append(features[key(r)])
        value = r["value"]
        if kind=="semantic":
            check(set(value)=={"reserve","pack","limit"} and
                  all(type(v) is int and 0<=v<16 for v in value.values()),"bits")
            y.append([(value[f]>>b)&1 for f in ("reserve","pack","limit") for b in range(4)])
        else:
            check(set(value)=={"program"} and type(value["program"]) is list and len(value["program"])==4
                  and all(type(t) is int and 0<=t<7 for t in value["program"]),"program")
            y.append(value["program"])
    x = np.asarray(x,dtype=np.float32)
    check(x.shape==(8,384) and np.isfinite(x).all(),"features")
    return doc,x,np.asarray(y),s


def solve(x,y,kind):
    z = x.astype(np.float64)
    if kind=="semantic":
        rhs = (2*y-1)*4.
    else:
        rhs = ((2*np.eye(7)[y]-1)*4.).reshape(len(x),28)
    # Reject ill-conditioned or deficient inputs before exporting a result.
    u,v,r = np.linalg.svd(z,full_matrices=False)
    check(v[-1]>v[0]*1e-8,"not independent")
    w = ((r.T/v)@(u.T@rhs)).T.astype("<f4")
    check(np.isfinite(w).all() and abs(z@w.T-rhs).max()<=1e-4,"solve")
    return w


def train(path,dest,kind):
    if dest.exists():
        raise FileExistsError(dest)
    doc,x,y,s = data(path,kind)
    o = doc["owner_snapshot"]
    begin,cpu = time.perf_counter(),time.process_time()
    specs = (OutputSpec("bits","binary",12),) if kind=="semantic" else tuple(
        OutputSpec(f"op{i}","multiclass",7) for i in range(4))
    cell = TensorCell(CellConfig(f"offline-linear-{kind}-from-zero",rank=4,input_dim=384,
                                 outputs=specs,seed=731),doc["encoder_sha256"])
    start = time.perf_counter_ns()
    w = solve(x,y,kind)
    solve_ns = time.perf_counter_ns()-start
    with torch.no_grad():
        cell.A.zero_()
        cell.B.zero_()
        cell.head.bias.zero_()
        cell.head.weight.copy_(torch.from_numpy(w))
    cell.source_ids.update(s)
    receipt = dict(schema="offline-zero-residual-direct-v1",final_parameter_sha256=cell.parameter_digest(),
                   sources=digest(canonical(s)),features=digest(x.astype("<f4").tobytes()),
                   targets=digest(y.astype("<i8").tobytes()),backpropagation=False,margin=4)
    cell.training_history.append(receipt)
    dest.mkdir()
    cell.save(dest/"checkpoint")
    payload = canonical(export_checkpoint(dest/"checkpoint"))
    (dest/f"{kind}.native.json").write_bytes(payload)
    outputs = cell.predict(x)
    got = outputs["bits"] if kind=="semantic" else np.column_stack([outputs[f"op{i}"] for i in range(4)])
    rows = sorted((v for v in o["records"] if v["record"]["kind"]==kind),key=lambda v:v["record"]["key"])
    cut = digest(canonical(["hepta.sqlite.inventory-cell-training-cut.v2",o["scope"],kind,
                            [[r["record"]["key"],r["source_id"]] for r in rows]]))
    report = dict(schema="offline-inventory-direct-rebuild-v1",source_ids=sorted(s),
                  input_sha256=digest(path.read_bytes()),owner_cut_digest=o["owner_cut_digest"],
                  cell_kind=kind,cell_training_cut_digest=cut,encoder_sha256=doc["encoder_sha256"],
                  parameter_sha256=cell.parameter_digest(),native_sha256=digest(payload),
                  rows=len(y),correct=int(np.all(got==y,axis=1).sum()),receipt=receipt,solve_ns=solve_ns,
                  serialized_bytes=len(payload),wall_seconds_with_checkpoint_and_export=time.perf_counter()-begin,
                  cpu_seconds_with_checkpoint_and_export=time.process_time()-cpu)
    (dest/"training-result.json").write_bytes(canonical(report))
