// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Named exact compiled inputs; this is not authentication of an arbitrary executable.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
const SOURCES: &[(&str, &[u8])] = &[
    ("src/mcp/weight_semantic/policy_physics.rs",
     include_bytes!("../../../../src/mcp/weight_semantic/policy_physics.rs")),
    ("qualification/fit53-fixed-reference-20261204/reader/physics_menu.json",
     include_bytes!("../physics_menu.json")),
    (
        "src/mcp/weight_semantic/lib.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/lib.rs"),
    ),
    (
        "src/mcp/weight_semantic/b49.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/b49.rs"),
    ),
    (
        "src/mcp/weight_semantic/confidence_gauge.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/confidence_gauge.rs"),
    ),
    (
        "src/mcp/weight_semantic/policy.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/policy.rs"),
    ),
    (
        "src/mcp/weight_semantic/policy_interval.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/policy_interval.rs"),
    ),
    (
        "src/mcp/weight_semantic/policy_normalized.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/policy_normalized.rs"),
    ),
    (
        "src/mcp/weight_semantic/policy_reference.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/policy_reference.rs"),
    ),
    (
        "src/mcp/weight_semantic/policy_reference_replay.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/policy_reference_replay.rs"),
    ),
    (
        "src/mcp/weight_semantic/terminal_permutation.rs",
        include_bytes!("../../../../src/mcp/weight_semantic/terminal_permutation.rs"),
    ),
    (
        "src/mcp/weight_semantic/target_contract.json",
        include_bytes!("../../../../src/mcp/weight_semantic/target_contract.json"),
    ),
    (
        "qualification/fit53-fixed-reference-20261204/reader/src/main.rs",
        include_bytes!("main.rs"),
    ),
    (
        "qualification/fit53-fixed-reference-20261204/reader/src/source_identity.rs",
        include_bytes!("source_identity.rs"),
    ),
    (
        "qualification/fit53-fixed-reference-20261204/reader/Cargo.toml",
        include_bytes!("../Cargo.toml"),
    ),
    (
        "qualification/fit53-fixed-reference-20261204/reader/Cargo.lock",
        include_bytes!("../Cargo.lock"),
    ),
];
pub fn identity() -> Value {
    let mut hash = Sha256::new();
    hash.update(b"hepta.fit53-physics-factorial-reader-source.v1\0");
    let mut files = Vec::new();
    for (path, bytes) in SOURCES {
        hash.update((path.len() as u64).to_le_bytes());
        hash.update(path.as_bytes());
        hash.update((bytes.len() as u64).to_le_bytes());
        hash.update(bytes);
        files.push(json!({"path":path,"bytes":bytes.len(),"sha256":super::sha(bytes)}));
    }
    let digest: String = hash.finalize().iter().map(|b| format!("{b:02x}")).collect();
    json!({"schema":"hepta.named-compiled-source.v1","implementation_sha256":digest,"files":files})
}
