//! Read an independently pinned HCSN research inventory and its NPY frames.
//! No paths, publication, selection or PFT solver claims. Owner numbers here
//! identify parameter layout partitions, never operators or PFT participants.

use std::collections::BTreeSet;
use std::io;
use std::io::Read;

use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;

const MAGIC: &[u8] = b"hepta.hcsn.frame-index.v2\0";
const INDEX_LIMIT: usize = 32 << 20;
const NPY_HEADER: u32 = 128;
const READ_SIZE: usize = 32 << 10;

/// Both pins come from the caller's independent reference. They bind the
/// original JSON document and the canonical binary projection separately.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnStreamPinsV2 {
    pub manifest: Digest32,
    pub index: Digest32,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct HcsnStreamCountsV2 {
    pub tensors: u32,
    pub frames: u32,
    pub owners: u32,
    pub physical_bytes: u64,
    pub parameters: u64,
    pub buffers: u64,
    pub nonzero_parameters: u64,
    pub nonzero_buffers: u64,
}

/// All frames and tensors matched in manifest order at read time. Reverify
/// when loading from mutable storage. No future availability is implied.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HcsnStreamReadbackV2 {
    pub pins: HcsnStreamPinsV2,
    pub counts: HcsnStreamCountsV2,
    pub flat_f32le: Digest32,
}

fn require(ok: bool, message: &'static str) -> io::Result<()> {
    if !ok {
        return Err(io::Error::new(io::ErrorKind::InvalidData, message));
    }
    Ok(())
}

struct Decoder<'a>(&'a [u8]);

impl<'a> Decoder<'a> {
    fn take(&mut self, size: usize) -> io::Result<&'a [u8]> {
        let (head, tail) = self
            .0
            .split_at_checked(size)
            .ok_or(io::ErrorKind::UnexpectedEof)?;
        self.0 = tail;
        Ok(head)
    }

    fn word(&mut self) -> io::Result<u32> {
        let mut bytes = [0; 4];
        self.0.read_exact(&mut bytes)?;
        Ok(u32::from_be_bytes(bytes))
    }

    fn count(&mut self) -> io::Result<u64> {
        let mut bytes = [0; 8];
        self.0.read_exact(&mut bytes)?;
        Ok(u64::from_be_bytes(bytes))
    }

    fn digest(&mut self) -> io::Result<Digest32> {
        let mut bytes = [0; 32];
        self.0.read_exact(&mut bytes)?;
        Ok(Digest32::from_array(bytes))
    }
}

struct Frame {
    offset: u64,
    scalars: u32,
    nonzero: u32,
    bytes: u32,
    digest: Digest32,
}

struct Tensor {
    parameter: bool,
    digest: Digest32,
    frames: Vec<Frame>,
}

fn decode(
    index: &[u8],
    pins: HcsnStreamPinsV2,
    budget: u64,
) -> io::Result<(HcsnStreamCountsV2, Vec<Tensor>)> {
    require(
        index.len() <= INDEX_LIMIT && Digest32::of_bytes(index) == pins.index,
        "index pin",
    )?;
    let mut d = Decoder(index);
    require(
        d.take(MAGIC.len())? == MAGIC && !pins.manifest.is_zero() && d.digest()? == pins.manifest,
        "manifest pin",
    )?;
    let cap = d.word()?;
    let tensors = d.word()?;
    let frames = d.word()?;
    require(
        (256..=64 << 20).contains(&cap)
            && (1..=100_000).contains(&tensors)
            && frames >= tensors
            && frames as usize <= index.len() / 52,
        "inventory bounds",
    )?;
    let expected = HcsnStreamCountsV2 {
        tensors,
        frames,
        owners: d.word()?,
        physical_bytes: d.count()?,
        parameters: d.count()?,
        buffers: d.count()?,
        nonzero_parameters: d.count()?,
        nonzero_buffers: d.count()?,
    };
    require(expected.physical_bytes <= budget, "physical byte budget")?;
    let mut counts = HcsnStreamCountsV2::default();
    let mut names = BTreeSet::new();
    let mut owners = BTreeSet::new();
    let mut inventory = Vec::new();
    for _ in 0..tensors {
        let length = d.word()? as usize;
        let name = d.take(length)?;
        require(
            (1..=160).contains(&length)
                && name[0].is_ascii_alphabetic()
                && name
                    .iter()
                    .all(|c| c.is_ascii_alphanumeric() || b"_.:-".contains(c))
                && names.insert(name),
            "tensor name",
        )?;
        owners.insert(d.word()?);
        let role = d.word()?;
        let rank = d.word()?;
        require(role <= 1 && (1..=16).contains(&rank), "tensor type")?;
        let mut size = 1_u64;
        for _ in 0..rank {
            let n = d.count()?;
            require(n > 0, "positive dimension")?;
            size = size.checked_mul(n).ok_or(io::ErrorKind::InvalidData)?;
        }
        let digest = d.digest()?;
        let pieces = d.word()?;
        require(
            pieces > 0 && pieces <= frames - counts.frames,
            "frame count",
        )?;
        let mut parts = Vec::new();
        let mut end = 0_u64;
        let mut nz = 0_u64;
        for _ in 0..pieces {
            let frame = Frame {
                offset: d.count()?,
                scalars: d.word()?,
                nonzero: d.word()?,
                bytes: d.word()?,
                digest: d.digest()?,
            };
            require(
                frame.offset == end
                    && frame.scalars > 0
                    && frame.nonzero <= frame.scalars
                    && frame.bytes <= cap
                    && u64::from(frame.bytes)
                        == u64::from(NPY_HEADER) + 4 * u64::from(frame.scalars),
                "frame geometry",
            )?;
            end += u64::from(frame.scalars);
            nz += u64::from(frame.nonzero);
            counts.physical_bytes += u64::from(frame.bytes);
            counts.frames += 1;
            parts.push(frame);
        }
        require(end == size, "tensor extent")?;
        if role == 0 {
            counts.parameters += size;
            counts.nonzero_parameters += nz;
        } else {
            counts.buffers += size;
            counts.nonzero_buffers += nz;
        }
        inventory.push(Tensor {
            parameter: role == 0,
            digest,
            frames: parts,
        });
        counts.tensors += 1;
    }
    counts.owners = u32::try_from(owners.len()).map_err(|_| io::ErrorKind::InvalidData)?;
    require(d.0.is_empty() && counts == expected, "inventory coverage")?;
    Ok((counts, inventory))
}

