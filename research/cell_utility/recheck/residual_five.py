"""Offline native wire replay for rank-five updates protecting sixteen inputs."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .residual_rust2355 import collect,execute,pack
from .residual_rank import design,propose,decode,read
from .verify import require

TEST = r"""
use crate::{MemoryResidualCellV1,MemoryResidualValueV1};
use codex_hepta_types::Digest32;
use serde::Deserialize;

#[derive(Deserialize)]
struct Case {
    features: Vec<f32>,
}
#[derive(Deserialize)]
struct Base {
    cases: Vec<Case>,
}
#[derive(Deserialize)]
struct Trial {
    artifact: String,
    identity: String,
    parameters: String,
    history: String,
    manifest: String,
    source: String,
    expected: Vec<Vec<f64>>,
    values: Vec<MemoryResidualValueV1>,
}
#[test]
fn native_five_roundtrip() {
    let mut total = 0;
    let mut outputs = 0;
    let mut bits = 0;
    let mut max_error = 0.0_f64;
    let mut distinct = std::collections::BTreeSet::new();
    let groups:Vec<(String,Vec<Trial>)> = serde_json::from_str(include_str!("derived.json")).unwrap();
    assert_eq!(groups.len(),6);
    for (base,edits) in groups {
        let original:Base = serde_json::from_str(&base).unwrap();
        assert_eq!(original.cases.len(),16);
        assert_eq!(edits.len(),8);
        for t in edits {
            assert!(distinct.insert(t.identity.clone()));
            let model = MemoryResidualCellV1::from_bytes(t.artifact.as_bytes(),
                                                           t.identity.parse().unwrap()).unwrap();
            assert_eq!(model.parameters_digest().to_string(), t.parameters);
            assert_eq!(model.training_history_digest().to_string(),t.history);
            assert_eq!(model.checkpoint_manifest_digest().to_string(),t.manifest);
            assert_eq!(model.lineage_sources(), &[t.source]);
            let stale:Digest32 = t.history.parse().unwrap();
            assert!(MemoryResidualCellV1::from_bytes(t.artifact.as_bytes(),stale).is_err());
            assert_eq!(t.expected.len(),16);
            assert_eq!(t.values.len(),16);
            for (k,row) in original.cases.iter().enumerate() {
                let p = model.predict(&row.features,model.encoder_digest()).unwrap();
                assert_eq!(p.value, t.values[k]);
                assert_eq!(p.logits.len(),t.expected[k].len());
                for (&a,&b) in p.logits.iter().zip(t.expected[k].iter()) {
                    let err = (a as f64-b).abs();
                    assert!(err<=1e-4+1e-5*b.abs());
                    max_error = max_error.max(err);
                    if a == b as f32 { bits+=1; }
                    outputs+=1;
                }
                total+=1;
            }
        }
    }
    assert_eq!((total,outputs),(768,15360));
    println!("trials={} typed={} logits={} equal_f32={} max_error={:.12}",
             distinct.len(),total,outputs,bits,max_error);
}
"""


def enc(data):
    return json.dumps(data,separators=(',',':'),sort_keys=True,allow_nan=False)


def key(data):
    return sha256(data.encode()).hexdigest()


def derive(case,task,g):
    orig = case["artifact_sha256"]
    require(key(case["artifact_json"])==orig,"base")
    result = []
    for i in range(8):
        target,models,d = propose(g,task,i)
        j,delta = d["j"],d["delta"]
        a,b,c,w = models["five"]
        model = json.loads(case["artifact_json"])
        model["rank"] = 5
        for name,arr in (("A",a),("B",b)):
            model["tensors"][name] = dict(shape=list(arr.shape),f32le_hex=arr.astype("<f4").tobytes().hex())
        require(model["tensors"]["head.weight"]["f32le_hex"]==w.astype("<f4").tobytes().hex(),"head")
        h = sha256()
        for name in ("A","B","head.bias","head.weight"):
            m = model["tensors"][name]
            h.update(enc([name,m["shape"],"float32"]).encode())
            h.update(bytes.fromhex(m["f32le_hex"]))
        p = h.hexdigest()
        require(p!=case["parameter_sha256"],"no edit")
        history = key(enc(["research-only-rank5-protect16-v1",orig,i,j,delta.hex()]))
        manifest = key(enc(["counterfactual-not-a-trained-release",history,p,case["encoder_sha256"]]))
        model.update(training_history_sha256=history,checkpoint_manifest_sha256=manifest,
                     lineage_sources=[orig],parameter_sha256=p)
        raw = enc(model)
        result.append(dict(artifact=raw,identity=key(raw),parameters=p,history=history,manifest=manifest,
                           source=orig,expected=target.tolist(),
                           values=[decode(r.astype(np.float32),task) for r in target]))
    return result


def material(repo):
    files = collect(repo)
    groups = []
    for seed in (731,732,733):
        for task in ("semantic","skill"):
            case = read(repo,seed,task)
            g = design(repo,seed,task,True)
            base = enc(dict(cases=[dict(features=r.tolist()) for r in g["audit"]]))
            groups.append((base,derive(case,task,g)))
    files['src/lib.rs'] += '#[cfg(test)] mod derived;\n'
    files['src/derived.rs'] = TEST
    files['src/derived.json'] = enc(groups)
    return files


if __name__=="__main__":
    with threadpool_limits(limits=1):
        files = material(Path(sys.argv[1]))
    if sys.argv[2:]==["--pack"]:
        print(pack(files))
    else:
        print(json.dumps(execute(files,("native_five_roundtrip","--","--nocapture")),sort_keys=True,indent=2))
