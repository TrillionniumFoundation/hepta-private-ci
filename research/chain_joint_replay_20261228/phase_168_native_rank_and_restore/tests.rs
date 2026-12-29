//! Synthetic protocol examples only. No historic observations.
use super::*;

struct Example {
    header: Vec<u8>,
    body: Vec<u8>,
    offset: Vec<u8>,
    original: Vec<u8>,
}

fn sample(layout: u8, first: [i16; 3], last: [i16; 3]) -> Example {
    let mut rows = [[0i16; 3]; ROWS];
    rows[0] = first;
    rows[ROWS - 1] = last;
    let mut body = vec![0; BODY_LEN];
    let mut offset = Vec::new();
    let mut bit = 0usize;
    for [x, y, z] in rows {
        offset.extend_from_slice(&x.to_le_bytes());
        for w in [y, z] {
            let code = i32::from(w) - i32::from(x) + 65535;
            for n in 0..17 {
                if code & (1 << n) != 0 {
                    body[bit / 8] |= 1 << (bit % 8);
                }
                bit += 1;
            }
        }
    }
    let mut original = Vec::new();
    for index in 0..3 * ROWS {
        let item = if layout == 0 {
            rows[index % ROWS][index / ROWS]
        } else {
            rows[index / 3][index % 3]
        };
        original.extend_from_slice(&item.to_le_bytes());
    }
    let mut header = b"G17A".to_vec();
    header.extend_from_slice(&[layout, 3]);
    for n in [257u16, 1093, 514] {
        header.extend_from_slice(&n.to_le_bytes());
    }
    for bytes in [&original, &body, &offset] {
        header.extend_from_slice(&sha256(bytes).unwrap());
    }
    Example {
        header,
        body,
        offset,
        original,
    }
}

impl Example {
    fn pins(&self) -> Pins {
        Pins {
            manifest: sha256(&self.header).unwrap(),
            original: sha256(&self.original).unwrap(),
        }
    }

    fn decode(&self) -> Checked<RankOnly> {
        RankOnly::decode(self.pins(), &self.header, &self.body, sha256)
    }
}

fn vector() -> [i8; ROWS] {
    let mut row = [0; ROWS];
    row[0] = 1;
    row[ROWS - 1] = 8;
    row
}

#[test]
fn restore_two_orders_and_extremes() {
    for layout in [0, 1] {
        let e = sample(layout, [-32768, 32767, 32767], [-32768, -32768, 32767]);
        assert_eq!(e.body[BODY_LEN - 1], 3);
        let rank = e.decode().unwrap();
        let result = rank.rank(&vector()).unwrap();
        assert_eq!(result.relative, [0, 65535, 9 * 65535]);
        assert_eq!(result.top1(), 2);
        let model = rank.restore(&e.offset).unwrap();
        assert_eq!(&model.original()[..], &e.original[..]);
        assert_eq!(
            model.scores(&vector()).unwrap(),
            [9 * -32768, 32767 - 8 * 32768, 9 * 32767]
        );
    }
}

#[test]
fn canonical_tie_preference() {
    for a in -1..=1 {
        for b in -1..=1 {
            for c in -1..=1 {
                let values = [a, b, c];
                let max = values.iter().max().unwrap();
                let expected = values.iter().position(|k| k == max).unwrap();
                assert_eq!(ranking(values)[0] as usize, expected);
            }
        }
    }
    let e = sample(1, [0, 1, 1], [-2; 3]);
    let rank = e.decode().unwrap();
    assert_eq!(rank.rank(&vector()).unwrap().top1(), 1);
}

#[test]
fn invalid_feature_or_descriptor() {
    let mut e = sample(0, [0; 3], [0; 3]);
    let rank = e.decode().unwrap();
    assert!(rank.rank(&vector()[..256]).is_err());
    let mut v = vector();
    v[0] = 9;
    assert!(rank.rank(&v).is_err());
    assert!(rank.rank(&[0; ROWS]).is_err());
    e.header[4] = 2;
    assert!(e.decode().is_err());
    let _ = e.header.pop();
    assert!(e.decode().is_err());
    assert!(run(&[]).is_err());
}

#[test]
fn external_pins_and_offset_are_mandatory() {
    let mut e = sample(1, [1, 2, 3], [0; 3]);
    let mut p = e.pins();
    p.original[0] ^= 1;
    assert!(RankOnly::decode(p, &e.header, &e.body, sha256).is_err());
    let mut p = e.pins();
    p.manifest[0] ^= 1;
    assert!(RankOnly::decode(p, &e.header, &e.body, sha256).is_err());
    let rank = e.decode().unwrap();
    e.offset[0] ^= 1;
    assert!(rank.restore(&e.offset).is_err());
    e.header[76..].copy_from_slice(&sha256(&e.offset).unwrap());
    assert!(matches!(
        e.decode().unwrap().restore(&e.offset),
        Err("reassembled original")
    ));
}

#[test]
fn canonical_reserved_span_and_padding() {
    let mut e = sample(1, [0; 3], [0; 3]);
    e.body[2] |= 1;
    e.header[44..76].copy_from_slice(&sha256(&e.body).unwrap());
    assert!(matches!(e.decode(), Err("reserved field")));
    let mut e = sample(1, [-32768, -32768, 32767], [0; 3]);
    e.body[0] = 0;
    e.body[1] = 0;
    e.header[44..76].copy_from_slice(&sha256(&e.body).unwrap());
    assert!(matches!(e.decode(), Err("no common signed offset")));
    let mut e = sample(1, [0; 3], [0; 3]);
    e.body[BODY_LEN - 1] |= 4;
    e.header[44..76].copy_from_slice(&sha256(&e.body).unwrap());
    assert!(matches!(e.decode(), Err("nonzero padding")));
}

#[test]
fn signed_offset_range_is_checked() {
    let mut e = sample(0, [0, 1, 2], [0; 3]);
    e.offset[..2].copy_from_slice(&32767i16.to_le_bytes());
    e.header[76..].copy_from_slice(&sha256(&e.offset).unwrap());
    assert!(matches!(
        e.decode().unwrap().restore(&e.offset),
        Err("i16 reconstruction")
    ));
}
