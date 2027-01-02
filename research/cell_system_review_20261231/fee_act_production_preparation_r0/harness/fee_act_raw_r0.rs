//! Qualification-only raw static-ABI caller. No safe Rust alias is constructed.
//! Every live allocation is captured before comparison; this is not a product API.
use std::fs::{self, File, OpenOptions};
use std::io::{self, Read, Write};
use std::path::Path;
use std::time::Instant;

unsafe extern "C" {
    fn codex_hia_fee_aware_act(
        source: *const u8, source_len: u64, output: *mut u8, output_len: u64,
        workspace: *mut u8, workspace_len: u64,
    ) -> u64;
}

fn require(ok: bool, text: &str) -> io::Result<()> {
    if ok { Ok(()) } else { Err(io::Error::other(text)) }
}
fn u32_at(raw: &[u8], at: &mut usize) -> io::Result<u32> {
    let end = at.checked_add(4).ok_or_else(|| io::Error::other("offset"))?;
    let value = raw.get(*at..end).ok_or_else(|| io::Error::other("short u32"))?;
    *at = end; Ok(u32::from_le_bytes(value.try_into().unwrap()))
}
fn u64_at(raw: &[u8], at: &mut usize) -> io::Result<u64> {
    let end = at.checked_add(8).ok_or_else(|| io::Error::other("offset"))?;
    let value = raw.get(*at..end).ok_or_else(|| io::Error::other("short u64"))?;
    *at = end; Ok(u64::from_le_bytes(value.try_into().unwrap()))
}
fn bytes_at(raw: &[u8], at: &mut usize, count: usize) -> io::Result<Vec<u8>> {
    let end = at.checked_add(count).ok_or_else(|| io::Error::other("offset"))?;
    let value = raw.get(*at..end).ok_or_else(|| io::Error::other("short bytes"))?;
    *at = end; Ok(value.to_vec())
}
fn append(file: &mut File, raw: &[u8]) -> io::Result<()> {
    file.write_all(&(raw.len() as u64).to_le_bytes())?;
    file.write_all(raw)?; file.flush()?; file.sync_all()
}
fn create(path: &Path) -> io::Result<File> {
    OpenOptions::new().write(true).create_new(true).open(path)
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().collect();
    require(args.len() == 3, "panel and new output directory")?;
    let panel_path = Path::new(&args[1]); let out = Path::new(&args[2]);
    require(fs::symlink_metadata(panel_path)?.file_type().is_file(), "ordinary panel")?;
    require(fs::metadata(panel_path)?.len() <= 16 * 1024 * 1024, "panel capacity")?;
    let mut panel = Vec::new(); File::open(panel_path)?.read_to_end(&mut panel)?;
    require(panel.get(..8) == Some(b"FACTPNL1"), "panel magic")?;
    let mut pos = 8;
    require(u32_at(&panel, &mut pos)? == 1 && u32_at(&panel, &mut pos)? == 8633,
        "fixed panel version/count")?;
    fs::create_dir(out)?;
    let mut intents = create(&out.join("INTENTS.bin"))?;
    let mut returns = create(&out.join("RETURNS.bin"))?;
    let mut counts = [0_u64; 7];
    let mut elapsed = 0_u128;
    for ordinal in 0..8633_u32 {
        let record_len = usize::try_from(u64_at(&panel, &mut pos)?)?;
        require(record_len <= 2 * 1024 * 1024 + 2048, "one complete panel record")?;
        let record = bytes_at(&panel, &mut pos, record_len)?;
        let mut at = 0;
        require(u32_at(&record, &mut at)? == ordinal, "unique ordinal")?;
        let allocations = usize::try_from(u32_at(&record, &mut at)?)?;
        require((2..=3).contains(&allocations), "owned allocation count")?;
        let expected_code = u64_at(&record, &mut at)?;
        let mut ranges = Vec::new();
        for _ in 0..3 {
            ranges.push((usize::try_from(u32_at(&record, &mut at)?)?,
                usize::try_from(u32_at(&record, &mut at)?)?, u64_at(&record, &mut at)?));
        }
        let mut owned = Vec::new(); let mut expected = Vec::new();
        for _ in 0..allocations {
            let n = usize::try_from(u64_at(&record, &mut at)?)?;
            require((65..=1048641).contains(&n), "real allocation including redzones")?;
            owned.push(bytes_at(&record, &mut at, n)?);
            expected.push(bytes_at(&record, &mut at, n)?);
        }
        require(at == record.len(), "exact record EOF")?;
        for (allocation, offset, length) in &ranges {
            let n = owned.get(*allocation).ok_or_else(|| io::Error::other("allocation index"))?.len();
            let length = usize::try_from(*length)?;
            require(*offset <= n && length <= n - *offset, "complete live foreign range")?;
        }
        // Raw pointers are derived separately; no overlapping Rust references
        // exist during the one intentional source/output alias ABI refusal.
        let pointers: Vec<_> = ranges.iter().map(|(a, o, _)|
            unsafe { owned[*a].as_mut_ptr().add(*o) }).collect();
        let mut actual_intent = Vec::new();
        actual_intent.extend_from_slice(&ordinal.to_le_bytes());
        actual_intent.extend_from_slice(&(allocations as u32).to_le_bytes());
        actual_intent.extend_from_slice(&expected_code.to_le_bytes());
        for (a, o, n) in &ranges {
            actual_intent.extend_from_slice(&(*a as u32).to_le_bytes());
            actual_intent.extend_from_slice(&(*o as u32).to_le_bytes());
            actual_intent.extend_from_slice(&n.to_le_bytes());
        }
        for (actual, expected) in owned.iter().zip(&expected) {
            actual_intent.extend_from_slice(&(actual.len() as u64).to_le_bytes());
            actual_intent.extend_from_slice(actual);
            actual_intent.extend_from_slice(expected);
        }
        require(actual_intent == record, "actual owned bytes before invocation")?;
        append(&mut intents, &actual_intent)?;
        counts[0] += 1;
        let started = Instant::now();
        let code = unsafe { codex_hia_fee_aware_act(
            pointers[0], ranges[0].2, pointers[1], ranges[1].2,
            pointers[2], ranges[2].2,
        ) };
        let ns = started.elapsed().as_nanos(); elapsed += ns; counts[1] += 1;
        let mut returned = Vec::new();
        returned.extend_from_slice(&ordinal.to_le_bytes());
        returned.extend_from_slice(&(allocations as u32).to_le_bytes());
        returned.extend_from_slice(&code.to_le_bytes());
        returned.extend_from_slice(&ns.to_le_bytes());
        for bytes in &owned {
            returned.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
            returned.extend_from_slice(bytes);
        }
        append(&mut returns, &returned)?; // Complete return before any equality check.
        counts[match code { 96 => 2, 0xffff_ffff => 3, 0x1_0000_0000 => 4,
            0x4_0000_0000 => 5, _ => 6 }] += 1;
        require(code == expected_code, "original expected packed return")?;
        require(owned == expected, "all live bytes and redzones")?;
    }
    require(pos == panel.len(), "no appended panel bytes")?;
    require(counts == [8633, 8633, 8591, 39, 2, 1, 0], "complete fixed raw counts")?;
    let text = format!(concat!("{{\"schema\":\"fee-act.production.raw-result.r0\",",
        "\"entered\":{},\"returned\":{},\"success\":{},\"core_refusal\":{},",
        "\"abi_extent\":{},\"abi_alias\":{},\"unexpected\":{},",
        "\"native_elapsed_ns_sum\":{},\"source_sha256\":\"{}\",",
        "\"archive_sha256\":\"{}\",\"retries\":0,\"warmups\":0}}\n"),
        counts[0], counts[1], counts[2], counts[3], counts[4], counts[5], counts[6], elapsed,
        codex_utils_hia_native::FEE_AWARE_ACT_SOURCE_SHA256,
        codex_utils_hia_native::FEE_AWARE_ACT_ARCHIVE_SHA256);
    let mut result = create(&out.join("RESULT.json"))?;
    result.write_all(text.as_bytes())?; result.sync_all()?;
    File::open(out)?.sync_all()?;
    print!("{text}"); Ok(())
}
