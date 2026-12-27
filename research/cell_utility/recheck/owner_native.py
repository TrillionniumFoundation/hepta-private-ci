"""Recompute typed owner decisions through upstream Rust after both research rebuilds."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from .residual_rust2355 import collect,execute


TEST = r"""
use crate::{MemoryResidualCellV1,MemoryResidualValueV1};
use codex_hepta_types::Digest32;
use serde::Deserialize;
#[derive(Deserialize)]
struct Entry {
    artifact:String,
    identity:String,
    parameters:String,
    encoder:String,
    sources:Vec<String>,
    features:Vec<Vec<f32>>,
    expected:Vec<MemoryResidualValueV1>,
}
#[test]
fn owner_corrections() {
    let panel: Vec<Entry> = serde_json::from_str(include_str!("owner.json")).unwrap();
    assert_eq!(panel.len(),8);
    let mut decisions = 0;
    let mut hashes = std::collections::BTreeSet::new();
    for e in panel {
        let m=MemoryResidualCellV1::from_bytes(e.artifact.as_bytes(),
                                             e.identity.parse().unwrap()).unwrap();
        assert!(hashes.insert(e.parameters.clone()));
        assert_eq!(m.parameters_digest().to_string(),e.parameters);
        assert_eq!(m.lineage_sources(),e.sources.as_slice());
        assert_eq!(m.encoder_digest().to_string(),e.encoder);
        assert_eq!(e.expected.len(),8);
        assert_eq!(e.features.len(),8);
        for (row,gold) in e.features.iter().zip(e.expected) {
            let value=m.predict(row,e.encoder.parse().unwrap()).unwrap();
            assert_eq!(value.value,gold);
            assert!(m.predict(row,Digest32::ZERO).is_err());
            decisions+=1;
        }
    }
    println!("models={} decisions={} wrong_encoder_rejections={}",hashes.len(),decisions,decisions);
    assert_eq!(decisions,64);
}
"""


def panel(root,ref):
    cases = []
    for name,info in sorted(ref["paired"].items()):
        task = name[:-1]
        data = (root/(name+".json")).read_bytes()
        if sha256(data).hexdigest()!=info["shared"]["input_sha256"]:
            raise ValueError("input")
        owner = json.loads(data)
        rows = sorted((t for t in owner["owner_snapshot"]["records"] if t["record"]["kind"]==task),
                      key=lambda t:t["record"]["key"])
        features = {v["key"]:v["features"] for v in owner["feature_rows"] if v["kind"]==task}
        for method,param in sorted(info["methods"].items()):
            dest = root/(method+"_"+name+"_0")
            raw = (dest/(task+".native.json")).read_bytes()
            sha = json.loads((dest/"training-result.json").read_bytes())["native_sha256"]
            cases.append(dict(artifact=raw.decode(),identity=sha,parameters=param,
                              encoder=owner["encoder_sha256"],sources=sorted(v["source_id"] for v in rows),
                              features=[features[v["record"]["key"]] for v in rows],
                              expected=[dict(kind=task,**v["record"]["value"]) for v in rows]))
    return cases


def replay(files,root,ref):
    files["src/lib.rs"] += "#[cfg(test)] mod owner;\n"
    files["src/owner.rs"] = TEST
    files["src/owner.json"] = json.dumps(panel(root,ref),separators=(",",":"),sort_keys=True)
    out = execute(files,("owner_corrections","--","--nocapture"))
    if "models=8 decisions=64 wrong_encoder_rejections=64" not in out["report"]:
        raise ValueError("coverage")
    return out


if __name__=="__main__":
    ref = json.loads(Path(__file__).with_name("owner_compare.json").read_bytes())
    print(json.dumps(replay(collect(Path(sys.argv[1])),Path(sys.argv[2]),ref),sort_keys=True,indent=2))
