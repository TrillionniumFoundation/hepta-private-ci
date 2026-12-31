//! Lossless five-plane transport and branch tests. Envelope identity is supplied by the host.
use crate::kernel::*;
use crate::{B, H, Input, Q};
use codex_hepta_types::Digest32;
use serde_json::{Value, json};
use std::collections::BTreeMap;

#[derive(Clone, PartialEq, Eq)]
struct Version {
    origin: Digest32,
    tip: Digest32,
    sequence: u64,
    epoch: u64,
}
impl Version {
    fn new(origin: &State, tip: &State, epoch: u64) -> Self {
        Self {
            origin: origin.digest(),
            tip: tip.digest(),
            sequence: tip.sequence(),
            epoch,
        }
    }
}
#[derive(Clone)]
struct Cell {
    owner: Version,
    slot: usize,
    payload: [u8; 164],
    seal: Digest32,
}
fn digest(version: &Version, i: usize, data: &[u8]) -> Digest32 {
    Digest32::of_parts(&[
        b"tree.copy",
        version.origin.as_array(),
        version.tip.as_array(),
        &version.sequence.to_le_bytes(),
        &version.epoch.to_le_bytes(),
        &[i as u8],
        data,
    ])
}
fn pack(x: &Leaf) -> [u8; 164] {
    let mut buf = [0u8; 164];
    let mut n = 0;
    for (row, min, max, bits) in [
        (&x.time[..], -H, H, 29),
        (&x.act[..], 0, H, 28),
        (&x.rate[..], 0, Q, 25),
        (&x.threshold[..], 0, Q, 25),
        (&x.trace[..], -B, B, 28),
    ] {
        for &z in row {
            assert!((min..=max).contains(&z));
            let code = z - min;
            for i in 0..bits {
                buf[n / 8] |= (((code >> i) & 1) as u8) << (n % 8);
                n += 1;
            }
        }
    }
    assert_eq!(n, 1312);
    buf
}
fn expand(buf: &[u8; 164]) -> Option<Leaf> {
    let mut x = Leaf::default();
    let mut n = 0;
    for (row, min, max, bits) in [
        (&mut x.time[..], -H, H, 29),
        (&mut x.act[..], 0, H, 28),
        (&mut x.rate[..], 0, Q, 25),
        (&mut x.threshold[..], 0, Q, 25),
        (&mut x.trace[..], -B, B, 28),
    ] {
        for z in row {
            let mut k = 0;
            for i in 0..bits {
                k |= (((buf[n / 8] >> (n % 8)) & 1) as i64) << i;
                n += 1;
            }
            *z = k + min;
            if *z > max {
                return None;
            }
        }
    }
    Some(x)
}
fn send(v: &Version, blocks: &State4) -> [Cell; 4] {
    std::array::from_fn(|i| {
        let payload = pack(&blocks[i]);
        Cell {
            owner: v.clone(),
            slot: i,
            payload,
            seal: digest(v, i, &payload),
        }
    })
}
fn join(v: &Version, x: &[Cell]) -> Option<State4> {
    if x.len() != 4 {
        return None;
    }
    let mut got = [false; 4];
    let mut blocks = State4::default();
    for row in x {
        let i = row.slot;
        if i >= 4 || got[i] || row.owner != *v || row.seal != digest(v, i, &row.payload) {
            return None;
        }
        blocks[i] = expand(&row.payload)?;
        got[i] = true;
    }
    Some(blocks)
}
pub fn fold(prior: &State, tip: &State, blocks: &State4) -> State4 {
    let owner = Version::new(prior, tip, 3);
    let mut sent = send(&owner, blocks);
    sent.reverse();
    join(&owner, &sent).unwrap()
}
pub fn replay(c: &Cfg, start: &State, events: &[Input], duration: u64) -> State {
    let mut s = start.clone();
    for x in events {
        s = tick(c, Some(&s), x, s.sequence() as usize, duration);
    }
    s
}
fn width(u: usize) -> u32 {
    assert!(u > 0);
    usize::BITS - (u - 1).leading_zeros()
}

