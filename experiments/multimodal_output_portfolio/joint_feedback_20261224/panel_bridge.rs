//! Test-only ORIGIN output and numeric observer processes. Uses no production authority.
use crate::TestResult;
use codex_hepta_types::FixedQ32;
use std::path::PathBuf;
use std::process::Command;

fn root() -> TestResult<PathBuf> {
    let path = PathBuf::from(std::env::var_os("HEPTA_PANEL_TEST_ROOT").ok_or("panel root")?);
    if !path.is_absolute() || !path.is_dir() {
        return Err("bad panel root".into());
    }
    Ok(path)
}

fn invoke(script: &str, args: &[&str]) -> TestResult<String> {
    let dir = root()?;
    let result = Command::new("/usr/bin/python3")
        .args(["-I", "-B"])
        .arg(dir.parent().ok_or("root parent")?.join(script))
        .arg(&dir)
        .args(args)
        .output()?;
    if !result.status.success() {
        eprintln!("{}", String::from_utf8_lossy(&result.stderr));
        return Err("numeric client failed".into());
    }
    Ok(String::from_utf8(result.stdout)?.trim().to_owned())
}

pub(crate) fn forecast(name: &str, action: &str, phase: &str) -> TestResult<String> {
    let response = invoke("owner_predict.py", &[name, action, phase])?;
    if response.len() != 64 || !response.bytes().all(|x| x.is_ascii_hexdigit()) {
        return Err("invalid panel commitment".into());
    }
    Ok(response)
}

pub(crate) fn evaluate(name: &str, action: &str, hash: &str, phase: &str) -> TestResult<FixedQ32> {
    let raw: i64 = invoke("owner_evaluate.py", &[name, action, hash, phase])?.parse()?;
    if !(0..=FixedQ32::ONE.raw()).contains(&raw) {
        return Err("invalid panel value".into());
    }
    Ok(FixedQ32::from_raw(raw))
}

pub(crate) fn save(label: &str, bytes: &[u8]) -> TestResult<()> {
    use std::io::Write;
    let mut file = std::fs::File::create_new(root()?.join(label))?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

pub(crate) fn event(name: &str, action: &str, score: FixedQ32) -> TestResult<()> {
    save(&format!("{name}.event"), &serde_json::to_vec(&(action, score.raw()))?)
}

pub(crate) fn cold(name: &str, action: &str) -> TestResult<()> {
    let hash = forecast(name, action, "cold")?;
    let actual = evaluate(name, action, &hash, "cold")?;
    let bytes = std::fs::read(root()?.join(format!("{name}.event")))?;
    assert_eq!(bytes, serde_json::to_vec(&(action, actual.raw()))?);
    Ok(())
}

pub(crate) fn means(
    captures: &[crate::Capture],
    read: FixedQ32,
    abstain: FixedQ32,
) -> TestResult<()> {
    let tasks = ["capture-first", "a-abstain", "b-proposal", "b-parent", "c-next-use"];
    assert!(matches!(captures.len(), 2 | 5));
    let mut sums = [0_i64; 2];
    let mut counts = [0_i64; 2];
    for (ack, task) in captures.iter().zip(tasks) {
        let bytes = std::fs::read(root()?.join(format!("{task}.event")))?;
        let (action, value): (String, i64) = serde_json::from_slice(&bytes)?;
        assert_eq!(ack.intent.outcome.value.ok_or("no value")?.raw(), value);
        let ix = match action.as_str() {
            "read" => 0,
            "abstain" => 1,
            _ => return Err("unknown action".into()),
        };
        counts[ix] += 1;
        sums[ix] += value;
    }
    for (i, actual) in [read, abstain].into_iter().enumerate() {
        let d = counts[i];
        assert!(d > 0);
        let q = sums[i] / d;
        let r = 2 * (sums[i] % d);
        assert_eq!(actual.raw(), q + i64::from(r > d || (r == d && q % 2 == 1)));
    }
    Ok(())
}

pub(crate) fn learned(n: usize, read: FixedQ32, abstain: FixedQ32) -> TestResult<()> {
    let key = format!("fit{n}.json");
    let bytes = serde_json::to_vec(&(read.raw(), abstain.raw()))?;
    let dest = root()?.join(&key);
    if dest.exists() {
        assert_eq!(std::fs::read(dest)?, bytes);
        return Ok(());
    }
    save(&key, &bytes)
}
