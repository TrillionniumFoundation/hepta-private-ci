#![forbid(unsafe_code)]
#![allow(dead_code)]
mod bank;
mod protocol;
mod reference;
mod split;
mod witness;
use reference::{Block, H, Input};
use serde_json::{Value, json};
use std::io::{Read, Write};

pub fn read_frame() -> Option<Vec<u8>> {
    let mut size = [0; 4];
    let mut input = std::io::stdin().lock();
    match input.read(&mut size[..1]).unwrap() {
        0 => return None,
        _ => input.read_exact(&mut size[1..]).unwrap(),
    }
    let n = u32::from_le_bytes(size) as usize;
    assert!((1..=32768).contains(&n));
    let mut data = vec![0; n];
    input.read_exact(&mut data).unwrap();
    Some(data)
}
pub fn write_frame(data: &[u8]) {
    let mut o = std::io::stdout().lock();
    o.write_all(&(data.len() as u32).to_le_bytes()).unwrap();
    o.write_all(data).unwrap();
    o.flush().unwrap()
}
fn array(v: &Block) -> Vec<i64> {
    [
        &v.time[..],
        &v.fire[..],
        &v.activity[..],
        &v.threshold[..],
        &v.eligibility[..],
    ]
    .concat()
}
fn unpack(a: &Value) -> Block {
    let v: Vec<i64> = serde_json::from_value(a.clone()).unwrap();
    assert_eq!(v.len(), 48);
    Block {
        time: v[..16].try_into().unwrap(),
        fire: v[16..24].try_into().unwrap(),
        activity: v[24..32].try_into().unwrap(),
        threshold: v[32..40].try_into().unwrap(),
        eligibility: v[40..48].try_into().unwrap(),
    }
}
fn answer(v: Value) {
    write_frame(&serde_json::to_vec(&v).unwrap());
}

fn source() {
    let b = bank::Bank::read();
    let q = bank::Q;
    let mut events = vec![[0; 32]; 4];
    events[0][0] = 1;
    let mut high = [0; 32];
    for (j, x) in [(0, 3), (1, 2), (8, 4), (9, 3)] {
        high[j] = q * x;
        high[j + 16] = q * x;
    }
    events.push(high);
    let mut seed = 0x2f37a743_d7129ff8_u64;
    for t in 0..64 {
        let row: Input = std::array::from_fn(|i| {
            if t < 32 {
                bank::pulse(t % 4) - b.cut[i]
            } else {
                seed ^= seed << 13;
                seed ^= seed >> 7;
                seed ^= seed << 17;
                (seed % (2 * H + 1) as u64) as i64 - H
            }
        });
        events.push(row);
    }
    println!("{}", json!(events));
}

fn main() {
    let mode = std::env::args().nth(1).unwrap();
    match mode.as_str() {
        "source" => source(),
        "witness" => witness::run(),
        "left" | "right" => {
            let lane = usize::from(mode == "right");
            while let Some(data) = read_frame() {
                let request: Value = serde_json::from_slice(&data).unwrap();
                if let Err(reason) = split::lane(&request, lane) {
                    answer(json!({"refusal":reason}));
                    return;
                }
            }
        }
        _ => panic!("unknown mode"),
    }
}
