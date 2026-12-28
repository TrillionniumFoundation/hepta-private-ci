//! Inverse-only admission: compare decoded HIA bytes to the original fields.
//!
//! No function here writes a preimage or supplies replacement output. A failed
//! comparison discards the native reply before hashing or exposing a digest.

use super::word;

struct Reader<'a> {
    remaining: &'a [u8],
}

impl Reader<'_> {
    fn take(&mut self, length: usize) -> Option<&[u8]> {
        let bytes = self.remaining.get(..length)?;
        self.remaining = self.remaining.get(length..)?;
        Some(bytes)
    }

    fn bytes(&mut self, expected: &[u8]) -> Option<()> {
        (self.take(expected.len())? == expected).then_some(())
    }

    fn number(&mut self, expected: u64, width: usize) -> Option<()> {
        let actual = self.take(width)?.iter().try_fold(0_u64, |value, byte| {
            value.checked_mul(256)?.checked_add(u64::from(*byte))
        })?;
        (actual == expected).then_some(())
    }

    fn scalar(&mut self, source: &[u8], offset: usize, width: usize) -> Option<()> {
        self.number(word(source, offset)?, width)
    }

    fn tag(&mut self, source: &[u8], offset: usize, base: u64) -> Option<()> {
        self.number(word(source, offset)?.checked_sub(base)?, 1)
    }

    fn range(&mut self, source: &[u8], offset: usize, length: usize) -> Option<()> {
        self.bytes(source.get(offset..offset.checked_add(length)?)?)
    }

    fn identifier(&mut self, source: &[u8], offset: usize) -> Option<()> {
        let length = word(source, offset)?;
        if !(1..=128).contains(&length) {
            return None;
        }
        self.number(length, 4)?;
        self.range(
            source,
            offset.checked_add(8)?,
            usize::try_from(length).ok()?,
        )
    }

    fn disposition(
        &mut self,
        source: &[u8],
        tag_at: usize,
        reason_at: usize,
        id_at: usize,
        slow_base: u64,
    ) -> Option<()> {
        let tag = word(source, tag_at)?;
        self.tag(source, tag_at, 10001)?;
        match tag {
            10001 => self.identifier(source, id_at),
            10002 => self.tag(source, reason_at, slow_base),
            10003 => self.tag(source, reason_at, 12001),
            _ => None,
        }
    }
}

fn candidates(reader: &mut Reader<'_>, source: &[u8], operation: u64) -> Option<()> {
    let count = usize::try_from(word(source, 16)?).ok()?;
    let stride = if operation == 0 { 216 } else { 136 };
    if !(1..=128).contains(&count)
        || source.len() != 32_usize.checked_add(count.checked_mul(stride)?)?
    {
        return None;
    }
    if operation == 0 {
        reader.bytes(b"hepta.intuition.calibrated-candidate-set.v1")?;
    } else {
        reader.bytes(b"hepta.intuition.calibrated-candidate-order.v1")?;
    }
    reader.scalar(source, 16, 4)?;
    for index in 0..count {
        let at = 32 + index * stride;
        reader.identifier(source, at)?;
        if operation == 0 {
            for (offset, width) in [(136, 1), (144, 1), (152, 8), (160, 8), (168, 8), (176, 8)] {
                reader.scalar(source, at + offset, width)?;
            }
            reader.range(source, at + 184, 32)?;
        }
    }
    Some(())
}

fn request(reader: &mut Reader<'_>, source: &[u8]) -> Option<()> {
    if source.len() != 1008 {
        return None;
    }
    reader.bytes(b"hepta.intuition.calibrated-request.v1")?;
    reader.identifier(source, 32)?;
    reader.range(source, 336, 160)?;
    for (offset, width) in [(168, 8), (176, 8), (184, 8), (192, 4), (200, 4)] {
        reader.scalar(source, offset, width)?;
    }
    reader.tag(source, 208, 1001)?;
    reader.range(source, 496, 224)?;
    reader.scalar(source, 216, 4)?;
    reader.scalar(source, 224, 4)?;
    reader.range(source, 720, 128)?;
    for (offset, width) in [(232, 8), (240, 8), (248, 8), (256, 4)] {
        reader.scalar(source, offset, width)?;
    }
    reader.range(source, 848, 128)?;
    for (offset, width) in [(264, 8), (272, 8), (280, 8), (288, 8), (296, 4)] {
        reader.scalar(source, offset, width)?;
    }
    reader.tag(source, 304, 2001)?;
    match word(source, 304)? {
        2001 => Some(()),
        2002 => {
            reader.range(source, 976, 32)?;
            reader.scalar(source, 312, 8)?;
            reader.scalar(source, 320, 8)
        }
        _ => None,
    }
}

fn receipt_prefix(reader: &mut Reader<'_>, source: &[u8]) -> Option<()> {
    if source.len() != 592 {
        return None;
    }
    reader.bytes(b"hepta.intuition.calibrated-decision.v1")?;
    reader.identifier(source, 32)?;
    reader.range(source, 368, 224)?;
    for (offset, width) in [(168, 8), (176, 8), (184, 8), (192, 4), (200, 4)] {
        reader.scalar(source, offset, width)?;
    }
    reader.tag(source, 208, 1001)?;
    reader.disposition(source, 216, 224, 232, 11001)?;
    reader.scalar(source, 16, 4)
}

fn items(reader: &mut Reader<'_>, source: &[u8]) -> Option<()> {
    let payload = source.len().checked_sub(32)?;
    let count = payload.checked_div(144)?;
    if !(1..=1024).contains(&count) || count.checked_mul(144)? != payload {
        return None;
    }
    let next = word(source, 24)?.checked_add(u64::try_from(count).ok()?)?;
    if next > word(source, 16)? {
        return None;
    }
    for index in 0..count {
        let at = 32 + index * 144;
        reader.identifier(source, at)?;
        reader.scalar(source, at + 136, 8)?;
    }
    Some(())
}

pub(super) fn matches(source: &[u8], payload: &[u8]) -> Option<()> {
    let mut reader = Reader { remaining: payload };
    match word(source, 8)? {
        operation @ (0 | 1) => candidates(&mut reader, source, operation)?,
        2 => request(&mut reader, source)?,
        3 => receipt_prefix(&mut reader, source)?,
        4 => items(&mut reader, source)?,
        5 if source.len() == 48 => {
            reader.scalar(source, 32, 8)?;
            reader.scalar(source, 40, 8)?;
        }
        6 if source.len() == 96 => {
            reader.bytes(b"hepta.intuition.calibrated-decision.v2")?;
            reader.range(source, 32, 64)?;
        }
        7 if source.len() == 136 => {
            reader.bytes(b"hepta.intuition.calibrated-decision.v3\0")?;
            reader.range(source, 32, 96)?;
            reader.scalar(source, 128, 1)?;
        }
        8 if source.len() == 296 => {
            reader.bytes(b"hepta.intuition.production-decision.v1\0")?;
            reader.range(source, 32, 96)?;
            reader.tag(source, 128, 1001)?;
            reader.tag(source, 136, 13001)?;
            reader.disposition(source, 144, 152, 160, 14001)?;
        }
        _ => return None,
    }
    reader.remaining.is_empty().then_some(())
}
