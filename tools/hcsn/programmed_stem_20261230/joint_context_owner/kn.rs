//! Incremental KN8. All masses and edits are exact unsigned integers.
//! A row is a sorted set of positive successor counts; no corpus source is known.
use std::collections::HashMap;
use std::fs::File;
use std::io::{self, Write};
pub type Law = [f64; 256];

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Event {
    pub depth: usize,
    pub hist: u64,
    pub y: u8,
}
fn key(depth: usize, h: u64) -> u128 {
    ((depth as u128) << 64) | (h as u128 & ((1u128 << (depth * 8)) - 1))
}
#[derive(Clone, Default)]
struct Row {
    sum: u32,
    cols: Vec<(u8, u32)>,
}
impl Row {
    fn update(&mut self, y: u8, n: i32) -> bool {
        self.sum = self.sum.checked_add_signed(n).unwrap();
        match self.cols.binary_search_by_key(&y, |t| t.0) {
            Ok(i) => {
                let next = self.cols[i].1.checked_add_signed(n).unwrap();
                if next == 0 {
                    self.cols.remove(i);
                    true
                } else {
                    self.cols[i].1 = next;
                    false
                }
            }
            Err(j) => {
                assert!(n > 0);
                self.cols.insert(j, (y, n as u32));
                true
            }
        }
    }
}

#[derive(Clone, Default)]
pub struct Table {
    rows: HashMap<u128, Row>,
}
impl Table {
    fn edit(&mut self, k: u128, y: u8, n: i32) -> bool {
        let r = self.rows.entry(k).or_default();
        let changed = r.update(y, n);
        if r.sum == 0 {
            assert!(r.cols.is_empty());
            self.rows.remove(&k);
        }
        changed
    }
    pub fn read(data: &[u8]) -> Self {
        assert_eq!(&data[0..4], b"COL1");
        assert_eq!((data.len() - 4) % 14, 0);
        let mut out = Self::default();
        let mut prev = None;
        for r in data[4..].chunks_exact(14) {
            let d = r[0] as usize;
            let h = u64::from_le_bytes(r[1..9].try_into().unwrap());
            let y = r[9];
            let n = u32::from_le_bytes(r[10..].try_into().unwrap());
            assert!(d <= 8 && h == key(d, h) as u64 && n > 0 && n <= 100352);
            if let Some(q) = prev {
                assert!(q < (d, h, y))
            }
            prev = Some((d, h, y));
            assert!(out.edit(key(d, h), y, n as i32));
        }
        out
    }
    pub fn serialize(&self, f: File) {
        let mut w = io::BufWriter::new(f);
        w.write_all(b"COL1").unwrap();
        let mut order: Vec<_> = self.rows.keys().copied().collect();
        order.sort_unstable();
        let mut b = [0u8; 14];
        for k in order {
            b[0] = (k >> 64) as u8;
            b[1..9].copy_from_slice(&(k as u64).to_le_bytes());
            for &(y, n) in &self.rows[&k].cols {
                b[9] = y;
                b[10..].copy_from_slice(&n.to_le_bytes());
                w.write_all(&b).unwrap();
            }
        }
        w.flush().unwrap();
    }
    pub fn predict(&self, h: u64, depth: usize) -> Law {
        let r = &self.rows[&0];
        let mut p = [0.1; 256];
        for &(c, x) in &r.cols {
            p[c as usize] += x as f64;
        }
        let mut den = r.sum as f64 + 25.6;
        // Delay dense scaling: for the few nonzero successors add their mass
        // in the current common denominator, then normalize before the next order.
        for j in 1..=depth {
            if let Some(row) = self.rows.get(&key(j, h)) {
                let a = 0.75 * row.cols.len() as f64 / den;
                for z in &mut p {
                    *z *= a;
                }
                for &(c, x) in &row.cols {
                    p[c as usize] += x as f64 - 0.75;
                }
                den = row.sum as f64;
            }
        }
        let a = (1. - 1e-6) / den;
        for z in &mut p {
            *z = *z * a + 1e-6 / 256.;
        }
        p
    }
}

#[derive(Clone)]
pub struct Editable {
    pub raw: Table,
    pub kn: Table,
}
impl Editable {
    pub fn new(raw: Table, kn: Table) -> Self {
        Self { raw, kn }
    }
    pub fn apply(&mut self, x: Event, sign: i32) {
        assert!(sign == 1 || sign == -1);
        for d in 0..=x.depth {
            let addr = key(d, x.hist);
            let toggled = self.raw.edit(addr, x.y, sign);
            if d > 0 && toggled {
                self.kn.edit(key(d - 1, x.hist), x.y, sign);
            }
            if d == 8 {
                self.kn.edit(addr, x.y, sign);
            }
        }
    }
}

#[derive(Clone, Default, PartialEq, Debug)]
pub struct Clock {
    pub seen: usize,
    pub hist: u64,
    pub direct: u64,
    trit: [u16; 8],
}
impl Clock {
    pub fn depth(&self) -> usize {
        if self.seen == 0 {
            0
        } else {
            (1 + (self.seen - 1) % 64).min(8)
        }
    }
    pub fn arrival(&mut self, y: u8, radix: u16) -> Event {
        let event = Event {
            depth: self.depth(),
            hist: self.hist,
            y,
        };
        if self.seen % 64 == 0 {
            self.direct = 0;
            self.trit = [0; 8];
        }
        self.hist = 0;
        for j in 0..8 {
            self.trit[j] = (self.trit[j] * radix + 2 * ((y >> j) & 1) as u16) % 6561;
            let mut v = self.trit[j];
            for t in 0..8 {
                self.hist |= ((v % radix / 2) as u64) << (8 * t + j);
                v /= radix;
            }
        }
        self.direct = (self.direct << 8) | (y as u64);
        assert_eq!(self.hist, self.direct);
        self.seen += 1;
        event
    }
}
