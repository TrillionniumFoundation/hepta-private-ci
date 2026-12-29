//! Independent invocation per trace segment. The parent supplies the expected
//! prior bytes and checks the exact resumed state. Research format only.
use scalar_trace::{Rule, State, MAX_TAU};
use std::fs::{self, File};
use std::io::Write;
use std::path::Path;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [kind, source, target, start, end, sign] = &args[..] else {return Err("arguments".into())};
    let rule = Rule::try_from(kind.parse::<u8>()?)?;
    let lo = start.parse::<u64>()?;
    let hi = end.parse::<u64>()?;
    let sign = sign.parse::<i64>()?;
    if lo >= hi || hi > 11000 || !matches!(sign, -1 | 1) {return Err("range".into())}
    let mut s = if lo == 0 {
        if source != "-" {return Err("no source expected".into())}
        State::start(rule, MAX_TAU, 1, 0)?
    } else {
        let bytes = fs::read(source)?;
        let value = State::decode(&bytes)?;
        if bytes[5] != rule as u8 || bytes[6..14] != MAX_TAU.to_le_bytes() ||
            bytes[14..22] != (lo + 1).to_le_bytes() || bytes[22..30] != (lo + 1).to_le_bytes() {
            return Err("unexpected resume point".into());
        }
        value
    };
    let mut first = 0;
    for step in lo + 1..=hi {
        s = s.next(step + 1, step + 1, sign * (1 << 24))?;
        if first == 0 && s.shown()? != 0 {first = step;}
    }
    let path = Path::new(target);
    let mut out = File::create_new(path)?;
    out.write_all(&s.encode())?;
    out.sync_all()?;
    File::open(path.parent().ok_or("parent")?)?.sync_all()?;
    println!("{} {} {}", s.scaled(), s.shown()?, first);
    Ok(())
}
