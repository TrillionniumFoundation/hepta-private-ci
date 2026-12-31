#![forbid(unsafe_code)]
#[allow(dead_code)]
mod bank;
mod cases;
mod protocol;
mod reference;
mod split;

use bank::{Bank, Q};
use protocol::{Bus, Fault};
use reference::*;
use serde_json::{Value, json};
use split::{ARMS, Method, Run};

#[derive(Default)]
struct Score {
    diff: Counts,
    bad: usize,
    first: Option<usize>,
    traffic: Bus,
    peak: usize,
    peak_bytes: usize,
}
impl Score {
    fn compare(&mut self, a: &[Block; 2], b: &[Block; 2], t: usize, bus: Bus) {
        let d = changes(a, b);
        for (v, e) in self.diff.iter_mut().zip(d) {
            *v += e;
        }
        if d != [0; 5] {
            self.bad += 1;
            self.first.get_or_insert(t);
        }
        self.traffic.messages += bus.messages;
        self.traffic.rounds += bus.rounds;
        self.traffic.bytes += bus.bytes;
        self.traffic.bits += bus.bits;
        self.peak = self.peak.max(bus.bits);
        self.peak_bytes = self.peak_bytes.max(bus.bytes);
    }
    fn report(&self) -> Value {
        let b = &self.traffic;
        json!({"differences":self.diff,"wrong_steps":self.bad,"first_age":self.first,
   "rounds":b.rounds,"messages":b.messages,"payload_bits":b.bits,"wire_bytes":b.bytes,
   "max_step_bits":self.peak,"max_step_bytes":self.peak_bytes})
    }
}
fn test(c: &Config, drives: &[Input], prefix: usize, job: u64) -> Value {
    let mut prev = None;
    let mut lanes = [None, None];
    let standalone = restricted(c);
    let mut independent = Score::default();
    let mut scores: [Score; 10] = std::array::from_fn(|_| Score::default());
    let mut models: Option<[Run; 10]> = None;
    let mut negative = 0;
    let mut saturations = 0;
    let mut ties = 0;
    let mut forecast = 0;
    for (t, drive) in drives.iter().enumerate() {
        if t == prefix {
            let blocks = prev.as_ref().map(parts).unwrap_or_default();
            forecast = blocks
                .iter()
                .flat_map(|b| b.fire)
                .filter(|v| *v > 0)
                .count();
            models = Some(std::array::from_fn(|_| {
                Run::start(c, blocks.clone(), t as u64, job).unwrap()
            }));
        }
        let cp = native(c, prev.as_ref(), drive, t);
        for (i, s) in lanes.iter_mut().enumerate() {
            *s = Some(native(&standalone, s.as_ref(), &cut(drive, i), t));
        }
        if let Some(arms) = &mut models {
            let gold = parts(&cp);
            let actual = std::array::from_fn(|i| local(lanes[i].as_ref().unwrap()));
            independent.compare(&actual, &gold, t, Bus::default());
            let first = cp.activation_q24();
            negative += cp.eligibility_q24().iter().filter(|v| **v < 0).count();
            saturations += first.iter().filter(|v| **v == H).count();
            if first
                .iter()
                .enumerate()
                .any(|(i, &v)| v > 0 && first[..i].contains(&v))
            {
                ties += 1;
            }
            for (i, run) in arms.iter_mut().enumerate() {
                let key = run.key();
                let ticket = if t % 2 == 0 {
                    Fault::None
                } else {
                    Fault::Reverse
                };
                let bus = run
                    .step(c, drive, key, key.expires - 49, ARMS[i], ticket)
                    .unwrap();
                scores[i].compare(&run.blocks, &gold, t, bus);
            }
        }
        prev = Some(cp);
    }
    let mut result = json!({"native_local":independent.report(),"prefix":prefix,"steps":drives.len()-prefix,
   "negative_eligibility":negative,"saturated_activation":saturations,"equal_positive_output_steps":ties,
   "initial_sparse_activations":forecast,"cross_inhibition":!c.inhibition.is_empty()});
    for (i, v) in scores.iter().enumerate() {
        if matches!(
            ARMS[i],
            Method::Boundary | Method::Checked | Method::Confirmed | Method::Sparse
        ) {
            assert_eq!(v.bad, 0, "{:?}", ARMS[i]);
        }
        result[format!("{:?}", ARMS[i])] = v.report();
    }
    result
}
fn main() {
    let b = Bank::read();
    let mut tests = json!({});
    let pulse = |n: usize, period: usize| {
        (0..n)
            .map(|i| std::array::from_fn(|j| bank::pulse(i % period) - b.cut[j]))
            .collect::<Vec<Input>>()
    };
    let off = config(false);
    let on = config(true);
    tests["period4"] = test(&off, &pulse(17, 4), 0, 1);
    tests["every_tick"] = test(&off, &pulse(17, 1), 0, 2);
    tests["cross"] = test(&on, &pulse(257, 4), 5, 3);
    let mut tie = config(true);
    tie.temporal_decay_q24 = 0;
    tie.threshold_rate_q24 = 0;
    let near = (0..256)
        .map(|n| {
            std::array::from_fn(|i| {
                let j = i % 16;
                if j % 8 == 0 {
                    4 * Q
                } else if j % 8 == 1 {
                    Q + if j < 8 { 5 } else { (n * 17) % 13 }
                } else {
                    0
                }
            })
        })
        .collect::<Vec<Input>>();
    tests["near_cross"] = test(&tie, &near, 0, 4);
    tie.inhibition.clear();
    tie.inhibition_gain_q24 = 0;
    tests["near"] = test(&tie, &near, 0, 7);
    let mut seed = 0x307a_1c95_d411_78f6u64;
    let stress = (0..1029)
        .map(|_| {
            std::array::from_fn(|_| {
                seed ^= seed << 13;
                seed ^= seed >> 7;
                seed ^= seed << 17;
                (seed % (2 * H + 1) as u64) as i64 - H
            })
        })
        .collect::<Vec<Input>>();
    let mut low = on.clone();
    low.threshold_min_q24 = -H;
    low.threshold_max_q24 = -H;
    tests["saturated"] = test(&low, &stress, 5, 5);
    let mut mix = on.clone();
    mix.threshold_min_q24 = -Q;
    mix.threshold_rate_q24 = Q / 3;
    tests["signed"] = test(&mix, &stress, 5, 6);
    assert_eq!(
        tests["period4"]["native_local"]["differences"],
        json!([0, 67, 129, 127, 129])
    );
    assert!(tests["near"]["Coarse"]["wrong_steps"].as_u64().unwrap() > 0);
    assert!(tests["saturated"]["negative_eligibility"].as_u64().unwrap() > 0);
    assert!(tests["saturated"]["saturated_activation"].as_u64().unwrap() > 0);
    assert!(
        tests["signed"]["BoundaryOnly"]["wrong_steps"]
            .as_u64()
            .unwrap()
            > 0
    );
    assert!(
        tests["saturated"]["Clipped"]["wrong_steps"]
            .as_u64()
            .unwrap()
            > 0
    );
    assert!(
        tests["every_tick"]["NoScale"]["wrong_steps"]
            .as_u64()
            .unwrap()
            > 0
    );
    println!("{}", json!({"tests":tests,"cases":cases::run()}));
}
