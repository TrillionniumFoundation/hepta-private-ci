// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Explicit, source-bound compatibility for the installed 61325 proof producer.
//!
//! Its closed worker ABI has no native-helper selection or attestation. This
//! branch is not the modern explicit-None attestation and never invents one.
//! The exact worker source aggregate includes hia_proof_contract.py; the fixed
//! producer and installation-manifest sources are retained as build fixtures.
//! Common typed report, catalogue, profile, request, subject and installation
//! checks still run. Only two identified old proof kinds are admitted here.

use super::*;

const LEGACY_CATALOG: &str = "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8";
const LEGACY_WORKER: &str = "7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642";
const LEGACY_BACKEND: &str = "929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe";
const LEGACY_VALIDATION: &str = "32cab06e6b8b75e9afb7aea35041e69c6ab002b8084930c8fa6477b07d1f7b32";
const LEGACY_TARGET: &str = "7713a9bb956eb35d0b6f0863918f63687b331f475fa4e2e0917d83f52e609538";
const LEGACY_BACKEND_PROFILE: &str =
    "8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum LegacyProofKind {
    CoreAdmission,
    NativeEncodingRederivation,
}

fn pinned_profile(profile: &HiaWorkerProfile) -> Result<()> {
    validate_legacy_61325_worker_fields(profile)?;
    if profile.catalog_sha256 != LEGACY_CATALOG
        || profile.worker_sha256 != LEGACY_WORKER
        || profile.backend_sha256 != LEGACY_BACKEND
    {
        bail!("legacy proof compatibility requires its exact installed producer closure");
    }
    Ok(())
}

fn proof_kind(arguments: &Value) -> Result<LegacyProofKind> {
    if !arguments["base_program"].is_null()
        || arguments["validation_profile"]
            != json!({"id":"hia-validation-v1","sha256":LEGACY_VALIDATION})
    {
        bail!("legacy proof compatibility requires its exact validation profile and no base");
    }
    if arguments["claims"] == json!(["core_admission"])
        && arguments["subject"] == json!({"kind":"core"})
    {
        return Ok(LegacyProofKind::CoreAdmission);
    }
    if arguments["claims"] == json!(["encoding_check"])
        && arguments["subject"]["kind"] == "native_artifact"
        && arguments["subject"]["backend_profile"]
            == json!({"id":"hia-backend-v1","sha256":LEGACY_BACKEND_PROFILE})
    {
        return Ok(LegacyProofKind::NativeEncodingRederivation);
    }
    bail!("legacy proof compatibility does not admit behavior, lowering or independent native refinement");
}

/// Refuse unqualified legacy proof requests before any worker owner is created.
/// This does not change admission for other tools or modern build contracts.
pub(super) fn validate_request_scope(
    tool: &str,
    arguments: &Value,
    profile: &HiaWorkerProfile,
) -> Result<()> {
    if hia_contract::LEGACY_61325_CONTRACT_SELECTED && tool == "hia_verify" {
        pinned_profile(profile)?;
        proof_kind(arguments)?;
    }
    Ok(())
}

/// The old producer emits exactly these nine envelope fields. In particular,
/// an explicit null helper field is not silently normalized into legacy absence.
pub(super) fn validate_envelope(profile: &HiaWorkerProfile, stdout: &[u8]) -> Result<()> {
    if !hia_contract::LEGACY_61325_CONTRACT_SELECTED {
        return Ok(());
    }
    pinned_profile(profile)?;
    let value = crate::mcp::rea_evidence::parse_unique_json(stdout)?;
    let fields = value
        .as_object()
        .context("legacy report must be an object")?;
    const REPORT_FIELDS: &[&str] = &[
        "schema",
        "tool",
        "request_sha256",
        "profile_sha256",
        "catalog_sha256",
        "worker_sha256",
        "backend_sha256",
        "complete",
        "response",
    ];
    if fields.len() != REPORT_FIELDS.len()
        || fields
            .keys()
            .any(|field| !REPORT_FIELDS.contains(&field.as_str()))
    {
        bail!("legacy report differs from its closed producer envelope");
    }
    Ok(())
}

