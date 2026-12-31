use crate::bank::hash;
use codex_hepta_types::Digest32;
pub type R<T> = Result<T, &'static str>;
pub fn check(v: bool, w: &'static str) -> R<()> {
    if v { Ok(()) } else { Err(w) }
}

#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Bits {
    pub bytes: Vec<u8>,
    pub n: usize,
    read: usize,
}
impl Bits {
    pub fn put(&mut self, value: i64, n: usize) {
        assert!((0..(1_i64 << n)).contains(&value));
        for j in 0..n {
            if self.n % 8 == 0 {
                self.bytes.push(0);
            }
            self.bytes[self.n / 8] |= (((value >> j) & 1) as u8) << (self.n % 8);
            self.n += 1;
        }
    }
    pub fn get(&mut self, n: usize) -> R<i64> {
        check(self.read + n <= self.n, "length")?;
        let mut value = 0;
        for j in 0..n {
            value |= (((self.bytes[self.read / 8] >> (self.read % 8)) & 1) as i64) << j;
            self.read += 1;
        }
        Ok(value)
    }
    pub fn end(&self) -> R<()> {
        check(self.n == self.read, "extra")
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Key {
    pub model: Digest32,
    pub job: u64,
    pub epoch: u64,
    pub seq: u64,
    pub request: u64,
    pub expires: u64,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Fault {
    None,
    Reverse,
    Drop,
    Duplicate,
    WrongLane,
    Phase,
    Stale,
    Future,
    WrongJob,
    WrongRequest,
    WrongModel,
    OldEpoch,
    Late,
    Damage,
    SecondDrop,
    SecondLate,
    Range,
    CommonError,
    WrongMass,
    SameOffset,
    LastLoss,
}
#[derive(Default, Debug)]
pub struct Bus {
    pub messages: usize,
    pub rounds: usize,
    pub bits: usize,
    pub bytes: usize,
}
pub const HEADER: usize = 108;
fn frame(key: Key, lane: u8, phase: u8, payload: &Bits) -> Vec<u8> {
    let mut out = vec![lane, phase];
    out.extend((payload.n as u16).to_le_bytes());
    for v in [key.job, key.epoch, key.seq, key.request, key.expires] {
        out.extend(v.to_le_bytes());
    }
    out.extend(key.model.as_array());
    out.extend(&payload.bytes);
    let d = hash(&out);
    out.extend(d.as_array());
    assert_eq!(out.len(), HEADER + payload.bytes.len());
    out
}
fn read(v: &[u8], key: Key, phase: u8, clock: u64) -> R<(usize, Bits)> {
    check(clock <= key.expires, "expired")?;
    check(v.len() >= HEADER, "short")?;
    check(
        hash(&v[..v.len() - 32]).as_array() == &v[v.len() - 32..],
        "damaged",
    )?;
    let lane = v[0] as usize;
    check(lane < 2, "lane")?;
    check(v[1] == phase, "phase")?;
    let n = u16::from_le_bytes(v[2..4].try_into().unwrap()) as usize;
    check(n <= 153 && v.len() == HEADER + n.div_ceil(8), "width")?;
    let labels = ["job", "epoch", "sequence", "request", "window"];
    for (i, e) in [key.job, key.epoch, key.seq, key.request, key.expires]
        .iter()
        .enumerate()
    {
        check(v[4 + 8 * i..12 + 8 * i] == e.to_le_bytes(), labels[i])?;
    }
    check(&v[44..76] == key.model.as_array(), "model")?;
    let bytes = v[76..v.len() - 32].to_vec();
    if n % 8 != 0 {
        check((bytes[n / 8] >> (n % 8)) == 0, "padding")?;
    }
    Ok((lane, Bits { bytes, n, read: 0 }))
}
impl Bus {
    pub fn exchange(
        &mut self,
        key: Key,
        clock: u64,
        phase: u8,
        payload: [Bits; 2],
        fault: Fault,
    ) -> R<[Bits; 2]> {
        let mut queue = vec![];
        self.rounds += 1;
        for (i, p) in payload.iter().enumerate() {
            let mut stamp = key;
            let mut kind = phase;
            let mut lane = i as u8;
            if i == 1 {
                match fault {
                    Fault::Drop => continue,
                    Fault::SecondDrop if phase == 2 => continue,
                    Fault::LastLoss if phase == 4 => continue,
                    Fault::Phase => kind += 1,
                    Fault::WrongLane => lane = 2,
                    Fault::Stale => stamp.seq -= 1,
                    Fault::Future => stamp.seq += 1,
                    Fault::OldEpoch => stamp.epoch -= 1,
                    Fault::WrongJob => stamp.job += 1,
                    Fault::WrongRequest => stamp.request += 1,
                    Fault::WrongModel => stamp.model = hash(b"other config"),
                    _ => {}
                }
            }
            let mut buf = frame(stamp, lane, kind, p);
            if fault == Fault::Damage && i == 0 {
                buf[76] ^= 1;
            }
            self.messages += 1;
            self.bits += p.n;
            self.bytes += buf.len();
            queue.push(buf);
        }
        if fault == Fault::Duplicate {
            queue.push(queue[0].clone());
        }
        if fault == Fault::Reverse {
            queue.reverse();
        }
        let mut slots = [None, None];
        for v in queue {
            let actual = if fault == Fault::Late || (fault == Fault::SecondLate && phase == 2) {
                key.expires + 1
            } else {
                clock
            };
            let (i, p) = read(&v, key, phase, actual)?;
            check(slots[i].replace(p).is_none(), "duplicate")?;
        }
        let [a, b] = slots;
        Ok([a.ok_or("missing")?, b.ok_or("missing")?])
    }
}
