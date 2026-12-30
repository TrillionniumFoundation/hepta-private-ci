//! Offline ABI check. Only typed 7-symbol pitch assignments and Q24 measurements.
use codex_hepta_neuron::{
    canonical_modality_projector_digest_v1, canonical_multimodal_source_digest_v1,
    ModalityInputV1, ModalityProjectorV1, MultimodalStemProjectionV1, MultimodalStemRequestV1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use serde::Deserialize;
use serde_json::json;
use std::io;
const Q: i64 = 1 << 24;
const NAMES: [&str; 3] = ["modality:audio", "modality:image", "modality:text"];
const WIDTHS: [usize; 3] = [21, 15, 10];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    generation: u64,
    permutation: [usize; 7],
    channels: [Vec<i64>; 3],
}

fn slot(i: usize) -> StableId {
    StableId::new(NAMES[i].to_owned()).unwrap()
}

fn make(i: usize, generation: Generation, cols: &[usize; 7]) -> ModalityProjectorV1 {
    let n = WIDTHS[i];
    let mut w = vec![0; n * n];
    for k in 0..n {
        let j = if i == 0 { k / 7 * 7 + cols[k % 7] - 1 } else { k };
        w[j * n + k] = Q;
    }
    let id = slot(i);
    let bias = vec![0; n];
    let digest = canonical_modality_projector_digest_v1(&id, generation, n, n, &w, &bias);
    ModalityProjectorV1::new(id, generation, digest, n, n, w, bias).unwrap()
}

fn main() {
    let input: Vec<Row> = serde_json::from_reader(io::stdin().lock()).unwrap();
    assert!((1..=512).contains(&input.len()));
    let mut out = Vec::new();
    let mut reject = 0;
    for r in input {
        let mut sorted = r.permutation;
        sorted.sort();
        assert_eq!(sorted, [1, 2, 3, 4, 5, 6, 7]);
        let generation = Generation::new(r.generation).unwrap();
        let stem = MultimodalStemProjectionV1::new(
            generation, (0..3).map(|i| make(i, generation, &r.permutation)).collect(),
        ).unwrap();
        for mask in 0..8 {
            let inputs: Vec<_> = (0..3).rev().filter(|i| mask & (1 << i) == 0)
                .map(|i| ModalityInputV1 { modality_id: slot(i), features_q24: r.channels[i].clone() })
                .collect();
            let source_digest = canonical_multimodal_source_digest_v1(&inputs);
            let mut request = MultimodalStemRequestV1 {
                generation, source_digest, inputs, modality_manifest_digest: stem.manifest_digest(),
            };
            if mask == 7 {
                assert!(stem.project(&request).is_err());
                reject += 1;
                continue;
            }
            let z = stem.project(&request).unwrap();
            assert_eq!(z.missing_mask(), mask);
            out.push(json!({
                "generation":r.generation,
                "feature_vector_q24":z.feature_vector_q24(),
                "source_digest":z.source_digest().to_string(),
                "modality_manifest_digest":z.manifest_digest().to_string(),
                "stem_digest":z.stem_digest().to_string(),
                "missing_mask":z.missing_mask()
            }));
            request.inputs.reverse();
            assert_eq!(z.stem_digest(), stem.project(&request).unwrap().stem_digest());
            request.source_digest = Digest32::of_bytes(b"different source");
            assert!(stem.project(&request).is_err());
            request.source_digest = source_digest;
            request.modality_manifest_digest = Digest32::of_bytes(b"other manifest");
            assert!(stem.project(&request).is_err());
            request.modality_manifest_digest = stem.manifest_digest();
            request.generation = Generation::new(r.generation + 1).unwrap();
            assert!(stem.project(&request).is_err());
            reject += 3;
        }
    }
    serde_json::to_writer(io::stdout().lock(), &json!({"rows":out,"rejected":reject})).unwrap();
}
