//! Project recovered coefficients with the pinned upstream Rust implementations.
//! The shared driver passes through the already computed vector. No external actions.
#![forbid(unsafe_code)]
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::{Value,json};

const Q:i64=1<<24;
fn id(s:&str)->StableId{ StableId::new(s.to_owned()).unwrap() }
fn gen1()->Generation{Generation::new(1).unwrap()}
fn values(v:&Value)->Vec<i64>{ v.as_array().unwrap().iter().map(|x|x.as_i64().unwrap()).collect() }

fn projector(name:&str,n:usize,m:usize,w:Vec<i64>)->ModalityProjectorV1{
    assert_eq!(n*m,w.len());
    let modality=id(name);
    let bias=vec![0;m];
    let signature=canonical_modality_projector_digest_v1(&modality,gen1(),n,m,&w,&bias);
    let mut altered=w.clone();
    altered[0]^=1;
    assert!(matches!(ModalityProjectorV1::new(modality.clone(),gen1(),signature,n,m,altered,bias.clone()),Err(MultimodalStemError::ProjectorDigestMismatch)));
    ModalityProjectorV1::new(modality,gen1(),signature,n,m,w,bias).unwrap()
}

struct Carry(usize);
impl SharedEncoderDriver for Carry{
    fn encode(&mut self,r:&SharedEncoderRequestV1)->Result<SharedEncoderOutputV1,SharedEncoderDriverError>{
        self.0+=1;
        Ok(SharedEncoderOutputV1{
            request_id:r.request_id.clone(),generation:r.generation,encoder_digest:r.encoder_digest,
            input_digest:r.input_digest,feature_digest:canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24:r.input_features_q24.clone()
        })
    }
}

fn main(){
    let packet:Value=serde_json::from_reader(std::io::stdin().lock()).unwrap();
    let labels=values(&packet["labels"]);
    assert_eq!(labels.len(),198);
    let layers=vec![
        projector("stroke",384,198,values(&packet["stroke"])),
        projector("holes",9,10,values(&packet["holes"])),
        projector("series",2,128,values(&packet["series"])),
    ];
    let stem=MultimodalStemProjectionV1::new(gen1(),layers).unwrap();
    assert_eq!(stem.feature_width(),339);
    let manifest=stem.manifest_digest();
    let page=packet["page"].as_str().unwrap();
    let mut binding=Vec::new();
    binding.extend_from_slice(b"research.joint.pass-through.v1");
    binding.extend_from_slice(manifest.as_array());
    binding.extend_from_slice(page.as_bytes());
    for v in &labels{binding.extend_from_slice(&v.to_be_bytes());}
    let key=Digest32::of_bytes(&binding);
    let mut owner=SharedEncoderOwnerV1::new(key,gen1(),Carry(0)).unwrap();
    let names=["perception","memory","prediction","control","action","verification","learning"].map(id);
    let mut results=Vec::new();
    let mut rejected=0;
    for (i,row) in packet["cases"].as_array().unwrap().iter().enumerate(){
        let mut inputs=Vec::new();
        for name in ["stroke","holes","series"]{
            if !row[name].is_null(){inputs.push(ModalityInputV1{modality_id:id(name),features_q24:values(&row[name])});}
        }
        let req=MultimodalStemRequestV1{generation:gen1(),source_digest:canonical_multimodal_source_digest_v1(&inputs),modality_manifest_digest:manifest,inputs};
        if req.inputs.is_empty(){
            assert!(matches!(stem.project(&req),Err(MultimodalStemError::NoModalitiesPresent)));
            rejected+=1;continue
        }
        let answer=stem.project(&req).unwrap();
        if i<8{
            let mut swap=req.clone();swap.inputs.reverse();
            assert_eq!(answer,stem.project(&swap).unwrap());
            let mut wrong=req.clone();
            wrong.generation=Generation::new(2).unwrap();
            assert!(matches!(stem.project(&wrong),Err(MultimodalStemError::GenerationMismatch)));
            let mut bad=req.clone();bad.inputs[0].features_q24[0]^=1;
            assert!(matches!(stem.project(&bad),Err(MultimodalStemError::SourceDigestMismatch)));
            let mut stale=req.clone();stale.modality_manifest_digest=key;
            assert!(matches!(stem.project(&stale),Err(MultimodalStemError::ManifestDigestMismatch)));
            let mut dup=req.clone();dup.inputs=vec![dup.inputs[0].clone();2];dup.source_digest=canonical_multimodal_source_digest_v1(&dup.inputs);
            assert!(stem.project(&dup).is_err());
        }
        let source=answer.feature_vector_q24();
        let share=SharedEncoderRequestV1{
            request_id:id(&format!("item.{i}")),generation:gen1(),encoder_digest:key,
            input_digest:canonical_shared_encoder_input_digest_v1(source),input_features_q24:source.to_vec()
        };
        if i<8{
            let mut invalid=share.clone();invalid.input_features_q24[0]^=1;
            assert!(matches!(owner.encode_for_cells(&invalid,&names),Err(SharedEncoderError::InputDigestMismatch)));
            assert!(matches!(owner.encode_for_cells(&share,&vec![id("repeat");2]),Err(SharedEncoderError::DuplicateCellId(_))));
        }
        let batch=owner.encode_for_cells(&share,&names).unwrap();
        for name in &names{
            let view=batch.features_for_cell(name).unwrap();
            assert_eq!(view,source);
            assert!(std::ptr::eq(view,batch.feature_vector_q24()));
        }
        assert!(batch.features_for_cell(&id("foreign")).is_none());
        let v=batch.features_for_cell(&names[0]).unwrap();
        let mask=answer.missing_mask();
        for j in 0..3{assert_eq!(v[336+j],Q*((mask>>j) as i64&1));}
        let mut decision=-1;
        if mask&3==0{
            let mut f=[i64::MIN;10];
            for (j,&label) in labels.iter().enumerate(){
                let k=label as usize;
                f[k]=f[k].max(3*v[j]+v[198+k]);
            }
            let mut rank=[0usize,1,2,3,4,5,6,7,8,9];
            rank.sort_by_key(|&k|-f[k]);
            if 100*f[rank[0]]>=55*3*Q && 1000*(f[rank[0]]-f[rank[1]])>=22*3*Q{
                decision=rank[0] as i64;
            }
        }
        if mask&4==0{
            for j in 0..128{assert_eq!(v[208+j]%64,0);}
        }
        results.push(json!([mask,decision,answer.source_digest().to_string(),answer.stem_digest().to_string(),v]));
    }
    let calls=owner.into_driver().0;
    assert_eq!(calls,results.len());
    println!("{}",json!({"manifest":manifest.to_string(),"encoder":key.to_string(),"calls":calls,
        "no_modalities":rejected,"results":results}));
}
