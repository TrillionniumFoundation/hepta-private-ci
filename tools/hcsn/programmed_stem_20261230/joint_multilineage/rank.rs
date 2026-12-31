//! Parent and sibling exchange for exactly four contiguous leaves with 2-of-8 caps.
use crate::H;
use serde_json::{Value, json};

fn two(n: u128) -> u128 {
    n * n.saturating_sub(1) / 2
}
fn three(n: u128) -> u128 {
    two(n) * n.saturating_sub(2) / 3
}
fn floor(limit: u128, target: u128, f: fn(u128) -> u128) -> u128 {
    let (mut lo, mut hi) = (0, limit + 1);
    while lo + 1 < hi {
        let mid = (lo + hi) / 2;
        if f(mid) <= target {
            lo = mid;
        } else {
            hi = mid;
        }
    }
    lo
}
// The first rank of a pair of leaves is always retained when positive.
fn tri(x: &[i64; 4], side: usize) -> [u8; 10] {
    assert!(x.windows(2).all(|p| p[0] >= p[1]) && x[0] <= H && x[3] >= 0);
    let y = x.map(|v| v.saturating_sub(side as i64).max(0) as u128);
    let ordinal = three(y[1] + 2) + two(y[2] + 1) + y[3];
    assert!(ordinal < 1 << 79);
    ordinal.to_le_bytes()[..10].try_into().unwrap()
}
fn invert(packet: [u8; 10], side: usize) -> Option<[i64; 3]> {
    let mut buf = [0; 16];
    buf[..10].copy_from_slice(&packet);
    let id = u128::from_le_bytes(buf);
    let h = (H as usize - side) as u128;
    if id >= three(h + 3) {
        return None;
    }
    let a = floor(h + 2, id, three);
    let remain = id - three(a);
    let b = floor(a - 1, remain, two);
    Some([a - 2, b - 1, remain - two(b)].map(|v| v as i64 + side as i64))
}
// Each local parent sees only its own four scores and the sibling's ten bytes.
fn decide(own: [i64; 4], msg: [u8; 10], side: usize) -> usize {
    let other = invert(msg, 1 - side).unwrap();
    1 + (0..3)
        .filter(|&i| {
            let x = own[1 + i].max(side as i64);
            let y = other[2 - i];
            x > y || (x == y && side == 0)
        })
        .count()
}
fn pair(v: [i64; 2]) -> [i64; 2] {
    assert!(v[0] >= v[1] && v[0] <= H && v[1] >= 0);
    let rank = two(v[0] as u128 + 1) + v[1] as u128;
    assert!(rank < 1 << 54);
    let wire: [u8; 7] = rank.to_le_bytes()[..7].try_into().unwrap();
    let mut tmp = [0; 16];
    tmp[..7].copy_from_slice(&wire);
    let id = u128::from_le_bytes(tmp);
    let j = floor(H as u128 + 1, id, two);
    [(j - 1) as i64, (id - two(j)) as i64]
}
fn order(v: [[i64; 2]; 4], side: usize, cut: bool) -> [(i64, usize); 4] {
    let route = |data| if cut { pair(data) } else { data };
    let a = route(v[2 * side]);
    let b = route(v[2 * side + 1]);
    let mut z = [(a[0], 0), (a[1], 0), (b[0], 1), (b[1], 1)];
    z.sort_by_key(|&(s, i)| (-s, i));
    z
}
pub fn distribute(v: [[i64; 2]; 4], owners: usize) -> [usize; 4] {
    if owners == 1 {
        let mut pairs = vec![];
        for (i, p) in v.iter().enumerate() {
            for &score in p {
                if score > 0 {
                    pairs.push((-score, i));
                }
            }
        }
        pairs.sort();
        let mut selected = [0; 4];
        for &(_, i) in pairs.iter().take(5) {
            selected[i] += 1;
        }
        return selected;
    }
    let order = [order(v, 0, owners == 4), order(v, 1, owners == 4)];
    let x = order.map(|r| r.map(|p| p.0));
    let a = decide(x[0], tri(&x[1], 1), 0);
    let b = decide(x[1], tri(&x[0], 0), 1);
    assert_eq!(a + b, 5);
    let mut count = [0; 4];
    for (i, n) in [a, b].into_iter().enumerate() {
        for &(s, k) in &order[i][..n] {
            if s > 0 {
                count[2 * i + k] += 1;
            }
        }
    }
    assert!(count.iter().all(|&n| n <= 2));
    if owners == 4 {
        let packet = count[0] | (count[1] << 2) | (count[2] << 4) | (count[3] << 6);
        return std::array::from_fn(|i| (packet >> (i * 2)) & 3);
    }
    count
}

pub fn validate() -> Value {
    let sets: Vec<[i64; 2]> = (0..4).flat_map(|a| (0..=a).map(move |b| [a, b])).collect();
    let mut tested = 0;
    for &a in &sets {
        for &b in &sets {
            for &c in &sets {
                for &d in &sets {
                    let v = [a, b, c, d];
                    let mut truth = vec![];
                    for (i, r) in v.iter().enumerate() {
                        for &s in r {
                            if s > 0 {
                                truth.push((-s, i));
                            }
                        }
                    }
                    truth.sort();
                    let mut expected = [0usize; 4];
                    for &(_, i) in truth.iter().take(5) {
                        expected[i] += 1;
                    }
                    for n in [1, 2, 4] {
                        assert_eq!(distribute(v, n), expected);
                    }
                    tested += 1;
                }
            }
        }
    }
    let sizes = [three(H as u128 + 3), three(H as u128 + 2)];
    for s in 0..2 {
        assert!((1 << 78) < sizes[s] && sizes[s] <= 1 << 79);
        assert!(invert([255; 10], s).is_none());
        for a in [0, 1, 2, H / 2, H - 1, H] {
            for b in [0, 1, a / 2, a] {
                for c in [0, 1, b / 2, b] {
                    if a < b || b < c {
                        continue;
                    }
                    let decoded = invert(tri(&[H, a, b, c], s), s).unwrap();
                    assert_eq!(decoded, [a, b, c].map(|v| v.max(s as i64)));
                }
            }
        }
    }
    // Same second/fourth but distinct third: one edge score is not sufficient.
    let p = [10, 9, 8, 1];
    let q = [10, 9, 6, 1];
    let peer = [10, 9, 7, 2];
    let n = [p, q].map(|v| decide(peer, tri(&v, 0), 1));
    assert_ne!(n[0], n[1]);
    json!({"small_exhaustive":tested,"parent_classes":sizes.map(|x|x.to_string()),
   "bits_per_parent":79,"leaf_bits":54,"retained_by_peer":n})
}