pub fn forks(c: &Cfg, origin: &State, events: &[Input], duration: u64) -> Value {
    let birth = origin.sequence() as usize;
    let mut ids = BTreeMap::new();
    let mut distinct = BTreeMap::new();
    // Both parties know this ordered menu of events before the choice. No answer table.
    for x in &events[birth..birth + 64] {
        let cp = replay(c, origin, std::slice::from_ref(x), duration);
        ids.entry(cp.digest().to_string()).or_insert(*x);
        let state = snapshots(&cp, 4).iter().flat_map(pack).collect::<Vec<_>>();
        distinct.entry(state).or_insert(*x);
    }
    // The first occurrence ordering of distinct inputs can be recovered without the chosen state.
    let mut menu = vec![];
    for x in &events[birth..birth + 64] {
        if !menu.contains(x) {
            menu.push(*x);
        }
    }
    assert_eq!(ids.len(), menu.len());
    let bits = width(menu.len());
    for (j, x) in menu.iter().enumerate() {
        let message = (j as u8) & ((1u16 << bits) - 1) as u8;
        let decoded = replay(c, origin, &[menu[message as usize]], duration);
        let expected = tick(c, Some(origin), x, birth, duration);
        assert_eq!(decoded, expected);
    }
    let a = tick(c, Some(origin), &events[birth], birth, duration);
    let mut alt_input = events[birth];
    for k in 0..8 {
        alt_input[k] = H;
        alt_input[k + 32] = H;
    }
    let alt = tick(c, Some(origin), &alt_input, birth, duration);
    let a_data = snapshots(&a, 4);
    let b_data = snapshots(&alt, 4);
    assert_ne!(a_data[0], b_data[0]);
    let a_ver = Version::new(origin, &a, 3);
    let b_ver = Version::new(origin, &alt, 4);
    let a_wire = send(&a_ver, &a_data);
    let b_wire = send(&b_ver, &b_data);
    let mut splice = b_wire.clone();
    splice[0] = a_wire[0].clone();
    assert!(join(&b_ver, &splice).is_none());
    let mut duplicate = b_wire.clone();
    duplicate[1] = duplicate[0].clone();
    assert!(join(&b_ver, &duplicate).is_none());
    assert!(join(&b_ver, &b_wire[..3]).is_none());
    let mut dirty = b_wire.clone();
    dirty[1].payload[0] ^= 1;
    assert!(join(&b_ver, &dirty).is_none());
    // Restoring branch A uses an exact retained snapshot and replays the canonical event under a new epoch.
    let restored = replay(c, origin, &events[birth..birth + 1], duration);
    assert_eq!(restored, a);
    let fresh = Version::new(origin, &restored, 5);
    assert!(join(&fresh, &a_wire).is_none());
    assert_eq!(join(&fresh, &send(&fresh, &a_data)), Some(a_data.clone()));
    let adjacent = replay(c, &a, &events[birth + 1..birth + 2], duration);
    assert!(join(&Version::new(origin, &adjacent, 3), &a_wire).is_none());
    // Membership cannot prove arithmetic: the local producer can be wrong under correct labels.
    let mut bad = b_data.clone();
    bad[0] = a_data[0].clone();
    let received = join(&b_ver, &send(&b_ver, &bad)).unwrap();
    assert_ne!(received, b_data);
    let direct = snapshots(&alt, 4);
    assert_eq!(direct, b_data);
    let mut shadow = Traffic::default();
    let resumed = advance(c, &a_data, &events[birth + 1], Scheme::Tree, &mut shadow, 4);
    assert_eq!(resumed, snapshots(&adjacent, 4));
    json!({"branch_menu":64,"distinct_payloads":distinct.len(),"distinct_checkpoints":ids.len(),
    "menu_min_bits":bits,"menu_replays":menu.len(),"rejected":["mixed_tip","duplicate","missing","corrupt","retired_epoch","prior_step"],
    "wrong_with_correct_label":diff(&received,&b_data),"rollback_exact":true,"continued":true})
}
// Two disjoint changes relative to a common zero-state parent. No envelope bypass in the publisher.
pub fn independent_edits(c: &Cfg, duration: u64) -> Value {
    assert!(c.inhibition.is_empty());
    let zero = [0; 64];
    let start = tick(c, None, &zero, 0, duration);
    let mut report = json!({});
    for case in ["separable", "global_slot", "global_scale"] {
        let mut base = zero;
        if case == "global_slot" {
            for j in [8, 9, 24, 25] {
                base[j] = Q / 8;
                base[j + 32] = base[j];
            }
        }
        let mut a = base;
        let mut b = base;
        let mut union = base;
        let value = if case == "global_scale" {
            3 * Q / 2
        } else {
            Q / 4
        };
        for offset in [0, 32] {
            a[offset] = value;
            b[16 + offset] = value;
            union[offset] = value;
            union[16 + offset] = value;
        }
        let next = |x: &Input| snapshots(&tick(c, Some(&start), x, 1, duration), 4);
        let z = next(&base);
        let left = next(&a);
        let right = next(&b);
        assert!((0..4).all(|i| (i == 0 || left[i] == z[i]) && (i == 2 || right[i] == z[i])));
        let mut naive = z.clone();
        naive[0] = left[0].clone();
        naive[2] = right[2].clone();
        let truth = next(&union);
        let corrected = advance(
            c,
            &snapshots(&start, 4),
            &union,
            Scheme::Tree,
            &mut Traffic::default(),
            4,
        );
        assert_eq!(truth, corrected);
        let delta = diff(&naive, &truth);
        match case {
            "separable" => assert_eq!(delta, [0; 5]),
            "global_slot" => assert_eq!(delta[1], 1),
            "global_scale" => assert_eq!(delta, [0, 0, 0, 0, 2]),
            _ => unreachable!(),
        }
        report[case] = json!({"naive":delta,"native_selected":winners(&truth).len(),
                       "spliced_selected":winners(&naive).len(),"recombined":diff(&corrected,&truth)});
    }
    report
}
