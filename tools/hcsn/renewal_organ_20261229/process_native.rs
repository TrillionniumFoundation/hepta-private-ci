//! Exact CPU replay of the six analytic process rows through Hepta's Q24 projector.
use codex_hepta_neuron::{
    canonical_modality_projector_digest_v1, canonical_multimodal_source_digest_v1,
    ModalityInputV1, ModalityProjectorV1, MultimodalStemProjectionV1, MultimodalStemRequestV1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use std::io::{self, Read, Write};
const Q: i64 = 1 << 24;
const W: usize = 13;
const H: usize = 6;
const ROWS: usize = 4096;
use codex_hepta_neuron::{
    AffineEditConstraintV1, AffineEditGoalV1, FrozenAffineHeadV1, WeightEditBindingV1,
    WeightOutputGroupV1, WeightTargetV1, WeightDecoderV1, compile_affine_weight_edit_v1,
};
fn main() {
    let mut data=Vec::new();
    io::stdin().lock().take(16384).read_to_end(&mut data).unwrap();
    assert_eq!(data.len(),6*H*W*4);
    let id=StableId::new("modality:temporal-bits".to_string()).unwrap();
    let mut out=io::BufWriter::new(io::stdout().lock());
    let mut current=vec![0i64;H*W];
    let inputs = data.chunks_exact(H*W*4);
    for (stage,block) in inputs.enumerate() {
        let new:Vec<i64>=block.chunks_exact(4).map(|b| i32::from_le_bytes(b.try_into().unwrap())as i64).collect();
        let generation=Generation::new(1+stage as u64).unwrap();
        let state:Vec<u8>=current.iter().flat_map(|w| w.to_le_bytes()).collect();
        let binding=WeightEditBindingV1{
            checkpoint:Digest32::of_bytes(&state),
            encoder:Digest32::of_bytes(b"twelve literal address bits and enable flag"),
            state_schema:Digest32::of_bytes(b"process:six:13:q24:1"),
            decoder:Digest32::of_bytes(b"scale=(4096,128,128,128,128,128)"),
            objective:Digest32::of_bytes(b"preserve every specified linear response"),
        };
        let mut values=Vec::new();
        for a in current.chunks_exact(W) {
            values.extend(a.iter().map(|&v| v as f64/Q as f64));values.push(0.0);
        }
        let head=FrozenAffineHeadV1{binding:binding.clone(),
            groups:vec![WeightOutputGroupV1{target:WeightTargetV1::ContinuationQ,decoder:WeightDecoderV1::Affine,width:H}],
            feature_width:W,parameters:values};
        let mut c=vec![AffineEditConstraintV1{
            binding:binding.clone(),features:vec![0.;W],goal:AffineEditGoalV1::PreserveOutputs}];
        for j in 0..W {
            let mut x=vec![0.;W];x[j]=1.;
            let y=(0..H).map(|i|new[i*W+j]as f64/Q as f64).collect();
            c.push(AffineEditConstraintV1{binding:binding.clone(),features:x,goal:AffineEditGoalV1::ReplaceOutputs(y)});
        }
        let v=compile_affine_weight_edit_v1(&head,&c,2.0).unwrap();
        assert_eq!(v.maximum_output_residual,0.);
        assert_eq!(v.rank,W+1);
        for (i,row) in v.parameters.chunks_exact(W+1).enumerate(){
            assert_eq!(row[W],0.);
            for j in 0..W{assert_eq!(row[j]*Q as f64,new[i*W+j]as f64);}
        }
        let mut conflict=c[0].clone();
        conflict.goal=AffineEditGoalV1::ReplaceOutputs(vec![1.;H]);
        c.push(conflict);
        assert!(compile_affine_weight_edit_v1(&head,&c,2.0).is_err());
        current=v.parameters.chunks_exact(W+1).flat_map(|row|row[..W].iter().map(|u| (u*Q as f64)as i64)).collect();
        assert_eq!(new,current);
        let bias=vec![0;H];
        let digest=canonical_modality_projector_digest_v1(&id,generation,W,H,&current,&bias);
        let slot=ModalityProjectorV1::new(id.clone(),generation,digest,W,H,current.clone(),bias).unwrap();
        let stem=MultimodalStemProjectionV1::new(generation,vec![slot]).unwrap();
        writeln!(out,"{} {} {} {} {}",v.source_head_digest,v.request_digest,v.candidate_digest,v.delta_l2,stem.manifest_digest()).unwrap();
        for row in 0..ROWS {
            let features=(0..W).map(|j| if j==12 || (row>>j)&1==1 { Q } else { 0 }).collect();
            let inputs=vec![ModalityInputV1{modality_id:id.clone(),features_q24:features}];
            let request=MultimodalStemRequestV1{generation,source_digest:canonical_multimodal_source_digest_v1(&inputs),
                       inputs,modality_manifest_digest:stem.manifest_digest()};
            let y=stem.project(&request).unwrap();
            let z=y.feature_vector_q24();
            assert_eq!(y.missing_mask(),0);
            assert_eq!(z.len(),H+1);
            assert_eq!(z[H],0);
            for i in 0..H{
                let exact=(0..W).filter(|&j| j==12 || (row>>j)&1==1).map(|j|new[i*W+j]).sum::<i64>();
                assert_eq!(z[i],exact);
                out.write_all(&i32::try_from(z[i]).unwrap().to_le_bytes()).unwrap();
            }
            if row==0 {
                let mut a=request.clone();
                a.generation=Generation::new(99).unwrap();
                assert!(stem.project(&a).is_err());
                let mut a=request.clone();
                a.source_digest=Digest32::of_bytes(b"unbound");
                assert!(stem.project(&a).is_err());
                let mut a=request.clone();
                a.modality_manifest_digest=Digest32::of_bytes(b"bad");
                assert!(stem.project(&a).is_err());
                let mut a=request.clone();
                a.inputs.clear();
                assert!(stem.project(&a).is_err());
                let mut a=request.clone();
                a.inputs[0].features_q24[0]=9*Q;
                a.source_digest=canonical_multimodal_source_digest_v1(&a.inputs);
                assert!(stem.project(&a).is_err());
            }
        }
    }
    assert!(current.iter().all(|&v|v==0));
    out.flush().unwrap();
}
