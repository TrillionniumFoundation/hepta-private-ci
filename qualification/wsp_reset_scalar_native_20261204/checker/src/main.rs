// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Read-only qualification CLI. No model, effect, service or account access.

use anyhow::{bail, Result};
use std::io::{Read, Write};

mod rational;
mod schema;
mod source_identity;
mod verifier;

fn main() -> Result<()> {
	let arguments: Vec<String> = std::env::args().skip(1).collect();
	if arguments.as_slice() == ["--source-identity"] {
		println!("{}", source_identity::source_identity());
		return Ok(());
	}
	if !arguments.is_empty() {
		bail!("only --source-identity or a bounded JSON envelope on stdin is supported");
	}
	let mut input = String::new();
	std::io::stdin()
		.take((verifier::MAX_ENVELOPE_BYTES + 1) as u64)
		.read_to_string(&mut input)?;
	let output = verifier::verify_json(&input)?;
	std::io::stdout().write_all(output.as_bytes())?;
	std::io::stdout().write_all(b"\n")?;
	Ok(())
}
