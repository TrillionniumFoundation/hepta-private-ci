use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32,Generation,StableId};
use std::fs::File;
use std::io::{Read,BufReader,BufWriter,Write};
use std::error::Error;
mod model;
use model::{Affine,Model};
const Q:i64=1<<24;
fn quantize(x:f32)->i64 {
    assert!(x.is_finite() && x.abs()<=8.);
    (f64::from(x)*(Q as f64)).round_ties_even() as i64
}
struct Driver {model:Model, calls:usize}
impl SharedEncoderDriver for Driver {
    fn encode(&mut self,r:&SharedEncoderRequestV1)->Result<SharedEncoderOutputV1,SharedEncoderDriverError>{
        if r.input_features_q24.len()!=32 { return Err(SharedEncoderDriverError::Rejected); }
        let x:Vec<f32>=r.input_features_q24.iter().map(|v|(*v as f32)/(Q as f32)).collect();
        let h=self.model.apply(&x);
        self.calls+=1;
        let f:Vec<i64>=h.iter().copied().map(quantize).collect();
        Ok(SharedEncoderOutputV1{request_id:r.request_id.clone(),generation:r.generation,
            encoder_digest:r.encoder_digest,input_digest:r.input_digest,
            feature_digest:canonical_shared_encoder_feature_digest_v1(&f),feature_vector_q24:f})
    }
}

fn main()->Result<(),Box<dyn Error>>{
    let a:Vec<String>=std::env::args().collect();
    let d:usize=a[1].parse()?;
    let n:usize=a[2].parse()?;
    assert!(matches!((d,n),(1024,24)|(2048,30)|(2560,38)));
    let file=File::open(&a[3])?;
    let digest=Digest32::of_reader(file,file_size(&a[3])?)?;
    assert_eq!(format!("{digest}"),a[4]);
    let mut weights=BufReader::new(File::open(&a[3])?);
    let network=Model::load(&mut weights,d,n);
    let generation=Generation::new(1)?;
    let mut owner=SharedEncoderOwnerV1::new(digest,generation,Driver{model:network,calls:0})?;
    let mut ids=Vec::new();
    let mut heads=Vec::new();
    for name in ["perc","mem","pred","ctrl","verify","act","learn"] {
        let id=StableId::new(format!("cell:{name}"))?;
        let a=Affine::read(&mut weights,4,d);
        let mut w:Vec<i64>=a.weights.into_iter().map(quantize).collect();
        let mut b:Vec<i64>=a.bias.into_iter().map(quantize).collect();
        // Two reserved, fixed metadata rows. They never select an action.
        w.resize(6*d,0);
        b.extend([0,Q/4]);
        let hd=canonical_cell_head_digest_v1(&id,generation,digest,d,4,&w,&b,Q/2);
        let head=CellHeadV1::new(id.clone(),generation,digest,hd,d,4,w,b,Q/2)?;
        heads.push(head);
        ids.push(id);
    }
    assert_eq!(weights.read(&mut [0u8;1])?,0);
    let mut inputs=BufReader::new(File::open(&a[5])?);
    let mut answers=BufWriter::new(File::create_new(&a[6])?);
    let mut tests=0;

    for j in 0..16 {
        let mut words=[0u8;32*8];
        inputs.read_exact(&mut words)?;
        let v:Vec<i64>=words.chunks_exact(8).map(|w|i64::from_le_bytes(w.try_into().expect("i64"))).collect();
        let r=SharedEncoderRequestV1 {request_id:StableId::new(format!("execution:row{j}"))?,
            generation,encoder_digest:digest,input_digest:canonical_shared_encoder_input_digest_v1(&v),
            input_features_q24:v};
        let mut stale=r.clone();
        stale.generation=Generation::new(2)?;
        assert!(matches!(owner.encode_for_cells(&stale,&ids),Err(SharedEncoderError::GenerationMismatch)));
        tests+=1;
        let batch=owner.encode_for_cells(&r,&ids)?;
        for x in batch.feature_vector_q24(){ answers.write_all(&x.to_le_bytes())?; }
        for (head,id) in heads.iter().zip(&ids){
            let f=batch.features_for_cell(id).expect("member");
            assert!(std::ptr::eq(f,batch.feature_vector_q24()));
            let y=head.evaluate(&batch)?;
            assert!(!y.abstain && y.value_q24==0 && y.uncertainty_q24==Q/4);
            for s in y.action_logits_q24.iter(){answers.write_all(&s.to_le_bytes())?;}
        }
    }
    assert_eq!(inputs.read(&mut [0u8;1])?,0);
    answers.flush()?;
    let driver=owner.into_driver();
    assert_eq!(driver.calls,16);
    println!("width {d} layers {n} forwards {} shared_reads {} stale_rejected {tests}",driver.calls,driver.calls*7);
    Ok(())
}
fn file_size(name:&str)->std::io::Result<u64>{Ok(std::fs::metadata(name)?.len())}
