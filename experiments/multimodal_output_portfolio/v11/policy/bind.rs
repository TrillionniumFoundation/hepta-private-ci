//! Offline demonstration. No effect authority is conferred by this program.
use codex_hepta_ndu::{evaluate_generation_rollout_v1, GenerationRolloutPinsV1};
use codex_hepta_neuron::{
    canonical_shared_encoder_feature_digest_v1 as feature_hash,
    canonical_shared_encoder_input_digest_v1 as input_hash, SharedEncoderDriver,
    SharedEncoderDriverError, SharedEncoderOutputV1, SharedEncoderOwnerV1, SharedEncoderRequestV1,
};
use codex_hepta_types::{AuthorityPosture, Digest32, Generation, StableId};
use std::io::{self, Read};
use std::str::FromStr;

const Q: i64 = 1 << 24;

struct Calibration {
    calls: usize,
    parameters: Vec<f64>,
}

impl SharedEncoderDriver for Calibration {
    fn encode(&mut self, req: &SharedEncoderRequestV1) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls += 1;
        let input = &req.input_features_q24;
        if input.len() != 20 {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let mut out = Vec::with_capacity(16);
        for j in 0..4 {
            let scores = &input[4*j..4*j+4];
            let present = input[16+j];
            if present == 0 && scores.iter().all(|&s| s == 0) {
                out.extend([Q/4; 4]);
            } else if present == Q {
                let w = &self.parameters[20*j..20*j+20];
                let logits: [f64;4] = std::array::from_fn(|k| {
                    let mut a = w[16+k];
                    for i in 0..4 {
                        a += w[4*i+k] * (scores[i] as f64 / Q as f64);
                    }
                    a
                });
                let max = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
                let masses = logits.map(|a| (a-max).exp());
                let total: f64 = masses.iter().sum();
                if !total.is_finite() || total <= 0. {
                    return Err(SharedEncoderDriverError::Rejected);
                }
                out.extend(masses.map(|a| (a / total * Q as f64).round() as i64));
            } else {
                return Err(SharedEncoderDriverError::Rejected);
            }
        }
        Ok(SharedEncoderOutputV1 {
            request_id: req.request_id.clone(),
            generation: req.generation,
            encoder_digest: req.encoder_digest,
            input_digest: req.input_digest,
            feature_digest: feature_hash(&out),
            feature_vector_q24: out,
        })
    }
}

fn encode(text: &str) {
    let mut rows = text.lines();
    let params = rows.next().unwrap();
    let parameters: Vec<f64> = params.split_whitespace().map(|x| x.parse().unwrap()).collect();
    assert!(parameters.len() == 80 && parameters.iter().all(|x| x.is_finite()));
    let encoder_digest = Digest32::of_bytes(params.as_bytes());
    let generation = Generation::new(1).unwrap();
    let mut owner = SharedEncoderOwnerV1::new(encoder_digest, generation, Calibration {calls: 0, parameters}).unwrap();
    let cells = ["text","audio","image","video"].map(|x| StableId::new(x).unwrap());
    let mut count = 0;
    for (i,line) in rows.enumerate() {
        let data: Vec<i64> = line.split_whitespace().map(|x| x.parse().unwrap()).collect();
        let req = SharedEncoderRequestV1 {
            request_id: StableId::new(&format!("omni:{}",i+1)).unwrap(),
            generation,
            encoder_digest,
            input_digest: input_hash(&data),
            input_features_q24: data,
        };
        let result = owner.encode_for_cells(&req, &cells).unwrap();
        let features = result.feature_vector_q24();
        for cell in &cells {
            assert!(std::ptr::eq(result.features_for_cell(cell).unwrap(),features));
        }
        assert_eq!(features.len(),16);
        println!("{} {} {}",req.input_digest,result.feature_digest(),
            features.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(" "));
        count += 1;
    }
    assert!(count>0);
    assert_eq!(owner.into_driver().calls, count);
}

fn evaluate(data: &str, args: &[String]) {
    assert_eq!(args.len(),5);
    let pins=GenerationRolloutPinsV1 {
        objective_digest: Digest32::from_str(&args[2]).unwrap(),
        source_bundle_digest: Digest32::from_str(&args[3]).unwrap(),
        model_snapshot_digest: Digest32::from_str(&args[4]).unwrap(),
    };
    let result=evaluate_generation_rollout_v1(data,pins).unwrap();
    assert_eq!(result.authority,AuthorityPosture::DENY_ALL);
    assert_eq!(result.required_modality_mask,15);
    assert_eq!(result.input_digest,Digest32::of_bytes(data.as_bytes()));
    assert!(!result.evaluation.evaluation_digest_v2.is_zero());
    let eval=&result.evaluation.base;
    let pick=eval.advisory_recommendation.as_ref().map(|x|x.as_str()).unwrap_or("-");
    println!("{} {} {} {}",result.input_digest,result.evaluation.evaluation_digest_v2,
             pick,eval.rejected_candidates.len());
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let mut data = String::new();
    io::stdin().read_to_string(&mut data).unwrap();
    match args.get(1).map(String::as_str) {
        Some("encode") => encode(&data),
        Some("evaluate") => evaluate(&data,&args),
        _ => panic!("mode"),
    }
}
