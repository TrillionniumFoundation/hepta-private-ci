//! Exact CPU replay of the joint context selector through Hepta's Q24 projector.
use codex_hepta_neuron::{
    canonical_modality_projector_digest_v1, canonical_multimodal_source_digest_v1,
    ModalityInputV1, ModalityProjectorV1, MultimodalStemProjectionV1, MultimodalStemRequestV1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use std::io::{self, Read, Write};
const Q: i64 = 1 << 24;
const W: usize = 973;
const H: usize = 49;
const ROWS: usize = 768;
use codex_hepta_neuron::{
    AffineEditConstraintV1, AffineEditGoalV1, FrozenAffineHeadV1, WeightEditBindingV1,
    WeightOutputGroupV1, WeightTargetV1, WeightDecoderV1, compile_affine_weight_edit_v1,
};
fn rebuild(stage: usize, raw: &[u8], previous: &[u8], writer: &mut impl Write) -> Vec<u8> {
    let mut built = previous.to_vec();
    let start = 598 + 75 * (stage - 1);
    for lo in (0..H).step_by(16) {
        let n = 16.min(H - lo);
        let bind = WeightEditBindingV1 {
            checkpoint: Digest32::of_bytes(previous),
            encoder: Digest32::of_bytes(format!("context:{}:75", start).as_bytes()),
            state_schema: Digest32::of_bytes(b"voice:598+375:v1"),
            decoder: Digest32::of_bytes(format!("score:{}:{}", lo, n).as_bytes()),
            objective: Digest32::of_bytes(b"unit reward for choosing bound pseudo-program"),
        };
        let head = FrozenAffineHeadV1 {
            binding: bind.clone(),
            groups: vec![WeightOutputGroupV1{target: WeightTargetV1::ContinuationQ,
                      decoder: WeightDecoderV1::Affine, width:n}],
            feature_width:75, parameters: vec![0.0; n*76],
        };
        let mut constraints = vec![AffineEditConstraintV1{
            binding:bind.clone(), features:vec![0.0;75], goal: AffineEditGoalV1::PreserveOutputs,
        }];
        for j in 0..75 {
            let scores=(lo..lo+n).map(|k| f64::from(raw[k*W+start+j])).collect();
            let mut x=vec![0.0;75];
            x[j]=1.0;
            constraints.push(AffineEditConstraintV1{binding:bind.clone(),features:x,
                             goal:AffineEditGoalV1::ReplaceOutputs(scores)});
        }
        let v=compile_affine_weight_edit_v1(&head,&constraints,9.0).unwrap();
        assert_eq!(v.rank,76);
        assert_eq!(v.maximum_output_residual,0.0);
        writeln!(writer,"{} {} {} {}", v.source_head_digest, v.request_digest,
                 v.candidate_digest, v.delta_l2).unwrap();
        for (k,row) in v.parameters.chunks_exact(76).enumerate(){
            assert_eq!(row[75],0.0);
            for (j,&value) in row[..75].iter().enumerate() {
                assert!(value==0.0 || value==1.0);
                let index=(lo+k)*W+start+j;
                assert_eq!(previous[index],0);
                built[index]=value as u8;
            }
        }
        let mut conflict=constraints[0].clone();
        conflict.goal=AffineEditGoalV1::ReplaceOutputs(vec![1.0;n]);
        constraints.push(conflict);
        assert!(compile_affine_weight_edit_v1(&head,&constraints,9.0).is_err());
    }
    assert_eq!(built,raw);
    built
}
fn main() {
    let mut data = Vec::new();
    io::stdin().lock().take(2_000_000).read_to_end(&mut data).unwrap();
    assert_eq!(data.len(), 6 * (H * W + 2 * ROWS));
    let mut writer = io::BufWriter::new(io::stdout().lock());
    let id = StableId::new("modality:voice-context".to_string()).unwrap();
    let mut active = Vec::new();
    for (stage, block) in data.chunks_exact(H * W + 2 * ROWS).enumerate() {
        let generation = Generation::new(1 + stage as u64).unwrap();
        let (raw, queries) = block.split_at(H * W);
        active=if stage==0{raw.to_vec()}else{rebuild(stage,raw,&active,&mut writer)};
        let weights: Vec<i64> = active.iter().map(|&x| {
            assert!(x <= 1);
            Q * i64::from(x)
        }).collect();
        let bias = vec![0; H];
        let digest = canonical_modality_projector_digest_v1(&id, generation, W, H, &weights, &bias);
        let slot = ModalityProjectorV1::new(id.clone(), generation, digest, W, H, weights, bias).unwrap();
        let stem = MultimodalStemProjectionV1::new(generation, vec![slot]).unwrap();
        writeln!(writer, "{}", stem.manifest_digest()).unwrap();
        let events = queries.chunks_exact(2).map(|pair| usize::from(u16::from_le_bytes([pair[0], pair[1]])));
        for (row, k) in (0..W).chain(events).enumerate() {
            assert!(k < W && (row < W || k < 598 + 75 * stage));
            let mut features = vec![0; W];
            features[k] = Q;
            let inputs = vec![ModalityInputV1 {modality_id: id.clone(), features_q24: features}];
            let request = MultimodalStemRequestV1 {
                generation, source_digest: canonical_multimodal_source_digest_v1(&inputs),
                inputs, modality_manifest_digest: stem.manifest_digest(),
            };
            let y = stem.project(&request).unwrap();
            let v = y.feature_vector_q24();
            assert_eq!(y.missing_mask(), 0);
            assert_eq!(v.len(), H + 1);
            assert_eq!(v[H], 0);
            assert!(v[..H].iter().all(|&x| x == 0 || x == Q));
            let hits: Vec<_> = (0..H).filter(|&r| v[r] == Q).collect();
            assert_eq!(hits.len(), usize::from(k < 598 + 75 * stage));
            writeln!(writer, "{} {} {}", hits.first().copied().unwrap_or(H), y.source_digest(), y.stem_digest()).unwrap();
            if row == 0 {
                let mut a = request.clone();
                a.generation = Generation::new(7).unwrap();
                assert!(stem.project(&a).is_err());
                let mut a = request.clone();
                a.source_digest = Digest32::of_bytes(b"unbound");
                assert!(stem.project(&a).is_err());
                let mut a = request.clone();
                a.modality_manifest_digest = Digest32::of_bytes(b"unbound");
                assert!(stem.project(&a).is_err());
                let mut a = request.clone();
                a.inputs.clear();
                assert!(stem.project(&a).is_err());
                let mut a = request.clone();
                a.inputs[0].features_q24[0] = Q * 9;
                a.source_digest = canonical_multimodal_source_digest_v1(&a.inputs);
                assert!(stem.project(&a).is_err());
            }
        }
    }
    writer.flush().unwrap();
}
