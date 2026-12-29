"""Two immutable namespaces share one 0.1B first-layer parent. No semantic scores."""
from argparse import ArgumentParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np

from .isolated import (Installed,Partition,sha,archive_hashes,FREE,ROWS,NAMES,ARCHIVE,FINGERPRINTS)
from ..retain_20261228.field import (Accumulator,COUNT,NUM,OFFSET,D,EMPTY,query,symbols,merge,hash_array,require)
from ..retain_20261228.audit import independent_basis,independent_image,negative
from ..retain_20261228.protocol import operations,Dictionary
from ..retain_20261228.store import Store
from ..standalone_20261228.hcsn import Model,PINS,levels
from ..intent77_20261228 import field as intent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]/"research/hcsn_coexist_20261228"
RESEARCH = Path(intent.__file__).resolve().parents[3]/"research"
MANIFEST = RESEARCH/"hcsn_intent77_20261228/installed.json"
PREVIOUS = RESEARCH/"hcsn_retain_20261228/RESULT.json"
LOCK = ROOT/"freeze.json"


def encode(d):
    return (json.dumps(d,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()


def save(path,data):
    with path.open("xb") as fp:
        fp.write(data)
    require(path.read_bytes()==data,"reread")
    return sha(data)


def freeze():
    from . import isolated
    from ..retain_20261228 import field,protocol,store,audit
    from ..standalone_20261228 import hcsn
    from ..identity_20261228 import identity
    from ..intent77_20261228 import write
    files = [HERE/"__init__.py",Path(__file__),ROOT/"FREEZE.md",MANIFEST,PREVIOUS,
             Path(field.__file__).with_name("accumulate.hepta")]
    files += [Path(m.__file__) for m in (isolated,field,protocol,store,audit,hcsn,identity,intent,write)]
    return encode(dict(files={"/".join(p.parts[-3:]):sha(p.read_bytes()) for p in files},
                       size="0.1B",pins=PINS["0.1B"],runtime=ARCHIVE,arrays=FINGERPRINTS,
                       rows=hash_array(ROWS.astype("<i8")),operations=sha(encode(list(operations())))))


def outcome(model,expected,legacy):
    ids = np.arange(D-40)
    scores,values = Model.decode(model,ids) if legacy else model.decode(ids)
    changed = np.any(values!=expected,axis=1)
    return dict(phrases=int(changed[:OFFSET].sum()),slots=int(changed[OFFSET:OFFSET+NUM].sum()),
                overlap=int(changed[OFFSET:OFFSET+75].sum()),tail=int(changed[OFFSET+NUM:].sum()),
                maximum=float(abs(scores).max()))


def controls(model,dense_old,expected):
    # Each control uses exactly the same increment and dictionary state.
    saved = model.selected
    live = np.frombuffer(dense_old,dtype="<f4",offset=4*D*8).reshape(D,D)
    increment = np.frombuffer(dense_old,dtype="<i8",count=4*D).reshape(4,D)
    factors = (increment.astype(float)/(1<<40)).astype("<f4")
    new = model.origin.copy()
    for j in range(4):
        new[2*j::8] += factors[j]
        new[2*j+1::8] -= factors[j]
    modes = dict(naive_rebase=live,add_all_rows=new,patch_after_memory=saved)
    records = {}
    try:
        for name,drive in modes.items():
            model.selected = drive
            measured = model.probe()
            records[name] = dict(legacy=outcome(model,expected,True),
                    edited_drive_words=int(np.sum(drive[ROWS].view("<u4")!=model.patch["drive"].view("<u4"))),
                    probes={k:dict(changed=int(np.sum(x.view("<u4")!=y.view("<u4"))),
                                   abs_max=float(np.max(np.abs(x-y))))
                            for k,x,y in zip(NAMES,measured,model.anchor,strict=True)})
        require(records["patch_after_memory"]["edited_drive_words"]==0,"intent last")
    finally:
        model.selected = saved
    return records


def inspect(store,oracle,model,dirs,runtime,stage,full=False):
    gen,owners,body = store.snapshot()
    require(gen==sum(oracle.revisions) and [r[0] for r in owners]==oracle.revisions,"revisions")
    store.engine.select(body)
    independent = independent_image(oracle,dirs,model.phrase)
    words = 4*D*8
    before = np.frombuffer(independent,dtype="<f4",offset=words).reshape(D,D)
    require(body[:words]==independent[:words],"independent Q40 field")
    require(before[FREE].tobytes()==model.selected[FREE].tobytes(),"mutable rows")
    require(model.selected[ROWS].tobytes()==model.patch["drive"].tobytes() and
            model.time[ROWS].tobytes()==model.patch["time"].tobytes() and
            model.time_path.read_bytes()==model.time.tobytes() and
            hash_array(model.time)==model.manifest["time"]["post_tensor"],"time or drive")
    probe = model.probe()
    require(all(x.tobytes()==y.tobytes() for x,y in zip(probe,model.anchor,strict=True)),"probe mismatch")
    hashes = archive_hashes(runtime)
    scores,values = model.decode(np.arange(D-40))
    require(np.array_equal(values[:OFFSET],model.lexicon) and
            not np.any(values[OFFSET+NUM:]),"lexicon or reserve")
    decoded = symbols(values[OFFSET:OFFSET+NUM])
    require(np.array_equal(decoded,oracle.full()),"slot table")
    for k in range(COUNT):
        require(merge(decoded[k::COUNT])==oracle.lookup(k),"merge")
    distances = np.sort(abs(scores[:,:,None]-levels()),axis=-1)
    margins = distances[:,:,1]-distances[:,:,0]
    require((margins>0).all(),"ambiguous decode")
    report = dict(generation=gen,stage=stage,body=sha(body),field=sha(body[:words]),drive=sha(body[words:]),
                  model_digest=model.protected(),synthetic=[hash_array(x) for x in probe],
                  archived=[hashes[k] for k in NAMES],slots=sha(bytes(decoded)),
                  min_level_gap=float(margins.min()),changed_outside=int(np.count_nonzero(
                       before[FREE].view("<u4")!=model.phrase[FREE].view("<u4"))))
    if full:
        report["controls"] = controls(model,independent,values)
    return report


def run(models,supplement,bench,out):
    require(LOCK.read_bytes()==freeze(),"source changed")
    out.mkdir(exist_ok=False,parents=True)
    runtime = bench/"runtime/0.1B.npz"
    archive_hashes(runtime)
    prior = json.loads(PREVIOUS.read_bytes())
    model = Installed(models,supplement)
    require(hash_array(model.lexicon)==prior["lexicon"],"phrase matrix")
    model.install(bench/"patch",json.loads(MANIFEST.read_bytes())["0.1B"],out)
    save(out/"mapping.f32",model.mapping.tobytes())
    root = out/"store"
    checkpoints,ledger = [],[]
    oracle = Dictionary()
    dirs = independent_basis()
    queries = [query(k,model.lexicon) for k in range(COUNT)]
    with TemporaryDirectory(dir=out) as work:
        kernel = Accumulator(work)
        store = Store(root,Partition(model,kernel),model)
        store.initialize()
        checkpoints.append(inspect(store,oracle,model,dirs,runtime,"initial",True))
        print("initial checks passed",flush=True)
        for gen,(stage,owner,key,operation,value) in enumerate(operations(),1):
            rev = oracle.revisions[owner]
            expected = oracle.put(owner,key,operation,value)
            result = store.apply(owner,owner,rev,queries[key],operation,value)
            item = store.lookup(queries[key],owner)
            combined = store.lookup(queries[key])
            require(result==expected and item==(gen,rev+1,expected[-1]) and
                    combined==(gen,oracle.lookup(key)),"write/read consistency")
            ledger.append([*result,owner,key,operation,combined])
            if gen%20==0 or gen>4*NUM:
                major = gen%NUM==0 or gen==968
                checkpoints.append(inspect(store,oracle,model,dirs,runtime,stage,major))
                if major:
                    print(gen,stage,checkpoints[-1]["body"],flush=True)
                    save(out/("stage_%04d.json"%gen),encode(checkpoints[-1]))
        ids = {v["generation"]:v["body"] for v in checkpoints}
        require(ids[0]==ids[720] and ids[240]==ids[960]==ids[964]==ids[966],"undo lineage")
        reject = negative(store,model)
        ledger_hash = sha(json.dumps(ledger).encode())
        require(len(ledger)==kernel.calls==968 and len(checkpoints)==57 and
                ledger_hash==prior["physical"]["ledger"]==prior["table"]["ledger"],"prior trace")
        result = dict(protocol=sha(freeze()),source=model.identity,combined_parent=model.parent,
                      frozen_rows=154,mutable_rows=870,readout=hash_array(model.mapping),pairs=model.counts.tolist(),
                      checkpoints=checkpoints,checks=len(checkpoints),calls=kernel.calls,ledger=ledger_hash,
                      phrases=len(checkpoints)*OFFSET,slots=len(checkpoints)*NUM,tail=len(checkpoints)*11,
                      merges=len(checkpoints)*COUNT,rejections=reject,archive_checked_only=True,
                      runtime_regenerated=False,hia=kernel.meta,current=sha(store.current.read_bytes()))
    require(LOCK.read_bytes()==freeze(),"source changed")
    save(out/"result.json",encode(result))


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("--freeze",action="store_true")
    for key in ("models","supplement","bench","out"):
        p.add_argument("--"+key,type=Path)
    args = p.parse_args()
    mode = vars(args).pop("freeze")
    if mode:
        require(not any(vars(args).values()),"freeze alone")
        print(save(LOCK,freeze()))
    else:
        require(all(vars(args).values()),"all paths required")
        run(**vars(args))
