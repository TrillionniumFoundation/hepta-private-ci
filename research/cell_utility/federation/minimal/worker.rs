//! Exactly one already-authorized batch of binary retail observations.
//! Source identity, task membership and current-state checks stay at the owner.
use std::error::Error;
use std::ffi::OsStr;
use std::io::Read;
use std::io::Write;

const GRAM: usize = 65 * 66 / 2;
const WIDTH: usize = GRAM + 65 * 8;
const LIMIT: usize = 32767 * 9;

fn startup() -> Result<(), Box<dyn Error>> {
    let root = std::fs::read_dir("/")?
        .map(|item| item.map(|e| e.file_name()))
        .collect::<Result<Vec<_>, _>>()?;
    let args: Vec<_> = std::env::args_os().collect();
    let env: Vec<_> = std::env::vars_os().collect();
    if root != [OsStr::new("worker")]
        || args != [OsStr::new("/worker")]
        || env != [(OsStr::new("PWD").to_owned(), OsStr::new("/").to_owned())]
        || std::env::current_dir()? != std::path::Path::new("/")
        || std::fs::metadata("/workspace").is_ok()
        || std::fs::metadata("/proc").is_ok()
    {
        return Err("unexpected worker scope".into());
    }
    Ok(())
}

fn accumulate(data: &[u8]) -> Result<Vec<u8>, Box<dyn Error>> {
    if data.is_empty() || data.len() > LIMIT || !data.len().is_multiple_of(9) {
        return Err("batch length".into());
    }
    let mut blocks = vec![0_u16; 3 * WIDTH];
    let mut prior: &[u8] = &[];
    for row in data.chunks_exact(9) {
        let bits = u64::from_le_bytes(row[..8].try_into()?);
        let stage = usize::from(row[8] >> 3);
        let target = usize::from(row[8] & 7);
        if row < prior
            || !matches!((stage, target), (0, 0 | 1) | (1, 2) | (2, 5..=7))
            || (bits >> 2) & 7 != 1 << stage
            || bits >> 61 != 0
        {
            return Err("observation schema".into());
        }
        prior = row;
        let block = &mut blocks[stage * WIDTH..(stage + 1) * WIDTH];
        let mut index = 0;
        let bit = |i| i == 64 || (bits >> i) & 1_u64 != 0;
        for i in 0..65 {
            if bit(i) {
                block[GRAM + 8 * i + target] += 1;
                for j in i..65 {
                    block[index + j - i] += u16::from(bit(j));
                }
            }
            index += 65 - i;
        }
    }
    Ok(blocks.into_iter().flat_map(u16::to_le_bytes).collect())
}

fn main() -> Result<(), Box<dyn Error>> {
    startup()?;
    let mut out = std::io::stdout().lock();
    out.write_all(b"HFW1")?;
    out.flush()?;
    let mut input = Vec::new();
    std::io::stdin()
        .take((LIMIT + 1) as u64)
        .read_to_end(&mut input)?;
    out.write_all(&accumulate(&input)?)?;
    Ok(())
}
