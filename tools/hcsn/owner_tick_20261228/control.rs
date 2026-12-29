use codex_hepta_infer_core::{NeuronFeatureRequestV1,NeuronFeatureReceiptV1,
    NeuronFeatureObservationV1,NeuronFeatureTerminalStatusV1,NeuronModelRuntimeTupleV1,
    build_neuron_feature_receipt_v1};
fn quantize(x:f32)->i64{
    assert!(x.is_finite() && x.abs()<=8.);
    (f64::from(x)*(Q as f64)).round_ties_even() as i64
}
fn footprint(key:&str)->u64{
    fs::read_to_string("/proc/self/status").unwrap().lines().find(|s|s.starts_with(key))
        .unwrap().split_whitespace().nth(1).unwrap().parse::<u64>().unwrap()*1024
}
fn prefix(old:Digest32,features:&[i64])->Digest32{
    let v:Vec<_>=features.iter().flat_map(|x|x.to_le_bytes()).collect();
    Digest32::of_parts(&[old.as_array(),&v])
}
struct Control{
    model:Model,
    heads:Vec<Affine>,
    cfg:NeuronRuntimeConfigV1,
    store:Shared,
}
impl NeuronInferenceControlPort for Control {
    fn execute_feature(&mut self,r:&NeuronFeatureRequestV1)->Result<NeuronFeatureReceiptV1,NeuronModelError>{
        let started=std::time::Instant::now();
        let c=&self.cfg;
        if r.feature_vector_q24.len()!=32 || r.expected_output_width!=8 || r.generation!=c.generation
            || r.model_id!=c.model_id || r.weights_digest!=c.weights_digest
            || r.encoder_digest!=c.encoder_digest || r.head_digest!=c.head_digest{
            return Err(NeuronModelError::Rejected);
        }
        let mut s=self.store.borrow_mut();
        s.calls+=1;
        self.model.restore(&s.frozen.values);
        let x:Vec<_>=r.feature_vector_q24.iter().map(|z|*z as f32/Q as f32).collect();
        let h:Vec<_>=self.model.apply(&x).into_iter().map(quantize).collect();
        let mut scores=Vec::new();
        for a in &self.heads{
            for (w,b) in a.weights.chunks_exact(h.len()).zip(&a.bias){
                let sum:i128=w.iter().zip(&h).map(|(u,v)|quantize(*u) as i128 * *v as i128).sum();
                let y=(sum+quantize(*b) as i128*Q as i128)/Q as i128;
                scores.push(i64::try_from(y).unwrap());
            }
        }
        let mut forecast=[0;8];
        for j in 0..4 {forecast[j]=2*scores[8+j]-Q;forecast[j+4]=scores[j+4];}
        let previous=s.frozen.forecast;
        let next=Frame{values:self.model.snapshot(),forecast,prefix:prefix(s.frozen.prefix,&r.feature_vector_q24)};
        let tuple=NeuronModelRuntimeTupleV1{model_id:c.model_id.clone(),
            model_manifest_digest:c.model_manifest_digest,weights_digest:c.weights_digest,
            tokenizer_digest:c.tokenizer_digest,preprocessor_digest:c.preprocessor_digest,
            quantization_digest:c.quantization_digest,runtime_digest:c.runtime_digest,device_digest:c.device_digest};
        let obs=NeuronFeatureObservationV1{encoder_digest:r.encoder_digest,head_digest:r.head_digest,
            drive_q24:scores[..8].to_vec(),prediction_q24:previous.to_vec(),queue_age_micros:0,
            observed_memory_bytes:footprint("VmRSS:"),transient_allocation_bytes:footprint("VmHWM:"),
            latency_micros:u64::try_from(started.elapsed().as_micros()).unwrap().max(1),
            status:NeuronFeatureTerminalStatusV1::Succeeded};
        let receipt=build_neuron_feature_receipt_v1(r,tuple,obs).map_err(|_|NeuronModelError::Rejected)?;
        s.prepared=Some(next);
        println!("compute {} {:?} {:?}",receipt.receipt_digest,scores,previous);
        Ok(receipt)
    }
}
