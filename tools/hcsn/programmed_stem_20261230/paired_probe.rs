// Offline research fixture. The existing Rust owner distributes the supplied
// Python features. This harness evaluates a new integer readout in Rust.
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};

const N: usize = 3498;
const WIDTH: usize = 192;
const P: usize = 810;
const Q: i64 = 1 << 24;

struct Driver(SharedEncoderOutputV1, usize);

impl SharedEncoderDriver for Driver {
    fn encode(&mut self, _: &SharedEncoderRequestV1)
        -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.1 += 1;
        Ok(self.0.clone())
    }
}

fn word<const K: usize>(bytes: &mut &[u8]) -> [u8; K] {
    let (x, tail) = bytes.split_at(K);
    *bytes = tail;
    x.try_into().unwrap()
}

fn vector(bytes: &mut &[u8], count: usize, bound: i64) -> Vec<i64> {
    (0..count).map(|_| {
        let z = i64::from(i32::from_be_bytes(word(bytes)));
        assert!((-bound..=bound).contains(&z));
        z
    }).collect()
}

fn main() {
    let body = std::fs::read("paired.dat").unwrap();
    assert_eq!(body.len(), 4 + 32 + P*(1+8+4*WIDTH) + N*(4*(16+WIDTH)+96));
    let artifact = Digest32::of_bytes(&body);
    let mut src = body.as_slice();
    assert_eq!(word::<4>(&mut src), *b"HPQ1");
    let encoder_digest = Digest32::from_array(word(&mut src));
    let generation = Generation::new(1).unwrap();
    let ids = [StableId::new("cell:paired").unwrap(), StableId::new("cell:audit").unwrap()];
    let mut heads = Vec::with_capacity(P);
    for _ in 0..P {
        let [cls] = word::<1>(&mut src);
        assert!(cls < 10);
        let bias = i64::from_be_bytes(word(&mut src));
        assert!((-64*Q..=64*Q).contains(&bias));
        let weights = vector(&mut src, WIDTH, 4*Q);
        heads.push((cls, bias, weights));
    }
    let mut answers = Vec::with_capacity(N);
    let mut top = Vec::with_capacity(N*18);
    for row in 0..N {
        let input_features_q24 = vector(&mut src, 16, Q);
        let features = vector(&mut src, WIDTH, 8*Q);
        let input_digest = Digest32::from_array(word(&mut src));
        let feature_digest = Digest32::from_array(word(&mut src));
        let tick_digest = Digest32::from_array(word(&mut src));
        let request_id = StableId::new(format!("paired:{row}")).unwrap();
        let req = SharedEncoderRequestV1 {
            request_id: request_id.clone(), encoder_digest, generation,
            input_digest, input_features_q24,
        };
        let output = SharedEncoderOutputV1 {
            request_id, encoder_digest, generation, input_digest,
            feature_digest, feature_vector_q24: features,
        };
        let mut owner = SharedEncoderOwnerV1::new(
            encoder_digest, generation, Driver(output, 0)
        ).unwrap();
        let batch = owner.encode_for_cells(&req, &ids).unwrap();
        assert_eq!(owner.into_driver().1, 1);
        let x = batch.features_for_cell(&ids[0]).unwrap();
        let audit = batch.features_for_cell(&ids[1]).unwrap();
        assert!(std::ptr::eq(x, audit));
        assert_eq!(canonical_feature_vector_digest_v1(audit), tick_digest);
        let mut best = i128::MIN;
        let mut win = 0;
        for (j, (_, bias, weights)) in heads.iter().enumerate() {
            let mut total = i128::from(*bias) * i128::from(Q);
            for k in 0..WIDTH {
                total += i128::from(x[k]) * i128::from(weights[k]);
            }
            if total > best {
                win = j;
                best = total;
            }
        }
        answers.push(heads[win].0);
        top.extend_from_slice(&(win as u16).to_be_bytes());
        top.extend_from_slice(&best.to_be_bytes());
    }
    assert!(src.is_empty());
    println!("{} {} {} {}", N, artifact, Digest32::of_bytes(&answers), Digest32::of_bytes(&top));
}
