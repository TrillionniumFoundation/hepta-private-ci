//! Side-effect-free, local metadata owner plus numerical routing.
//! Compile as hepta-neuron/examples/native_binding.rs in the clean pinned tree.
#![allow(dead_code)]
#[path = "../../hepta-learning-artifacts/src/cell_parameter_bundle.rs"]
mod cell_parameter_bundle;
#[path = "../../hepta-learning-artifacts/src/cell_parameter_bundle_owner.rs"]
mod cell_parameter_bundle_owner;
#[path = "../../hepta-intelligence/src/cell_circuit_route.rs"]
mod route;
use cell_parameter_bundle::*;
use cell_parameter_bundle_owner::CellParameterBundleOwnerV1;
use codex_hepta_neuron::*;
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use serde_json::{Value, json};
use std::io::{Read, Seek, SeekFrom};

const Q: i64 = 1 << 24;
fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn gen1() -> Generation {
    Generation::new(1).unwrap()
}
fn pin(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn digest(row: &Value, name: &str) -> Digest32 {
    row[name].as_str().unwrap().parse().unwrap()
}
fn reference(name: &str, hash: Digest32, n: u64) -> CasArtifactRefV1 {
    CasArtifactRefV1 {
        artifact_id: id(name),
        content_digest: hash,
        encoded_size_bytes: n,
        manifest_digest: pin(&format!("offline.fixture:{name}:{hash}:{n}")),
        compatibility_digest: pin("fixture.f32le"),
    }
}
fn component(name: &str, a: CasArtifactRefV1, clone: bool) -> CellComponentRefV1 {
    CellComponentRefV1 {
        component_id: id(name),
        mode: if clone {
            CellComponentModeV1::Cloned
        } else {
            CellComponentModeV1::Reinitialized
        },
        source_artifact_digest: clone.then_some(a.content_digest),
        artifact: a,
        compatibility_digest: pin("fixture.components"),
    }
}
fn bundle(
    shared: CasArtifactRefV1,
    head: CasArtifactRefV1,
    old: Option<&CellParameterBundleV1>,
) -> CellParameterBundleV1 {
    let child = old.is_some();
    let adapter = b"diagnostic.identity.v1";
    let adapter = reference(
        "fixture.adapter",
        Digest32::of_bytes(adapter),
        adapter.len() as u64,
    );
    let manifest = CellArtifactManifestV1::from_entries(
        id("fixture.manifest"),
        vec![shared.clone(), adapter.clone(), head.clone()],
    )
    .unwrap();
    let mut bundle = CellParameterBundleV1 {
        bundle_id: id(if child {
            "fixture.child"
        } else {
            "fixture.base"
        }),
        identity: CellIdentityV1 {
            cell_id: id("fixture.cell"),
            child_id: id("fixture.instance"),
            generation: Generation::new(if child { 2 } else { 1 }).unwrap(),
            scope_digest: pin("fixture.scope"),
            lineage_digest: Digest32::ZERO,
        },
        parent_predecessor: old.map(|x| CellBundlePredecessorV1 {
            bundle_id: x.bundle_id.clone(),
            bundle_digest: x.bundle_digest,
            generation: x.identity.generation,
            lineage_digest: x.identity.lineage_digest,
        }),
        shared_base: shared,
        adapter: component("adapter", adapter, child),
        head: component("head", head, false),
        state_schema_digest: pin("fixture.schema"),
        optimizer_lineage_digest: pin("fixture.no-optimizer"),
        artifact_manifest: manifest,
        rollback_target: None,
        bundle_digest: Digest32::ZERO,
    };
    bundle.seal().unwrap();
    bundle.validate().unwrap();
    bundle
}
fn chain(row: &Value, split: bool) -> String {
    let n = row["prefix_bytes"].as_u64().unwrap();
    let m = row["head_bytes"].as_u64().unwrap();
    let enc = if split {
        reference("core", digest(row, "prefix_sha256"), n)
    } else {
        reference("whole", digest(row, "whole"), n + m)
    };
    let second = if split {
        enc.clone()
    } else {
        reference("whole", digest(row, "changed"), n + m)
    };
    let base = bundle(enc, reference("head.v1", digest(row, "head"), m), None);
    let next = bundle(
        second,
        reference("head.v2", digest(row, "child"), m),
        Some(&base),
    );
    let mut owner = CellParameterBundleOwnerV1::new(pin("fixture.scope")).unwrap();
    let first = owner.append(owner.head_digest(), base.clone()).unwrap();
    assert_eq!(first.authority, AuthorityPosture::DENY_ALL);
    assert!(matches!(
        owner.append(Digest32::ZERO, next.clone()),
        Err(CellParameterBundleErrorV1::CasConflict)
    ));
    let mut broken = next.clone();
    broken.artifact_manifest.entries.pop();
    assert!(broken.seal().is_err());
    let mut clone_claim = next.clone();
    clone_claim.head.mode = CellComponentModeV1::Cloned;
    clone_claim.head.source_artifact_digest = Some(clone_claim.head.artifact.content_digest);
    clone_claim.seal().unwrap();
    assert!(matches!(
        owner.append(first.head_digest, clone_claim),
        Err(CellParameterBundleErrorV1::MalformedInheritance(_))
    ));
    assert_eq!(owner.records().len(), 1);
    if !split {
        assert!(matches!(
            owner.append(first.head_digest, next),
            Err(CellParameterBundleErrorV1::MalformedInheritance(
                "shared base replacement requires a separate qualified contract"
            ))
        ));
        assert_eq!(owner.records().len(), 1);
        return "new_whole_base_rejected".to_string();
    }
    let second = owner.append(first.head_digest, next.clone()).unwrap();
    assert_eq!(second.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(second.sequence, 2);
    assert_eq!(
        owner.append(first.head_digest, next).unwrap().disposition,
        CellParameterBundleAppendDispositionV1::IdempotentReplay
    );
    assert_eq!(owner.records().len(), 2);
    second.bundle_digest.to_string()
}

struct Echo;
impl SharedEncoderDriver for Echo {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}
fn head(name: &str, d: usize, w: Vec<i64>, b: Vec<i64>) -> CellHeadV1 {
    let enc = pin("identity");
    let cell = id(name);
    let digest = canonical_cell_head_digest_v1(&cell, gen1(), enc, d, 4, &w, &b, 0);
    CellHeadV1::new(cell, gen1(), enc, digest, d, 4, w, b, 0).unwrap()
}
fn eval(row: &Value, bytes: &[u8], which: usize) -> Value {
    let d = row["width"].as_u64().unwrap() as usize;
    let raw: Vec<f64> = bytes[which * 4 * (d + 1) * 4..(which + 1) * 4 * (d + 1) * 4]
        .chunks_exact(4)
        .map(|x| f32::from_le_bytes(x.try_into().unwrap()) as f64)
        .collect();
    let q = |v: f64| (v * Q as f64).round_ties_even() as i64;
    let mut w = Vec::new();
    let mut b = Vec::new();
    let norm2 = raw[..d].iter().map(|v| v * v).sum::<f64>();
    assert!(norm2 > 0.);
    // Deterministic synthetic key, chosen to make row 0 contribute about +0.12 before bias.
    let key = raw[..d]
        .iter()
        .map(|v| q(0.12 * v / norm2))
        .collect::<Vec<_>>();
    assert!(key.iter().all(|x| (-8 * Q..=8 * Q).contains(x)));
    let mut scores = Vec::new();
    for r in raw.chunks_exact(d + 1) {
        w.extend(r[..d].iter().copied().map(q));
        b.push(q(r[d]));
        scores.push(
            r[d] + r[..d]
                .iter()
                .zip(&key)
                .map(|(v, x)| v * (*x as f64 / Q as f64))
                .sum::<f64>(),
        );
    }
    w.resize(6 * d, 0);
    b.resize(6, 0);
    let enc = pin("identity");
    let mut ids = vec![id("router")];
    let branches = (0..4)
        .map(|i| {
            let name = format!("child.{i}");
            ids.push(id(&name));
            route::CellCircuitBranchV1 {
                edge_id: id(&format!("branch.{i}")),
                head: head(&name, d, vec![0; 6 * d], vec![0; 6]),
            }
        })
        .collect::<Vec<_>>();
    let req = SharedEncoderRequestV1 {
        request_id: id("probe"),
        generation: gen1(),
        encoder_digest: enc,
        input_digest: canonical_shared_encoder_input_digest_v1(&key),
        input_features_q24: key,
    };
    let batch = SharedEncoderOwnerV1::new(enc, gen1(), Echo)
        .unwrap()
        .encode_for_cells(&req, &ids)
        .unwrap();
    let route = |u| {
        let mut bias = b.clone();
        bias[5] = u;
        let policy = route::CellCircuitRoutePolicyV1::new(
            head("router", d, w.clone(), bias),
            branches.clone(),
            id("abstain"),
            pin("in"),
            pin("out"),
            (Q + 24) / 25,
        )
        .unwrap();
        let decision = policy.evaluate_route(&batch).unwrap();
        let selected = policy.evaluate_selected(&decision, &batch).unwrap();
        assert_eq!(
            decision.selected_edge().as_str() == "abstain",
            selected.is_none()
        );
        decision.selected_edge().to_string()
    };
    let chosen = route(0);
    assert_eq!(route(Q), "abstain");
    let pick = |skip: Option<usize>| {
        let mut order = (0..4).filter(|i| Some(*i) != skip).collect::<Vec<_>>();
        order.sort_by(|a, b| scores[*b].total_cmp(&scores[*a]));
        if scores[order[0]] - scores[order[1]].max(0.) >= 0.04 {
            format!("branch.{}", order[0])
        } else {
            "abstain".to_string()
        }
    };
    json!({"head":if which==5{"ACT"}else{"PERC"},"synthetic_scores_f64":scores,
 "stem_rule_all_legal":pick(None),"stem_rule_disallow_first":pick(Some(0)),
 "native_margin_zero_u":chosen,"native_margin_forced_u":"abstain"})
}
fn main() {
    let base = std::path::PathBuf::from(std::env::args_os().nth(1).unwrap());
    let items: Vec<Value> = serde_json::from_reader(std::io::stdin().lock()).unwrap();
    assert_eq!(items.len(), 3);
    let mut results = Vec::new();
    for row in &items {
        let name = row["size"].as_str().unwrap();
        assert!(matches!(name, "0.1B" | "0.5B" | "1B"));
        let mut f = std::fs::File::open(base.join(format!("{name}.f32"))).unwrap();
        f.seek(SeekFrom::Start(row["prefix_bytes"].as_u64().unwrap()))
            .unwrap();
        let mut tail = vec![0; row["head_bytes"].as_u64().unwrap() as usize];
        f.read_exact(&mut tail).unwrap();
        assert_eq!(Digest32::of_bytes(&tail), digest(row, "head"));
        results.push(json!({"size":name,"whole_successor":chain(row,false),"split_child_bundle":chain(row,true),
   "split_records":2,"idempotent_replay":true,"authority":"DENY_ALL",
   "routes":[eval(row,&tail,5),eval(row,&tail,0)]}));
    }
    println!("{}", serde_json::to_string(&results).unwrap());
}
