//! Independent group-sort and widened-arithmetic Engram sparse-selection reference.
use std::error::Error;
use std::io::Read;
use std::io::Write;
use std::io::{self};

fn word(frame: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(frame[offset..offset + 8].try_into().expect("complete word"))
}

fn select(frame: &[u8]) -> Vec<u64> {
    let count = usize::try_from(word(frame, 8)).expect("bounded node count");
    let per_population = usize::try_from(word(frame, 16)).expect("bounded population limit");
    let active_limit = usize::try_from(word(frame, 24)).expect("bounded active limit");
    let inhibition = i128::from(word(frame, 32));
    assert_eq!(word(frame, 0), 1);
    assert!(count <= 4096 && (1..=64).contains(&per_population));
    assert!((1..=448).contains(&active_limit) && (0..=(1_i128 << 32)).contains(&inhibition));
    assert_eq!(frame.len(), 40 + 16 * count);
    let rows = (0..count)
        .map(|ordinal| {
            let population = word(frame, 40 + 16 * ordinal);
            let value = i64::from_le_bytes(
                frame[48 + 16 * ordinal..56 + 16 * ordinal]
                    .try_into()
                    .expect("complete signed activation"),
            );
            assert!(population < 7);
            (population, value)
        })
        .collect::<Vec<_>>();
    let mut selected = Vec::new();
    for population in 0..7 {
        let mut group = rows
            .iter()
            .enumerate()
            .filter_map(|(ordinal, &(kind, value))| {
                (kind == population && value > 0).then_some((ordinal, value))
            })
            .collect::<Vec<_>>();
        group.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
        group.truncate(per_population);
        for (rank, (ordinal, value)) in group.into_iter().enumerate() {
            let activation = (i128::from(value)
                - inhibition * i128::try_from(rank).expect("bounded rank"))
            .clamp(0, 1_i128 << 32);
            selected.push((ordinal, u64::try_from(activation).expect("unit activation")));
        }
    }
    selected.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
    selected.truncate(active_limit);
    let mut output = vec![0; count];
    for (ordinal, value) in selected {
        output[ordinal] = value;
    }
    output
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut offset = 0;
    while offset < input.len() {
        assert!(input.len() - offset >= 40);
        let count = usize::try_from(word(&input[offset..], 8))?;
        assert!(count <= 4096);
        let end = offset + 40 + 16 * count;
        assert!(end <= input.len());
        let values = select(&input[offset..end]);
        output.write_all(&1_u64.to_le_bytes())?;
        output.write_all(&u64::try_from(count)?.to_le_bytes())?;
        for value in values {
            output.write_all(&value.to_le_bytes())?;
        }
        offset = end;
    }
    output.flush()?;
    Ok(())
}
