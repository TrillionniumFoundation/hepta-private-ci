//! G17A development decoder. The caller supplies two trusted pins and SHA-256.
//! No implicit selection, external side effect, or release authorization.
#![forbid(unsafe_code)]

pub const ROWS: usize = 257;
pub const MODEL_LEN: usize = 1542;
pub const BODY_LEN: usize = 1093;
pub const OFFSET_LEN: usize = 514;
pub const MANIFEST_LEN: usize = 108;
pub type Digest = [u8; 32];
pub type Checked<T> = Result<T, &'static str>;
pub type Sha256 = fn(&[u8]) -> Checked<Digest>;

#[derive(Clone, Copy)]
pub struct Pins {
    pub manifest: Digest,
    pub original: Digest,
}

pub struct RankOnly {
    pins: Pins,
    sha256: Sha256,
    layout: u8,
    offset: Digest,
    differences: [[i32; 2]; ROWS],
}

pub struct Restored {
    layout: u8,
    bytes: [u8; MODEL_LEN],
}

pub struct Decision {
    pub relative: [i32; 3],
    pub order: [u8; 3],
}

impl Decision {
    pub fn top1(&self) -> u8 {
        self.order[0]
    }
}

pub fn ranking(scores: [i32; 3]) -> [u8; 3] {
    let mut columns = [0u8, 1, 2];
    columns.sort_unstable_by(|&i, &j| {
        scores[j as usize]
            .cmp(&scores[i as usize])
            .then_with(|| i.cmp(&j))
    });
    columns
}

fn features(row: &[i8]) -> Checked<()> {
    if row.len() != ROWS || row[ROWS - 1] != 8 || row.iter().any(|x| !(-8..=8).contains(x)) {
        return Err("feature contract");
    }
    Ok(())
}

fn field(body: &[u8], index: usize) -> Checked<i32> {
    // For k in 0..514 the final access is floor(17*513/8)+2 = 1092.
    let bit = 17 * index;
    let at = bit / 8;
    let word = u32::from_le_bytes([body[at], body[at + 1], body[at + 2], 0]);
    let code = (word >> (bit % 8)) & 0x1ffff;
    if code == 0x1ffff {
        return Err("reserved field");
    }
    Ok(code as i32 - 65535)
}

fn byte_index(layout: u8, i: usize, c: usize) -> usize {
    2 * if layout == 0 { c * ROWS + i } else { i * 3 + c }
}

impl RankOnly {
    pub fn decode(pins: Pins, header: &[u8], body: &[u8], sha256: Sha256) -> Checked<Self> {
        if header.len() != MANIFEST_LEN || sha256(header)? != pins.manifest {
            return Err("manifest length or digest");
        }
        let layout = header[4];
        if &header[..4] != b"G17A"
            || layout > 1
            || header[5] != 3
            || u16::from_le_bytes([header[6], header[7]]) as usize != ROWS
            || u16::from_le_bytes([header[8], header[9]]) as usize != BODY_LEN
            || u16::from_le_bytes([header[10], header[11]]) as usize != OFFSET_LEN
        {
            return Err("header layout");
        }
        if header[12..44] != pins.original[..] {
            return Err("original pin");
        }
        if body.len() != BODY_LEN || header[44..76] != sha256(body)?[..] {
            return Err("body length or digest");
        }
        if body[BODY_LEN - 1] & 0xfc != 0 {
            return Err("nonzero padding");
        }
        let mut differences = [[0; 2]; ROWS];
        for (i, pair) in differences.iter_mut().enumerate() {
            let a = field(body, 2 * i)?;
            let b = field(body, 2 * i + 1)?;
            if 0.max(a).max(b) - 0.min(a).min(b) > 65535 {
                return Err("no common signed offset");
            }
            *pair = [a, b];
        }
        let mut offset = [0; 32];
        offset.copy_from_slice(&header[76..108]);
        Ok(Self {
            pins,
            sha256,
            layout,
            offset,
            differences,
        })
    }

    pub fn layout(&self) -> u8 {
        self.layout
    }

    pub fn offset_digest(&self) -> Digest {
        self.offset
    }

    pub fn rank(&self, row: &[i8]) -> Checked<Decision> {
        features(row)?;
        // Every partial sum has magnitude at most 257*8*65535 = 134739960.
        let mut relative = [0; 3];
        for (&x, &[a, b]) in row.iter().zip(&self.differences) {
            relative[1] += i32::from(x) * a;
            relative[2] += i32::from(x) * b;
        }
        Ok(Decision {
            relative,
            order: ranking(relative),
        })
    }

    pub fn restore(&self, offset: &[u8]) -> Checked<Restored> {
        if offset.len() != OFFSET_LEN || (self.sha256)(offset)? != self.offset {
            return Err("offset length or digest");
        }
        let mut bytes = [0; MODEL_LEN];
        for (i, &[a, b]) in self.differences.iter().enumerate() {
            let t = i32::from(i16::from_le_bytes([offset[2 * i], offset[2 * i + 1]]));
            for (c, value) in [t, t + a, t + b].into_iter().enumerate() {
                let w = i16::try_from(value).map_err(|_| "i16 reconstruction")?;
                let start = byte_index(self.layout, i, c);
                bytes[start..start + 2].copy_from_slice(&w.to_le_bytes());
            }
        }
        if (self.sha256)(&bytes)? != self.pins.original {
            return Err("reassembled original");
        }
        Ok(Restored {
            layout: self.layout,
            bytes,
        })
    }
}

impl Restored {
    pub fn original(&self) -> &[u8; MODEL_LEN] {
        &self.bytes
    }

    pub fn scores(&self, row: &[i8]) -> Checked<[i32; 3]> {
        features(row)?;
        let mut scores = [0; 3];
        for (i, &x) in row.iter().enumerate() {
            for (c, score) in scores.iter_mut().enumerate() {
                let at = byte_index(self.layout, i, c);
                let w = i16::from_le_bytes([self.bytes[at], self.bytes[at + 1]]);
                *score += i32::from(x) * i32::from(w);
            }
        }
        Ok(scores)
    }
}
