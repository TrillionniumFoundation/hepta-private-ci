// This file is included in a private temporary copy of the previous protocol module.
pub fn pipe_exchange(key: Key, lane: usize, phase: u8, payload: Bits) -> R<Bits> {
    let frame = frame(key, lane as u8, phase, &payload);
    crate::write_frame(&frame);
    let inbound = crate::read_frame().ok_or("peer missing")?;
    let (origin, bits) = read(&inbound, key, phase, key.seq * 100 + 1)?;
    check(origin == 1 - lane, "lane")?;
    Ok(bits)
}
