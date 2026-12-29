//! Exercise only the public PFT parameter shard codec, verifier and file APIs.
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use std::fs::File;

type Enc = PftParameterEncodingV1;
type Source = PftParameterShardV1;
type Spec = PftParameterShardSpecV1;
type Binding = PftBoundaryBindingV1;

fn d(v: &str) -> Digest32 {
    Digest32::of_bytes(v.as_bytes())
}
fn entry(i: u32, n: usize, h: Digest32, layout: &str) -> Source {
    assert_eq!(n % 4, 0);
    Source {
        spec: Spec {
            owner: i,
            parameters: (n / 4) as u64,
            encoding: Enc::Float32LittleEndian,
            layout_digest: d(layout),
        },
        bytes_digest: h,
    }
}
fn bind(s: &[Source], kind: &str, graph: Digest32, full: Digest32) -> Binding {
    let mut layout = format!("HCSN.fit.v1/{kind}/le-f32/{graph}");
    for r in s {
        layout.push_str(&format!(
            "/{}/{}/{}",
            r.spec.owner, r.spec.layout_digest, r.spec.parameters
        ));
    }
    // Offline shape fixtures. No optimizer job, publication or training claim.
    Binding {
        operation_id: StableId::new("offline.bytes").unwrap(),
        request_digest: d("fixture.request"),
        training_code_digest: d("fixture.no_training"),
        runtime_tuple_digest: d("fixture.cpu"),
        graph_digest: graph,
        variable_metric_digest: d("fixture.variables"),
        residual_metric_digest: d("fixture.residual"),
        variable_layout_digest: d(&layout),
        batch_measure_digest: d("fixture.empty"),
        base_checkpoint_digest: full,
        dataset_digest: d("fixture.no_dataset"),
        boundary_digest: d("fixture.no_boundary"),
        target_generation: Generation::new(1).unwrap(),
        outer_step_budget: 1,
        logical_owners: s.len() as u32,
        trainable_parameters: s.iter().map(|x| x.spec.parameters).sum(),
    }
}
fn specs(s: &[Source]) -> Vec<Spec> {
    s.iter().map(|x| x.spec.clone()).collect()
}

use super::{bytes, from_s, write_new};
use serde_json::{Value, json};
use std::fs;
use std::path::Path;

pub const RELEASE: &str = "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2";
fn pin(data: &[u8]) -> Digest32 {
    Digest32::of_bytes(data)
}

