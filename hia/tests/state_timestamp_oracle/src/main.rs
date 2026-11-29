// Build the exact original libraries consumed by the separate caller replay.
// The complete production functions and corpus are linked into that replay.
fn main() -> anyhow::Result<()> {
    let epoch = chrono::DateTime::<chrono::Utc>::from_timestamp(/*secs*/ 0, /*nsecs*/ 0)
        .ok_or_else(|| anyhow::anyhow!("original epoch is not representable"))?;
    println!("{} {}", epoch.timestamp(), epoch.timestamp_subsec_nanos());
    Ok(())
}
