use crate::bank::Q;
use crate::reference::*;
use serde_json::{Value, json};
use std::hint::black_box;
use std::time::Instant;

// A separate integer formula. No use of either lane's rank, mass, normalization or candidate list.
fn product(x: i64, y: i64) -> i64 {
    let n = x as i128 * y as i128;
    let d = Q as i128;
    let k = n.div_euclid(d);
    let rem = n.rem_euclid(d);
    (k + i128::from(2 * rem > d || (2 * rem == d && k % 2 != 0))) as i64
}
fn conserve(prior: &Checkpoint, drive: &Input) -> (i64, [i64; 16]) {
    let mut p = [0; 16];
    let mut scores = [0; 16];
    for i in 0..16 {
        for j in [i, i + 16] {
            let x = (product(Q / 2, prior.temporal_q24()[j]) + drive[j]).clamp(-H, H);
            p[i] += product(x, Q / 2);
        }
        p[i] = p[i].clamp(-H, H);
        scores[i] = p[i] - prior.activation_q24()[i ^ 8] - prior.thresholds_q24()[i];
    }
    // Select globally in descending order subject to the two local caps.
    // This uses the equivalence to a union of the two local shortlists.
    let mut chosen = [false; 16];
    let mut count = [0; 2];
    for _ in 0..3 {
        let mut best = 0;
        let mut winner = None;
        for j in 0..16 {
            if !chosen[j] && count[j / 8] < 2 && scores[j] > best {
                best = scores[j];
                winner = Some(j);
            }
        }
        if let Some(j) = winner {
            chosen[j] = true;
            count[j / 8] += 1;
        } else {
            break;
        }
    }
    let raw = std::array::from_fn(|i| {
        let z = if chosen[i] { scores[i].min(H) } else { 0 };
        product(prior.eligibility_q24()[i], Q / 2) + product(p[i], z)
    });
    (raw.iter().map(|v| v.abs()).sum(), raw)
}

fn describe(cp: &Checkpoint) -> Value {
    let blocks = parts(cp);
    json!({"digest":cp.digest().to_string(),"state":[crate::array(&blocks[0]),crate::array(&blocks[1])],"seq":cp.sequence()})
}
fn timing(c: &Config, prior: &Checkpoint, drive: &Input, t: usize, reps: u64) -> [u64; 2] {
    let mut elapsed = [0; 2];
    let order = if t % 2 == 0 { [0, 1] } else { [1, 0] };
    for which in order {
        let started = Instant::now();
        for _ in 0..reps {
            if which == 0 {
                black_box(conserve(black_box(prior), black_box(drive)));
            } else {
                let cp = native(c, Some(black_box(prior)), black_box(drive), t);
                black_box(parts(&cp));
            }
        }
        elapsed[which] = started.elapsed().as_nanos() as u64;
    }
    elapsed
}
pub fn run() {
    let c = config(true);
    let mut current = None;
    for i in 0..3 {
        let input: Input = serde_json::from_slice(&crate::read_frame().unwrap()).unwrap();
        current = Some(native(&c, current.as_ref(), &input, i));
    }
    let mut prior = current.unwrap();
    let mut initial = describe(&prior);
    initial["model"] = json!(c.digest().unwrap().to_string());
    crate::answer(initial);
    while let Some(data) = crate::read_frame() {
        let request: Value = serde_json::from_slice(&data).unwrap();
        let age = prior.sequence() as usize;
        assert_eq!(request["age"], json!(age));
        let drive: Input = serde_json::from_value(request["input"].clone()).unwrap();
        let reps = request["reps"].as_u64().unwrap();
        assert!(reps <= 128);
        let (n, raw) = conserve(&prior, &drive);
        let next = native(&c, Some(&prior), &drive, age);
        for (i, x) in raw.into_iter().enumerate() {
            let q = if n > B {
                (x as i128 * B as i128 / n as i128) as i64
            } else {
                x
            };
            assert_eq!(q, next.eligibility_q24()[i]);
        }
        let mut result = describe(&next);
        result["total"] = json!(n);
        result["duration_ns"] = json!(timing(&c, &prior, &drive, age, reps));
        crate::answer(result);
        prior = next;
    }
}
