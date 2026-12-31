#![forbid(unsafe_code)]
mod head;
mod journal;
mod neuron;
use codex_hepta_types::{Digest32, Generation, StableId};
use head::{Case, Control, Readout};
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

fn main() {
    let mut b = vec![];
    std::io::stdin().take(512).read_to_end(&mut b).unwrap();
    assert!(b.len() >= 85 && b.len() < 512);
    assert_eq!(&b[..4], b"LCO1");
    let g = u64::from_le_bytes(b[4..12].try_into().unwrap());
    let source = hash(&b[12..44]);
    let bytes = std::fs::read("table.col").unwrap();
    assert_eq!(hash(&bytes).as_array(), &b[44..76]);
    let c = Control {
        page: source,
        bytes,
    };
    assert_eq!((b.len() - 76) % 9, 0);
    let cases: Vec<Case> = b[76..]
        .chunks_exact(9)
        .map(|v| Case(v.try_into().unwrap()))
        .collect();
    assert!((1..=32).contains(&cases.len()));
    let h = Readout::new(&c, g);
    let mode = std::env::args().nth(1).unwrap();
    if mode == "extend" {
        assert_eq!(cases.len(), 1);
        println!("{}", journal::extend(g, &c, &h, cases[0]));
        return;
    }
    assert!(matches!(mode.as_str(), "write" | "read"));
    let cold = mode == "read";
    let proof = journal::exercise(g, &c, &h, &cases, cold);
    println!("{}", proof)
}
