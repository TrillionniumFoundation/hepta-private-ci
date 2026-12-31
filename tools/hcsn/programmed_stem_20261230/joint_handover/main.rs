#![forbid(unsafe_code)]
mod head;
mod journal;
mod neuron;
mod policy;
mod proposal;

use codex_hepta_types::{Digest32, Generation, StableId};
use head::{Case, Control};
use serde_json::json;
use std::io::Read;
pub const Q: i64 = 1 << 24;
pub fn id(x: &str) -> StableId {
    StableId::new(x.to_string()).unwrap()
}
pub fn generation(g: u64) -> Generation {
    Generation::new(g).unwrap()
}
pub fn hash(x: &[u8]) -> Digest32 {
    Digest32::of_bytes(x)
}
pub fn tag(x: &str) -> Digest32 {
    hash(x.as_bytes())
}
// Host events bind a generation, an operation (start/adopt/undo), and a page.
// This decoder checks one recorded experiment, not a permission or freshness source.
const WIRE: usize = 5 * 34;
fn timeline(pages: &[Control; 3], wire: &[u8]) -> Option<[usize; 5]> {
    if wire.len() != WIRE {
        return None;
    }
    let mut plan = [0; 5];
    let mut stack = vec![];
    for (i, r) in wire.chunks_exact(34).enumerate() {
        let k = pages.iter().position(|c| c.page.as_array() == &r[2..])?;
        if r[0] as usize != i + 1 {
            return None;
        }
        match (i, r[1]) {
            (0, 0) if k == 0 => stack.push(k),
            (1..=2, 1) if k == stack.last()? + 1 => stack.push(k),
            (3..=4, 2) => {
                stack.pop()?;
                if k != *stack.last()? {
                    return None;
                }
            }
            _ => return None,
        }
        plan[i] = k;
    }
    Some(plan)
}
fn main() {
    assert!(codex_hepta_types::AuthorityPosture::try_from_wire_bytes(&[0]).is_ok());
    for k in 1..=255 {
        assert!(codex_hepta_types::AuthorityPosture::try_from_wire_bytes(&[k]).is_err());
    }
    let mut raw = vec![];
    std::io::stdin().take(400000).read_to_end(&mut raw).unwrap();
    let pages: [Control; 3] =
        std::array::from_fn(|i| Control::read(&raw[i * 71680..(i + 1) * 71680], i));
    for i in 1..3 {
        assert_eq!(&raw[..70328], &raw[i * 71680..i * 71680 + 70328]);
    }
    let mode = std::env::args().nth(1).unwrap();
    let mut plan = [0; 5];
    if mode != "score" {
        let mut wire = raw.split_off(raw.len() - WIRE);
        plan = timeline(&pages, &wire).unwrap();
        for bit in 0..WIRE * 8 {
            wire[bit / 8] ^= 1 << (bit % 8);
            assert!(timeline(&pages, &wire).is_none());
            wire[bit / 8] ^= 1 << (bit % 8);
        }
    }
    assert_eq!((raw.len() - 3 * 71680) % 8, 0);
    let cases: Vec<_> = raw[3 * 71680..].chunks_exact(8).map(Case::from).collect();
    match mode.as_str() {
        "score" => {
            let mut decisions = vec![];
            let mut edits = vec![];
            let mut h = pages[0].make(1, &pages[0].bytes);
            for (i, c) in pages.iter().enumerate() {
                if i > 0 {
                    let (raw, _, proof) = head::edit(&h, c);
                    h = c.make(i as u64 + 1, &raw);
                    edits.push(proof);
                }
                let mut scores = String::new();
                for v in &cases {
                    let x = v.features(c);
                    let result = head::forward(&h, &x);
                    assert_eq!(result, v.oracle(c));
                    scores.push((b'0' + head::decision(result) as u8) as char);
                }
                decisions.push(scores);
            }
            println!("{}", json!({"decisions":decisions,"edits":edits}));
        }
        "raw" => println!("{}", journal::handover(&pages, &cases, plan, false, false)),
        "create" => println!("{}", journal::handover(&pages, &cases, plan, false, true)),
        "cold" => println!("{}", journal::handover(&pages, &cases, plan, true, true)),
        _ => panic!("mode"),
    }
}