pub struct Package {
    pub width: usize,
    pub layers: usize,
    pub graph: Digest32,
    pub full: Digest32,
    pub tensors: Value,
    pub model: Digest32,
    binding: Binding,
    spec: Vec<Spec>,
    manifest: Vec<u8>,
    manifest_sha: Digest32,
}
fn encoded(r: &PftParameterShardRetentionReceiptV1) -> Value {
    let b = &r.binding;
    json!([
        r.manifest_digest.to_string(),
        b.operation_id.as_str(),
        b.request_digest.to_string(),
        b.training_code_digest.to_string(),
        b.runtime_tuple_digest.to_string(),
        b.graph_digest.to_string(),
        b.variable_metric_digest.to_string(),
        b.residual_metric_digest.to_string(),
        b.variable_layout_digest.to_string(),
        b.batch_measure_digest.to_string(),
        b.base_checkpoint_digest.to_string(),
        b.dataset_digest.to_string(),
        b.boundary_digest.to_string(),
        b.target_generation.get(),
        b.outer_step_budget,
        b.logical_owners,
        b.trainable_parameters
    ])
}
impl Package {
    pub fn check(tag: &str) -> Self {
        let (width, layers, graph_sha, msha): (usize, usize, &str, &str) = match tag {
            "0.1B" => (
                1024,
                24,
                "652e7d38d8aa90d345e720624ac09a4ad63c27a8dd5dfaa72ab396c83ecc3a34",
                "17a1bf9b5cfa7f50c9e1d9595be19574e4d895c05fcd0799ed5ad87653c7e7f8",
            ),
            "0.5B" => (
                2048,
                30,
                "99d60727e343749c843899356ac8863ec64451cc21a1aff1f5d6d9a7a5066e4e",
                "96e4bbfb9b1f19be56a8c9f972087ba625881548e1b5c6f61e2794b34e2b6fd4",
            ),
            "1B" => (
                2560,
                38,
                "8ff83859f30a4f26dc0cf12279b2afea9f996d22e8f5f14b04d056f8d5210e39",
                "68d4dab4ac9b29791cc72864a02afd31c122fe836d27eb219c6d2f3eaa689bd9",
            ),
            _ => panic!("preset"),
        };
        let raw = fs::read("model/graph.json").unwrap();
        let graph = pin(&raw);
        assert!(graph == from_s(graph_sha), "graph pin");
        let g: Value = serde_json::from_slice(&raw).unwrap();
        assert!(
            g["preset"] == tag
                && g["version"] == 1
                && g["width"] == width
                && g["layers"] == layers
                && g["gain_f32le"] == "0000803e",
            "graph schema"
        );
        let full = from_s(g["full_stream_sha256"].as_str().unwrap());
        let spec_source = fs::read("model/manifest.json").unwrap();
        assert!(
            pin(&spec_source) == from_s(g["manifest_sha256"].as_str().unwrap()),
            "tensor manifest"
        );
        let layout: Value = serde_json::from_slice(&spec_source).unwrap();
        assert!(
            layout["sha256"] == g["full_stream_sha256"] && layout["bytes"] == g["full_bytes"],
            "stream link"
        );
        let a = ["book", "head"]
            .iter()
            .enumerate()
            .map(|(i, k)| {
                let n = g[format!("{k}_bytes")].as_u64().unwrap() as usize;
                entry(
                    i as u32,
                    n,
                    from_s(g[format!("{k}_sha256")].as_str().unwrap()),
                    &format!("HCSN.fit.v1/compact/le-f32/{graph}/{k}/{}", n / 4),
                )
            })
            .collect::<Vec<_>>();
        assert!(
            a[0].spec.parameters == (4 * width + 1) as u64
                && a[1].spec.parameters == (28 * (width + 1)) as u64
        );
        let binding = bind(&a, "compact", graph, full);
        let manifest = fs::read("model/pft.bin").unwrap();
        let manifest_sha = from_s(msha);
        assert!(pin(&manifest) == manifest_sha, "PFT manifest");
        assert_eq!(
            encode_pft_parameter_shards_v1(&binding, &a).unwrap(),
            manifest
        );
        let spec = specs(&a);
        assert_eq!(
            decode_pft_parameter_shards_v1(&binding, &spec, &manifest).unwrap(),
            a
        );
        let model = Digest32::of_parts(&[
            b"HCSN.native-composition.1",
            from_s(RELEASE).as_array(),
            graph.as_array(),
            full.as_array(),
            manifest_sha.as_array(),
            b"LE-F32.scalar-v1/Q24.i64/recurrent-BA/lagged-PRED-MEM/ACT-guard-v1",
        ]);
        Self {
            width,
            layers,
            model,
            full,
            graph,
            tensors: layout["tensors"].clone(),
            binding,
            spec,
            manifest,
            manifest_sha,
        }
    }
    pub fn stage(&self) {
        let take = |name: &str| fs::read(Path::new("staging").join(name)).unwrap();
        let book = take("book.f32");
        let head = take("head.f32");
        let targets =
            [0, 1].map(|i| CreateOnlyArtifactFile::create(format!("model/owner{i}.bin")).unwrap());
        let receipt = retain_pft_parameter_shards_v1(
            &self.binding,
            &self.spec,
            &self.manifest,
            &[&book, &head],
            Vec::from(targets),
        )
        .unwrap();
        assert!(receipt.manifest_digest == self.manifest_sha && receipt.binding == self.binding);
        write_new("model/retention.json", &bytes(&encoded(&receipt)));
    }
    pub fn load(&self) -> (Vec<f32>, Vec<f32>) {
        let receipt = PftParameterShardRetentionReceiptV1 {
            binding: self.binding.clone(),
            manifest_digest: self.manifest_sha,
        };
        assert!(
            fs::read("model/retention.json").unwrap() == bytes(&encoded(&receipt)),
            "retention mismatch"
        );
        let files = [0, 1].map(|i| File::open(format!("model/owner{i}.bin")).unwrap());
        let obj = load_pft_parameter_shards_v1(
            &self.binding,
            &self.spec,
            &self.manifest,
            &receipt,
            Vec::from(files),
            self.binding.trainable_parameters * 4,
        )
        .expect("PFT load");
        assert_eq!(obj.verified().manifest_digest(), self.manifest_sha);
        let decode = |i: usize| {
            obj.payloads()[i]
                .chunks_exact(4)
                .map(|x| {
                    let v = f32::from_le_bytes(x.try_into().unwrap());
                    assert!(v.is_finite());
                    v
                })
                .collect::<Vec<_>>()
        };
        (decode(0), decode(1))
    }
}
