//! Four address classes from real observation triples. No fault type, target or latent input.
use crate::*;
use codex_hepta_neuron::*;
use serde_json::{Value, json};
use std::sync::OnceLock;
const PAGES: [&str; 5] = [
    "c045f25c3b7ad90e0f3b296490db966771a1c505066d6269a6171b22f1751e7e",
    "ca4bafee4eee68207ebbd38c61196f818cb69058df44df46c108293d4537d928",
    "95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6",
    "c2e734fa108574acdd619359f7acf5e48f8b56a8206e7d5ddeff57f18a314e27",
    "33e85fdc711e9c3403ddd2b0bf7a626aa26469bb60d250e5ab428da34c7e6e71",
];
pub const WIDTH: usize = 14;
const MAX: i64 = 1_000_000;
const N: usize = 24;
struct Features {
    guards: [CellHeadV1; 7],
    steps: [i64; 7],
    cap: i64,
    routes: [u8; 4],
    pin: Digest32,
}
static FIXED: OnceLock<Features> = OnceLock::new();

pub fn setup(page: &[u8]) -> Digest32 {
    assert_eq!(hash(page).to_string(), PAGES[4]);
    let raw = unpack(&page[70816..71008]);
    assert_eq!(&raw[..4], b"SGN1");
    let word = |off: usize| u16::from_le_bytes(raw[off..off + 2].try_into().unwrap()) as i64;
    let cap = word(4);
    assert_eq!(cap, 268);
    let steps = std::array::from_fn(|j| word(6 + 2 * j));
    let routes: [u8; 4] = raw[20..].try_into().unwrap();
    // Fixed preprocessing heads shared by primary arms and ablations.
    let mut body = raw.clone();
    let guards = std::array::from_fn(|j| {
        let step = steps[j];
        assert_eq!(step, if j % 2 == 0 { 64 } else { 32 << j });
        let bits = step.trailing_zeros() as usize;
        let mut weights = vec![0; N * 5];
        let bias = vec![cap, 0, 0, 0, 0];
        weights[0] = -Q;
        weights[1] = -Q;
        weights[N + 2] = -Q;
        weights[2 * N + 3] = Q;
        for bit in 0..bits {
            weights[4 + bit] = -Q;
            weights[N + 14 + bit] = -Q;
        }
        let key = id(&format!("grid-role-{j}"));
        let d = canonical_cell_head_digest_v1(
            &key,
            generation(1),
            tag("low-ten"),
            N,
            3,
            &weights,
            &bias,
            0,
        );
        body.extend_from_slice(d.as_array());
        CellHeadV1::new(
            key,
            generation(1),
            tag("low-ten"),
            d,
            N,
            3,
            weights,
            bias,
            0,
        )
        .unwrap()
    });
    let pin = hash(&body);
    assert!(
        FIXED
            .set(Features {
                guards,
                steps,
                cap,
                routes,
                pin
            })
            .is_ok()
    );
    pin
}
fn fixed() -> &'static Features {
    FIXED.get().unwrap()
}
pub fn enc() -> Digest32 {
    Digest32::of_parts(&[b"JRC1.SGN1.evidence.v1", fixed().pin.as_array()])
}
fn unpack(bits: &[u8]) -> Vec<u8> {
    bits.chunks_exact(8)
        .map(|r| r.iter().enumerate().map(|(k, &v)| v << k).sum())
        .collect()
}
pub struct Control {
    pub page: Digest32,
    pub raw: Vec<u8>,
    pub bytes: Vec<u8>,
    scale: i64,
    mode: u8,
    routes: [u8; 4],
}
impl Control {
    pub fn read(page: &[u8], index: usize) -> Self {
        assert_eq!(page.len(), 71680);
        assert!(page.iter().all(|v| *v < 2));
        assert_eq!(hash(page).to_string(), PAGES[index]);
        let raw = unpack(&page[70328..if index == 4 { 71008 } else { 70816 }]);
        assert_eq!(&raw[..4], b"JRC1");
        let scale = u32::from_le_bytes(raw[4..8].try_into().unwrap()) as i64;
        assert_eq!(scale, if index == 0 { 16 * Q } else { MAX });
        let mode = raw[18];
        assert_eq!(mode, [0, 0, 1, 2, 3][index]);
        for j in 0..7 {
            assert_eq!(
                &raw[12 + 7 * j..19 + 7 * j],
                &[1 << j, (j % 2) as u8, 1, 255, 255, 1, mode]
            );
        }
        let routes = match mode {
            0 => [2; 4],
            1 => [0; 4],
            2 => [1; 4],
            3 => fixed().routes,
            _ => unreachable!(),
        };
        let mut w = vec![0i64; 3 * WIDTH];
        w[WIDTH + 1] = Q; // clean consensus
        if mode == 0 {
            w[0] = Q * MAX / scale;
        }
        for (k, &route) in routes.iter().enumerate() {
            match route {
                0 => {
                    w[2 + k] = MAX;
                    w[2 * WIDTH + 2 + k] = Q;
                }
                1 => w[WIDTH + 10 + k] = Q,
                2 => w[WIDTH + 6 + k] = Q,
                _ => unreachable!(),
            }
        }
        let bytes = w.iter().flat_map(|n| n.to_le_bytes()).collect();
        Self {
            page: hash(page),
            raw,
            bytes,
            scale,
            mode,
            routes,
        }
    }
    // FUN_MAKE
}
#[derive(Clone, Copy)]
pub struct Case {
    pub role: usize,
    d: i64,
    p: i64,
    t: i64,
}
impl Case {
    pub fn from(row: &[u8]) -> Self {
        assert_eq!(row.len(), 13);
        let num = |off: usize| i32::from_le_bytes(row[off..off + 4].try_into().unwrap()) as i64;
        let s = Self {
            role: row[0] as usize,
            d: num(1),
            p: num(5),
            t: num(9),
        };
        assert!(s.role < 7 && [s.d, s.p, s.t].iter().all(|v| v.abs() <= 34_000_000));
        s
    }
    pub fn clash(self) -> bool {
        self.p != self.t || self.t != self.d
    }
    pub fn addresses(self) -> (bool, usize) {
        let Self { d, p, t, role } = self;
        let h = &fixed().guards[role];
        let mut x = [0i64; N];
        x[0] = (d - t).abs();
        x[1] = 1024 * i64::from(p != d && p != t);
        x[2] = 1024 * i64::from(d != p);
        x[3] = (d - t).abs().max((p - t).abs());
        for k in 0..10 {
            x[4 + k] = 1024 * ((t.abs() >> k) & 1);
            x[14 + k] = 1024 * ((d.abs() >> k) & 1);
        }
        let mut owner =
            SharedEncoderOwnerV1::new(h.encoder_digest(), h.generation(), Identity).unwrap();
        let req = SharedEncoderRequestV1 {
            request_id: id("residue"),
            generation: h.generation(),
            encoder_digest: h.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&x),
            input_features_q24: x.to_vec(),
        };
        let r = h
            .evaluate(
                &owner
                    .encode_for_cells(&req, &[h.cell_id().clone()])
                    .unwrap(),
            )
            .unwrap();
        let y = r.action_logits_q24;
        let k = usize::from(y[0] >= 0) + 2 * usize::from(y[1] == 0);
        assert_eq!((y[2] > 0, k), (self.clash(), self.direct_key()));
        (y[2] > 0, k)
    }
    pub fn direct_key(self) -> usize {
        let Self { d, p, t, role } = self;
        let step = fixed().steps[role];
        usize::from((d - t).abs() <= fixed().cap && t % step == 0 && (p == d || p == t))
            + 2 * usize::from(d == p && d % step == 0)
    }
    pub fn basis(self, clash: bool, k: usize) -> Vec<i64> {
        let mut x = vec![0; WIDTH];
        x[0] = (self.d - self.p).abs();
        if !clash {
            x[1] = self.d;
        } else {
            x[2 + k] = Q;
            x[6 + k] = self.d;
            x[10 + k] = self.t;
        }
        x
    }
    pub fn features(self, _: &Control) -> Vec<i64> {
        let (clash, k) = self.addresses();
        self.basis(clash, k)
    }
    pub fn oracle(self, c: &Control) -> [i64; 3] {
        if c.mode == 0 {
            return [(self.d - self.p).abs() * MAX / c.scale, self.d, 0];
        }
        if !self.clash() {
            return [0, self.d, 0];
        }
        match c.routes[self.direct_key()] {
            0 => [MAX, 0, Q],
            1 => [0, self.t, 0],
            2 => [0, self.d, 0],
            _ => unreachable!(),
        }
    }
}
// SHARED
