// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Byte identities for the bounded checker and its supplied frozen inputs.

use serde_json::{json, Value};
use sha2::{Digest, Sha256};

pub(crate) fn hash(bytes: &[u8]) -> String {
	Sha256::digest(bytes)
		.iter()
		.map(|x| format!("{x:02x}"))
		.collect()
}

pub(crate) fn valid_digest(text: &str) -> bool {
	text.len() == 64
		&& text
			.bytes()
			.all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

pub(crate) fn source_identity() -> Value {
	let files: [(&str, &[u8]); 9] = [
		("Cargo.toml", include_bytes!("../Cargo.toml")),
		("Cargo.lock", include_bytes!("../Cargo.lock")),
		("rustfmt.toml", include_bytes!("../rustfmt.toml")),
		("src/main.rs", include_bytes!("main.rs")),
		("src/rational.rs", include_bytes!("rational.rs")),
		("src/schema.rs", include_bytes!("schema.rs")),
		("src/verifier.rs", include_bytes!("verifier.rs")),
		(
			"src/source_identity.rs",
			include_bytes!("source_identity.rs"),
		),
		("src/contract.json", include_bytes!("contract.json")),
	];
	let mut digest = Sha256::new();
	digest.update(b"hepta-reset-checker-named-source-v1\0");
	let mut manifest = Vec::new();
	for (name, bytes) in files {
		digest.update(name.as_bytes());
		digest.update([0]);
		digest.update((bytes.len() as u64).to_be_bytes());
		digest.update(bytes);
		manifest.push(json!({"path": name, "bytes": bytes.len(), "sha256": hash(bytes)}));
	}
	let source_hash: String = digest
		.finalize()
		.iter()
		.map(|x| format!("{x:02x}"))
		.collect();
	json!({"checker_source_sha256": source_hash, "files": manifest})
}
