//! Actual sealed registry verification, without a model-quality PASS fixture.

use super::*;
use pretty_assertions::assert_eq;
use std::path::PathBuf;

#[test]
#[ignore = "requires the original sealed operator reports, not simulated model output"]
fn original_registered_workload_membership_recomputes_and_refuses_substitution()
-> SemanticPredictionResultV1<()> {
    let root = PathBuf::from(std::env::var("HEPTA_BOUNDED_EXECUTION_ORIGINALS")?);
    let workload = std::fs::read(root.join("WORKLOAD.json"))?;
    let report = std::fs::read(root.join("MEMBERSHIP.json"))?;
    let manifest_bytes = std::fs::read(root.join("SOURCE_MANIFEST.json"))?;
    let workload_digest =
        require_digest("ff816905f0278303353738538fb583e0269ae8f65aba1940daf4117559e75959")?;
    assert_eq!(Digest32::of_bytes(&workload), workload_digest);
    assert_eq!(
        Digest32::of_bytes(&report),
        require_digest("1c1e5cb0c42270b96debd41a8afc3c86956428f5cbacf2cfa5a91930578e952b")?
    );
    assert_eq!(
        Digest32::of_bytes(&manifest_bytes),
        require_digest("8f64ed8993b6dac7537fa9556afa3ac1502b70b9bca8a3e5807ea5b8fa86466a")?
    );
    let manifest = serde_json::from_slice(&manifest_bytes)?;
    let tasks = require_membership(&workload, &report, workload_digest, &manifest)?;
    assert_eq!(tasks.len(), 6);
    let mut changed: serde_json::Value = serde_json::from_slice(&report)?;
    changed["records"][0]["observed_member"] = serde_json::json!(false);
    assert!(
        require_membership(
            &workload,
            &serde_json::to_vec(&changed)?,
            workload_digest,
            &manifest
        )
        .is_err()
    );
    changed = serde_json::from_slice(&report)?;
    changed["semantic_ood"]["measured_false_acceptance_ppm"] = serde_json::json!(0);
    assert!(
        require_membership(
            &workload,
            &serde_json::to_vec(&changed)?,
            workload_digest,
            &manifest
        )
        .is_err()
    );
    let mut substituted: serde_json::Value = serde_json::from_slice(&workload)?;
    substituted["episodes"][0]["public_request"]["candidates"][0]["view"]["source"] =
        serde_json::json!("def solve(x): return 0");
    assert!(
        require_membership(
            &serde_json::to_vec(&substituted)?,
            &report,
            workload_digest,
            &manifest
        )
        .is_err()
    );
    Ok(())
}
