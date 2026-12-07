// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
use anyhow::{ensure, Result};
use serde::Deserialize;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::io::{Read, Write};
use std::time::{Duration, Instant};

#[path = "core/lib.rs"]
mod core;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct World {
    public_json: String,
    expected_public_sha256: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    original_json: String,
    expected_original_sha256: String,
    candidate_json: String,
    expected_candidate_sha256: String,
    worlds: Vec<World>,
}

fn sha(b: &[u8]) -> String {
    Sha256::digest(b).iter().map(|v| format!("{v:02x}")).collect()
}

fn main() -> Result<()> {
    let start = Instant::now();
    let mut bytes = Vec::new();
    std::io::stdin().lock().take(3 * 1024 * 1024 + 1).read_to_end(&mut bytes)?;
    ensure!(bytes.len() <= 3 * 1024 * 1024, "reader request size");
    let request: Request = serde_json::from_slice(&bytes)?;
    ensure!(request.original_json.len() <= 1024 * 1024 && request.candidate_json.len() <= 1024 * 1024,
        "reader checkpoint size");
    ensure!(sha(request.original_json.as_bytes()) == request.expected_original_sha256
        && sha(request.candidate_json.as_bytes()) == request.expected_candidate_sha256, "checkpoint identities");
    ensure!(request.worlds.len() == 2, "fixed two-world reader");
    let program = core::policy::admit(serde_json::from_str(&request.original_json)?,
        serde_json::from_str(&request.candidate_json)?)?;
    let deadline = start + Duration::from_secs(30);
    let mut worlds = Vec::new();
    let all: Vec<_> = request.worlds.iter().map(|w|
        (w.public_json.clone(), w.expected_public_sha256.clone())).collect();
    for world in &request.worlds {
        let rows = core::policy::qualification_network_rows(&program, &world.public_json,
            &world.expected_public_sha256, deadline)?;
        let one = vec![(world.public_json.clone(), world.expected_public_sha256.clone())];
        let quality = core::policy::compare_normalized(&program, &one, 0., 0., deadline)?;
        worlds.push(json!({"public_sha256":world.expected_public_sha256,"rows":rows,"quality":quality}));
    }
    let cohort = core::policy::compare_normalized(&program, &all, 0., 0., deadline)?;
    let source: Value = serde_json::from_str(include_str!("SOURCE_IDENTITY.json"))?;
    let result = json!({"schema":"hepta.fit53-b49-native-network-reader.v1",
        "source_identity":source,"request_sha256":sha(&bytes),
        "original_sha256":request.expected_original_sha256,"candidate_sha256":request.expected_candidate_sha256,
        "external_hidden_scores_or_graphs_accepted":false,"worlds":worlds,
        "cohort_quality":cohort,"wall_seconds":start.elapsed().as_secs_f64()});
    serde_json::to_writer(std::io::stdout().lock(), &result)?;
    std::io::stdout().write_all(b"\n")?;
    Ok(())
}
