/// Read the reference journal before its header and complete frames are decoded.
/// Kept separate so qualification can measure the exact input consumption bound.
fn read_journal_bytes(reader: &mut impl Read) -> Result<Vec<u8>, CellSplitExecutionErrorV1> {
    let mut bytes = Vec::new();
    reader.take(MAX_JOURNAL_BYTES + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > MAX_JOURNAL_BYTES {
        return Err(CellSplitExecutionErrorV1::JournalTooLarge);
    }
    Ok(bytes)
}
