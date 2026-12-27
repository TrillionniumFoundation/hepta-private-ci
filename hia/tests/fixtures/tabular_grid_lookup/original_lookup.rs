include!("lookup_common.rs");
include!("fixture.rs");

use std::io::Read;
use std::io::Write;

fn take<'a>(input: &mut &'a [u8], count: usize) -> ProjectionResult<&'a [u8]> {
    let (head, tail) = input
        .split_at_checked(count)
        .ok_or("truncated original-oracle corpus")?;
    *input = tail;
    Ok(head)
}

fn word<const N: usize>(input: &mut &[u8]) -> ProjectionResult<[u8; N]> {
    Ok(take(input, N)?.try_into()?)
}

fn read_id(input: &mut &[u8]) -> ProjectionResult<StableId> {
    let length = u16::from_be_bytes(word(input)?) as usize;
    Ok(StableId::new(std::str::from_utf8(take(input, length)?)?)?)
}

fn main() -> ProjectionResult<()> {
    let mut input = Vec::new();
    std::io::stdin()
        .take(16 * 1024 * 1024 + 1)
        .read_to_end(&mut input)?;
    if input.len() > 16 * 1024 * 1024 {
        return Err("original-oracle corpus size".into());
    }
    let mut input = input.as_slice();
    if take(&mut input, 8)? != b"HEPTLK01" {
        return Err("original-oracle corpus magic".into());
    }
    let count = u32::from_be_bytes(word(&mut input)?);
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    for _ in 0..count {
        let cell_count = u32::from_be_bytes(word(&mut input)?) as usize;
        let query_count = u32::from_be_bytes(word(&mut input)?) as usize;
        if cell_count > MAX_CELLS || query_count > 1024 {
            return Err("original-oracle corpus count".into());
        }
        let mut cells = Vec::with_capacity(cell_count);
        for _ in 0..cell_count {
            let sensor_id = read_id(&mut input)?;
            let action_id = read_id(&mut input)?;
            let value = FixedQ32::from_raw(i64::from_be_bytes(word(&mut input)?));
            let evidence = Digest32::from_array(word(&mut input)?);
            cells.push(TabularOperatorCellV1 {
                sensor_id,
                action_id,
                sample_count: 1,
                mean_target: value,
                minimum_target: value,
                maximum_target: value,
                evidence_digest: evidence,
            });
        }
        let (model, _) = fixture_with_cells(cells)?;
        for _ in 0..query_count {
            let sensor = read_id(&mut input)?;
            let action = read_id(&mut input)?;
            match model.predict_original(&sensor, &action) {
                Ok(prediction) => writeln!(
                    output,
                    "F {} {} {} {} {} {} {} {}",
                    prediction.value.raw(),
                    prediction.cell_evidence_digest,
                    prediction.sensor_id.as_str(),
                    prediction.action_id.as_str(),
                    prediction.artifact_id.as_str(),
                    prediction.learned,
                    prediction.synthetic,
                    prediction.authority == AuthorityPosture::DENY_ALL
                )?,
                Err(TabularPayloadError::UnsupportedCell) => writeln!(output, "U")?,
                Err(error) => return Err(error.into()),
            }
        }
    }
    if !input.is_empty() {
        return Err("trailing original-oracle corpus bytes".into());
    }
    output.flush()?;
    Ok(())
}
