//! This adapter directly consumes the sealed host continuation columns.
//! It is not an upstream built-in language model or a replacement CellHeadV1.
use crate::*;
const U: u64 = 1 << 44;
pub const WIDTH: usize = 9;
pub fn enc() -> Digest32 {
    tag("current-utf8-byte-and-last-seven-lsb.v1")
}
pub struct Control {
    pub page: Digest32,
    pub bytes: Vec<u8>,
}
#[derive(Clone, Copy)]
pub struct Case(pub [u8; WIDTH]);
impl Case {
    pub fn features(self, _: &Control) -> Vec<i64> {
        self.0.into_iter().map(i64::from).collect()
    }
}
pub struct Readout<'a> {
    data: &'a [u8],
    cell: StableId,
    epoch: Generation,
    head: Digest32,
}
impl<'a> Readout<'a> {
    pub fn new(c: &'a Control, g: u64) -> Self {
        let raw = &c.bytes;
        assert_eq!(&raw[..4], b"COL1");
        assert_eq!((raw.len() - 4) % 14, 0);
        assert!((14..=4032000).contains(&(raw.len() - 4)));
        let view = Self {
            data: &raw[4..],
            cell: id("readout"),
            epoch: generation(g),
            head: Digest32::of_parts(&[
                b"kn8.integers.v1",
                hash(raw).as_array(),
                c.page.as_array(),
                &g.to_le_bytes(),
                include_bytes!("head.rs"),
            ]),
        };
        let mut last = None;
        let mut sum = [0u64; 9];
        for i in 0..view.len() {
            let (order, key, label, value) = view.unpack(i);
            assert!(order <= 8 && (order == 8 || key < (1u64 << (8 * order))));
            assert!(label < 255 && value > 0);
            let tuple = (order, key, label);
            if let Some(prev) = last {
                assert!(prev < tuple)
            }
            last = Some(tuple);
            sum[order] += value;
        }
        assert!(sum.iter().all(|x| (1..=100352).contains(x)));
        view
    }
    pub fn len(&self) -> usize {
        self.data.len() / 14
    }
    pub fn cell_id(&self) -> &StableId {
        &self.cell
    }
    pub fn generation(&self) -> Generation {
        self.epoch
    }
    pub fn head_digest(&self) -> Digest32 {
        self.head
    }
    fn unpack(&self, i: usize) -> (usize, u64, usize, u64) {
        let b = &self.data[14 * i..14 * i + 14];
        (
            usize::from(b[0]),
            u64::from_le_bytes(b[1..9].try_into().unwrap()),
            usize::from(b[9]),
            u64::from(u32::from_le_bytes(b[10..14].try_into().unwrap())),
        )
    }
    pub fn distribution(&self, x: &[i64]) -> [u64; 256] {
        assert_eq!(x.len(), WIDTH);
        assert!((1..=8).contains(&x[0]));
        let depth = x[0] as usize;
        assert!(x[1..].iter().all(|z| (0..=254).contains(z)));
        assert!(x[depth + 1..].iter().all(|&z| z == 0));
        let mut key = 0;
        let mut p = [0u64; 256];
        for d in 0..=depth {
            if d > 0 {
                key |= (x[d] as u64) << (8 * (d - 1));
            }
            let mut lo = 0;
            let mut hi = self.len();
            while lo < hi {
                let mid = (lo + hi) / 2;
                let (o, h, _, _) = self.unpack(mid);
                if (o, h) < (d, key) {
                    lo = mid + 1
                } else {
                    hi = mid
                }
            }
            let start = lo;
            let mut mass = 0;
            while lo < self.len() {
                let (o, h, _, v) = self.unpack(lo);
                if (o, h) != (d, key) {
                    break;
                }
                mass += v;
                lo += 1;
            }
            if lo == start {
                assert_ne!(d, 0);
                continue;
            }
            let support = (lo - start) as u64;
            let denominator = if d == 0 {
                p.fill(U);
                10 * mass + 256
            } else {
                for v in &mut p {
                    *v *= 3 * support;
                }
                4 * mass
            };
            for i in start..lo {
                let (_, _, j, v) = self.unpack(i);
                p[j] += U * if d == 0 { 10 * v } else { 4 * v - 3 };
            }
            for v in &mut p {
                *v = (*v + denominator / 2) / denominator;
                assert!(*v <= U);
            }
        }
        for v in &mut p {
            *v = (999999 * *v + U / 256 + 500000) / 1000000;
        }
        p
    }
    pub fn drive(&self, x: &[i64]) -> Vec<i64> {
        // Carry all 255 byte scores, no explicit winning label. A bounded ordinal term
        // separates exact ties and nearly coincident Q44 probabilities under integration.
        let p = self.distribution(x);
        let mut order: Vec<usize> = (0..255).collect();
        order.sort_unstable_by_key(|&i| (p[i], 255 - i));
        let mut drive = vec![0; 256];
        for (r, i) in order.into_iter().enumerate() {
            drive[i] = ((p[i] + (1 << 18)) >> 19) as i64 + 64 * (r as i64 + 1);
        }
        drive
    }
}