fn read_frame(
    mut reader: impl Read,
    frame: &Frame,
    buf: &mut [u8],
    tensor: &mut Digest32Builder,
    flat: &mut Digest32Builder,
) -> io::Result<()> {
    let count = frame.scalars;
    let mut header = [0_u8; NPY_HEADER as usize];
    reader.read_exact(&mut header)?;
    let text = format!("{{'descr': '<f4', 'fortran_order': False, 'shape': ({count},), }}");
    let canonical = format!("{text:<117}\n");
    require(
        header[..10] == *b"\x93NUMPY\x01\x00v\x00" && &header[10..] == canonical.as_bytes(),
        "NPY v1 f32 header",
    )?;
    let mut file = Digest32Builder::default();
    file.update(&header);
    let mut nz = 0_u32;
    let mut left = (frame.bytes - NPY_HEADER) as usize;
    while left > 0 {
        let size = left.min(buf.len());
        let bytes = &mut buf[..size];
        reader.read_exact(bytes)?;
        file.update(bytes);
        tensor.update(bytes);
        flat.update(bytes);
        for word in bytes.as_chunks::<4>().0 {
            let x = f32::from_le_bytes(*word);
            require(x.is_finite(), "finite scalar")?;
            nz += u32::from(x != 0.0);
        }
        left -= size;
    }
    require(reader.read(&mut buf[..1])? == 0, "frame EOF")?;
    require(
        nz == frame.nonzero && file.finish() == frame.digest,
        "frame contents",
    )
}

/// The caller pins both metadata documents, supplies authorized immutable
/// readers by zero-based ordinal and owns file/namespace checks. Index shape,
/// per-tensor coverage and total cost are checked before opening frame zero.
/// Physical bytes include each 128-byte NPY header. The budget excludes the
/// index, JSON and per-reader EOF probe. Up to one reader is active at a time.
pub fn verify_hcsn_stream_v2<R: Read>(
    index: &[u8],
    pins: HcsnStreamPinsV2,
    max_physical_bytes: u64,
    mut open: impl FnMut(u32) -> io::Result<R>,
) -> io::Result<HcsnStreamReadbackV2> {
    verify_frames(
        index,
        pins,
        max_physical_bytes,
        |ordinal, part, buf, tensor, flat| read_frame(open(ordinal)?, part, buf, tensor, flat),
    )
}

/// Read complete NPY files in manifest order from one delimited source.
/// The producer must close the stream at the end of the version.
/// The caller supplies validated pins and enforces cancellation and deadlines.
pub fn verify_hcsn_sequence_v2(
    index: &[u8],
    pins: HcsnStreamPinsV2,
    max_physical_bytes: u64,
    mut reader: impl Read,
) -> io::Result<HcsnStreamReadbackV2> {
    let receipt = verify_frames(
        index,
        pins,
        max_physical_bytes,
        |_, part, buf, tensor, flat| {
            let source = reader.by_ref().take(u64::from(part.bytes));
            read_frame(source, part, buf, tensor, flat)
        },
    )?;
    require(reader.read(&mut [0; 1])? == 0, "sequence EOF")?;
    Ok(receipt)
}

fn verify_frames(
    index: &[u8],
    pins: HcsnStreamPinsV2,
    max_physical_bytes: u64,
    mut consume: impl FnMut(
        u32,
        &Frame,
        &mut [u8],
        &mut Digest32Builder,
        &mut Digest32Builder,
    ) -> io::Result<()>,
) -> io::Result<HcsnStreamReadbackV2> {
    let (counts, inventory) = decode(index, pins, max_physical_bytes)?;
    let mut flat = Digest32Builder::default();
    let mut buffer = vec![0_u8; READ_SIZE];
    let mut ordinal = 0;
    for t in inventory {
        let mut tensor = Digest32Builder::default();
        for part in t.frames {
            consume(ordinal, &part, &mut buffer, &mut tensor, &mut flat)?;
            ordinal += 1;
        }
        require(
            tensor.finish() == t.digest,
            if t.parameter {
                "parameter contents"
            } else {
                "buffer contents"
            },
        )?;
    }
    Ok(HcsnStreamReadbackV2 {
        pins,
        counts,
        flat_f32le: flat.finish(),
    })
}

#[cfg(test)]
#[path = "hcsn_stream_tests.rs"]
mod tests;