fn validate_explicit_v1(checker: &Value, native_selection_sha256: &str) -> Result<()> {
    // Preserve the exact modern comparison, including the canonical digest of
    // an explicitly unselected helper. Missing/null/wrong digests still fail.
    if checker["native_selection_sha256"].as_str() != Some(native_selection_sha256) {
        bail!("HIA proof native selection differs from the admitted installation");
    }
    Ok(())
}

fn validate_pinned_legacy(
    profile: &HiaWorkerProfile,
    arguments: &Value,
    check: &Value,
) -> Result<()> {
    pinned_profile(profile)?;
    let kind = proof_kind(arguments)?;
    let checker = check["checker"]
        .as_object()
        .context("legacy proof checker must be an object")?;
    const CHECKER_FIELDS: &[&str] = &[
        "name",
        "method",
        "installation",
        "python",
        "auxiliary_checker_sha256",
        "solver",
    ];
    if checker.len() != CHECKER_FIELDS.len()
        || checker
            .keys()
            .any(|field| !CHECKER_FIELDS.contains(&field.as_str()))
    {
        // In particular, a native_selection field is not accepted, even null
        // or the modern None digest. This producer never emitted that field.
        bail!("legacy proof checker differs from its closed producer field set");
    }
    if check["subject"]["target_profile"] != json!({"id":"hia-target-v1","sha256":LEGACY_TARGET})
        || check["subject"]["candidate_core_sha256"] != arguments["candidate"]["sha256"]
        || !check["subject"]["base_core_sha256"].is_null()
        || !checker["auxiliary_checker_sha256"].is_null()
        || !checker["solver"].is_null()
        || checker["python"] != json!({"implementation":"CPython","version":"3.12.3"})
        || check["global_safety_proved"] != false
        || check["execution_authority_granted"] != false
    {
        bail!("legacy proof target, exact Core or authority scope differs");
    }
    let (claim, method, name, property, domain) = match kind {
        LegacyProofKind::CoreAdmission => (
            "core_admission", "core_admission", "hepta.hia_program.verify_program",
            "The installed whole-program verifier accepts these exact canonical Core bytes; this is an admission predicate, not a language soundness theorem.",
            "Exact canonical Core accepted by the installed whole-program checker; no behavioral or native claim",
        ),
        LegacyProofKind::NativeEncodingRederivation => (
            "encoding_check", "complete_native_rederivation",
            "hepta.hia_agent_service.HIAAgentService._compile",
            "The retained native bytes and object identity equal complete reemission and linkage by the same installed implementation with the checked symbol and ABI inventory.",
            "Exact actual artifact equals reverified Core/plan reemission and linkage by the same installed implementation, with checked closed symbol/ABI inventory; no independent semantic refinement claim",
        ),
    };
    let status_ok = match kind {
        LegacyProofKind::CoreAdmission => check["status"] == "proved",
        LegacyProofKind::NativeEncodingRederivation => {
            matches!(check["status"].as_str(), Some("proved" | "refuted"))
        }
    };
    if check["claim"] != claim
        || checker["method"] != method
        || checker["name"] != name
        || check["property"] != json!({"id":claim,"statement":property})
        || check["domain"] != domain
        || !status_ok
    {
        bail!("legacy proof changed its identified property, checker or conclusion type");
    }
    Ok(())
}

pub(super) fn validate_selection(
    profile: &HiaWorkerProfile,
    arguments: &Value,
    check: &Value,
    native_selection_sha256: &str,
) -> Result<()> {
    if hia_contract::LEGACY_61325_CONTRACT_SELECTED {
        validate_pinned_legacy(profile, arguments, check)
    } else {
        validate_explicit_v1(&check["checker"], native_selection_sha256)
    }
}

#[cfg(all(test, hia_legacy_61325_contract))]
#[path = "hia_legacy_proof_selection_v6_tests.rs"]
mod tests;
