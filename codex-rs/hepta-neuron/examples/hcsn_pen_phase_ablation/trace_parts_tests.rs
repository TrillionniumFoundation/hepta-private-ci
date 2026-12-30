use super::*;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::fs;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

struct TestDirectory(PathBuf);

impl TestDirectory {
    fn new() -> Result<Self, Box<dyn Error>> {
        static COUNTER: AtomicU64 = AtomicU64::new(0);
        let serial = COUNTER.fetch_add(1, Ordering::Relaxed);
        let nanos = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let pid = std::process::id();
        let path = std::env::temp_dir().join(format!("hepta-pen-traces-{pid}-{nanos}-{serial}"));
        fs::create_dir(&path)?;
        Ok(Self(path))
    }
}

impl Drop for TestDirectory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn row_trace(index: usize) -> Vec<[f32; 7]> {
    (0..192)
        .map(|entry| {
            std::array::from_fn(|field| {
                // Raw storage tests include signed zero and NaN payloads.
                let special = [
                    0,
                    0x8000_0000,
                    0x3f80_0000,
                    0x7f80_0000,
                    0x7fc0_0001,
                    1,
                    0xff80_0000,
                ];
                let bits =
                    special[field] ^ (index as u32).wrapping_mul(0x0001_0001) ^ (entry as u32);
                f32::from_bits(bits)
            })
        })
        .collect()
}

fn round_trip(row_count: usize) -> Result<(), Box<dyn Error>> {
    let directory = TestDirectory::new()?;
    let mut writer = TracePartsWriter::new(&directory.0, row_count)?;
    let mut expected = Vec::new();
    for index in 0..row_count {
        let trace = row_trace(index);
        expected.extend_from_slice(&(index as u32).to_le_bytes());
        for entry in &trace {
            for value in entry {
                expected.extend_from_slice(&value.to_bits().to_le_bytes());
            }
        }
        writer.write_row(index, &trace)?;
    }
    let parts = writer.finish()?;
    let mut reconstructed = Vec::new();
    let mut first_row = 0;
    for (part_index, part) in parts.iter().enumerate() {
        let count = (row_count - first_row).min(512);
        let expected_metadata = TracePart {
            filename: format!("TRACES.part{part_index:03}.bin"),
            first_row: first_row as u32,
            rows: count as u32,
            bytes: 12 + count as u64 * 5380,
            format: "HCPABT01",
        };
        assert_eq!(part, &expected_metadata);
        let bytes = fs::read(directory.0.join(&part.filename))?;
        let mut header = b"HCPABT01".to_vec();
        header.extend_from_slice(&(count as u32).to_le_bytes());
        assert_eq!(&bytes[..12], header.as_slice());
        assert_eq!(bytes.len() as u64, part.bytes);
        assert!(bytes.len() < 4 * 1024 * 1024);
        for (offset, record) in bytes[12..].chunks_exact(5380).enumerate() {
            assert_eq!(
                u32::from_le_bytes(record[..4].try_into()?),
                (first_row + offset) as u32
            );
        }
        reconstructed.extend_from_slice(&bytes[12..]);
        first_row += count;
    }
    assert_eq!(first_row, row_count);
    assert_eq!(reconstructed, expected);
    assert_eq!(fs::read_dir(&directory.0)?.count(), parts.len());
    println!(
        "TRACE_PARTS_BOUNDARY rows={row_count} parts={} raw_record_bytes={} reconstructed_exact=true metadata_exact=true",
        parts.len(),
        reconstructed.len()
    );
    Ok(())
}

#[test]
fn zero_rows_create_no_trace_files() -> Result<(), Box<dyn Error>> {
    round_trip(/*row_count*/ 0)
}

#[test]
fn one_row_preserves_exact_record_and_header() -> Result<(), Box<dyn Error>> {
    round_trip(/*row_count*/ 1)
}

#[test]
fn exact_512_boundary_uses_one_part() -> Result<(), Box<dyn Error>> {
    round_trip(/*row_count*/ 512)
}

#[test]
fn row_513_starts_second_part_with_global_index() -> Result<(), Box<dyn Error>> {
    round_trip(/*row_count*/ 513)
}

#[test]
fn full_3498_synthetic_records_reconstruct_in_seven_parts() -> Result<(), Box<dyn Error>> {
    round_trip(/*row_count*/ 3498)
}

#[test]
fn invalid_order_shape_and_overrun_do_not_publish_extra_records() -> Result<(), Box<dyn Error>> {
    let directory = TestDirectory::new()?;
    let mut writer = TracePartsWriter::new(&directory.0, /*expected_rows*/ 1)?;
    let trace = row_trace(/*index*/ 0);
    assert!(writer.write_row(/*index*/ 1, &trace).is_err());
    assert!(writer.write_row(/*index*/ 0, &trace[..191]).is_err());
    assert_eq!(fs::read_dir(&directory.0)?.count(), 0);
    writer.write_row(/*index*/ 0, &trace)?;
    assert!(writer.write_row(/*index*/ 0, &trace).is_err());
    assert!(writer.write_row(/*index*/ 1, &trace).is_err());
    assert_eq!(writer.finish()?.len(), 1);
    Ok(())
}

#[test]
fn incomplete_stream_cannot_return_completed_metadata() -> Result<(), Box<dyn Error>> {
    let directory = TestDirectory::new()?;
    let mut writer = TracePartsWriter::new(&directory.0, /*expected_rows*/ 513)?;
    writer.write_row(/*index*/ 0, &row_trace(/*index*/ 0))?;
    assert!(writer.finish().is_err());
    Ok(())
}

#[test]
fn existing_part_is_not_overwritten_and_io_failure_is_terminal() -> Result<(), Box<dyn Error>> {
    let directory = TestDirectory::new()?;
    let path = directory.0.join("TRACES.part000.bin");
    fs::write(&path, b"retained bytes")?;
    let mut writer = TracePartsWriter::new(&directory.0, /*expected_rows*/ 1)?;
    let trace = row_trace(/*index*/ 0);
    assert!(writer.write_row(/*index*/ 0, &trace).is_err());
    assert_eq!(fs::read(&path)?, b"retained bytes");
    fs::remove_file(&path)?;
    assert!(writer.write_row(/*index*/ 0, &trace).is_err());
    assert!(writer.finish().is_err());
    assert!(!path.exists());
    Ok(())
}
