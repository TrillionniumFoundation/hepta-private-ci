//! One bounded request against the actual immutable Q24 Cell head operator.
//! Supplied features are explicit; this executable does not claim learned encoding.

use std::error::Error;
use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::path::Path;

#[path = "support/head_snapshot.rs"]
mod head_snapshot;

const MAX_REQUEST_BYTES: u64 = 16 * 1024 * 1024;

fn main() -> Result<(), Box<dyn Error>> {
    let arguments: Vec<String> = std::env::args().collect();
    let [_, request_path] = arguments.as_slice() else {
        return Err("usage: head_snapshot_eval REQUEST_JSON".into());
    };
    let file = File::open(Path::new(request_path))?;
    if !file.metadata()?.is_file() {
        return Err("regular request file required".into());
    }
    let mut raw = Vec::new();
    file.take(MAX_REQUEST_BYTES + 1).read_to_end(&mut raw)?;
    if raw.is_empty() || raw.len() as u64 > MAX_REQUEST_BYTES {
        return Err("bounded nonempty snapshot request required".into());
    }
    let result = head_snapshot::evaluate(&raw)?;
    let mut output = std::io::stdout().lock();
    serde_json::to_writer(&mut output, &result)?;
    output.write_all(b"\n")?;
    Ok(())
}
