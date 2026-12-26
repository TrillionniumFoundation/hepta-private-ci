//! Capture-only V3 history through the unchanged public File owners.
//! All authorities and signing keys here are authored test fixtures. No captured
//! record exists until this test actually succeeds on the original V3 source.

use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::path::Path;

fn export_witness(path: &Path, witness: &Witness) -> TestResult {
    let anchors = witness
        .anchors
        .lock()
        .map_err(|_| std::io::Error::other("capture witness lock"))?;
    let mut bytes = b"HPTWIT01".to_vec();
    bytes.extend_from_slice(&u32::try_from(anchors.len())?.to_le_bytes());
    for (binding, anchor) in anchors.iter() {
        bytes.extend_from_slice(binding.as_array());
        bytes.extend_from_slice(&anchor.sequence.to_le_bytes());
        bytes.extend_from_slice(anchor.head.as_array());
    }
    bytes.extend_from_slice(&witness.anchor_reads.load(Ordering::SeqCst).to_le_bytes());
    bytes.extend_from_slice(
        &witness
            .anchor_cas_calls
            .load(Ordering::SeqCst)
            .to_le_bytes(),
    );
    bytes.push(u8::from(witness.reject_finish_once.load(Ordering::SeqCst)));
    bytes.extend_from_slice(
        &witness
            .commit_then_error_on
            .load(Ordering::SeqCst)
            .to_le_bytes(),
    );
    fs::write(path, bytes)?;
    Ok(())
}

fn export_holdout(path: &Path, anchor: FinalHoldoutCasAnchorV1) -> TestResult {
    let mut bytes = b"HEPTHA01".to_vec();
    bytes.extend_from_slice(&anchor.fence_generation.to_le_bytes());
    bytes.extend_from_slice(&anchor.record_count.to_le_bytes());
    bytes.extend_from_slice(anchor.state_digest.as_array());
    fs::write(path, bytes)?;
    Ok(())
}

fn export_case(destination: &Path, case: &Case, anchor: FinalHoldoutCasAnchorV1) -> TestResult {
    fs::create_dir(destination)?;
    fs::create_dir(destination.join("files"))?;
    for entry in fs::read_dir(&case.files.0)? {
        let entry = entry?;
        assert!(entry.file_type()?.is_file());
        fs::write(
            destination.join("files").join(entry.file_name()),
            fs::read(entry.path())?,
        )?;
    }
    export_witness(&destination.join("evaluation-authority.bin"), &case.witness)?;
    export_holdout(&destination.join("holdout-anchor.bin"), anchor)?;
    fs::write(destination.join("fixture.txt"),
        b"original Case::new from exact 4652aa8f8c51fe6cfb5ae9cc9b54db7646c2117e; unmodified plans/policies/rows except explicit no-result training.clear\n")?;
    Ok(())
}

fn capture_e2(destination: &Path) -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("family-v3-e2")?;
    let mut retained = case.create(&runner, "inputs")?;
    let result = case.start(&mut runner, &mut retained)?;
    assert_eq!(
        result.receipt().numeric_profile()?,
        TemporalNumericProfile::StrictSupportV3
    );
    assert_eq!(case.fixture.provider.release_count, 1);
    assert_eq!(retained.recorded_compute_attempts(), 1);
    let encoded = case.result_bytes(result.receipt())?;
    let metadata = format!(
        "attempt_id={}\ncompute_ns={}\nraw_inputs_digest={:?}\n",
        result.attempt_id(),
        result.compute_ns(),
        result.raw_inputs_digest()
    );
    let anchor = runner.holdout_anchor();
    drop(retained);
    drop(runner);
    export_case(destination, &case, anchor)?;
    fs::write(destination.join("result.bin"), encoded)?;
    fs::write(destination.join("result-metadata.txt"), metadata)?;
    Ok(())
}

fn capture_e3_and_e4(destination: &Path) -> TestResult {
    let mut case = Case::new()?;
    let mut runner = case.runner("family-v3-e3-e4")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let temporal = case.start_v2(&mut runner, &mut evaluation)?;
    assert_eq!(
        temporal.receipt().numeric_profile()?,
        TemporalNumericProfile::StrictSupportV3
    );
    let request = RequestCase::new(&case, &runner, temporal.receipt())?;
    let publication_case = PublicationCase::new("publication");
    let mut publication = publication_case.create(&case, &mut runner, &mut evaluation)?;
    let qualified = runner.publish_retained_qualification_v1(
        &mut source(&case, &mut evaluation),
        &mut publication,
        request.request(50),
    )?;
    assert_eq!(
        qualified.receipt().numeric_profile()?,
        TemporalNumericProfile::StrictSupportV3
    );
    // Do not assume Eligible: preserve the original genuine signed decision.
    let historical =
        published(publication_case.read(&case, &mut runner, &mut evaluation, &mut publication)?);
    assert_history(&historical, &qualified);
    assert_eq!(case.fixture.provider.release_count, 1);
    assert_eq!(evaluation.recorded_compute_attempts(), 1);
    let result_bytes = case.result_bytes(temporal.receipt())?;
    let capsule_bytes = qualification_codec::encode_capsule(
        &StoredQualificationCapsuleV1 {
            request: request.owned_request(50),
            receipt: qualified.receipt().clone(),
        },
        QualificationCodecLimitsV1 {
            max_bytes: publication_case.policy.max_record_bytes,
            retention_digests: publication_case.policy.retention_receipt_digests,
            snapshot_ids: publication_case.policy.snapshot_ids,
        },
    )?;
    let metadata = format!(
        "attempt_id={}\ncompute_ns={}\nraw_inputs_digest={:?}\nqualified_at={}\nsource_digest={:?}\n",
        temporal.attempt_id(),
        temporal.compute_ns(),
        temporal.raw_inputs_digest(),
        qualified.qualified_at(),
        qualified.source_digest(),
    );
    let anchor = runner.holdout_anchor();
    drop(publication);
    drop(evaluation);
    drop(runner);
    // Independently read the actual retained result after all owner handles drop.
    let archived = case.archived_result("evaluation")?;
    assert_eq!(archived.bytes, result_bytes);
    // The fixed original publication grammar is header112 + prefix44 + tag1
    // + opaque body + checksum32. The body must be the actual encoded capsule.
    let written = case.files.read("publication")?;
    let end = written
        .len()
        .checked_sub(32)
        .expect("actual complete frame");
    assert_eq!(
        written
            .get(157..end)
            .expect("actual opaque publication body"),
        capsule_bytes
    );
    export_case(destination, &case, anchor)?;
    export_witness(
        &destination.join("publication-authority.bin"),
        &publication_case.witness.inner,
    )?;
    fs::write(
        destination.join("publication-reject-flag.bin"),
        [u8::from(
            publication_case.witness.reject_once.load(Ordering::SeqCst),
        )],
    )?;
    fs::write(destination.join("result.bin"), result_bytes)?;
    fs::write(destination.join("capsule.bin"), capsule_bytes)?;
    fs::write(destination.join("result-metadata.txt"), metadata)?;
    Ok(())
}

fn capture_no_result(destination: &Path) -> TestResult {
    let mut case = Case::new()?;
    case.fixture
        .provider
        .inputs
        .as_mut()
        .expect("original provider inputs")
        .training
        .clear();
    let mut runner = case.runner("family-v3-e3-no-result")?;
    let mut evaluation = case.create_v2(&runner, "evaluation")?;
    let error = case
        .start_v2(&mut runner, &mut evaluation)
        .expect_err("empty training must fail the original evaluator");
    assert_eq!(case.fixture.provider.release_count, 1);
    assert_eq!(evaluation.recorded_compute_attempts(), 1);
    assert!(evaluation.raw_inputs_digest().is_some());
    assert!(case.read_v2(&mut runner, &mut evaluation)?.is_none());
    let anchor = runner.holdout_anchor();
    drop(evaluation);
    drop(runner);
    export_case(destination, &case, anchor)?;
    fs::write(
        destination.join("original-error.txt"),
        format!("{error:?}\n"),
    )?;
    Ok(())
}

#[test]
fn capture_actual_strict_support_v3_owner_history_v3() -> TestResult {
    let destination = std::env::var_os("HEPTA_FAMILY_V3_CAPTURE_DIR")
        .ok_or_else(|| std::io::Error::other("HEPTA_FAMILY_V3_CAPTURE_DIR is required"))?;
    let destination = std::path::PathBuf::from(destination);
    // Refuse an existing output. This capture never overwrites older evidence.
    fs::create_dir(&destination)?;
    capture_e2(&destination.join("e2"))?;
    capture_e3_and_e4(&destination.join("e3-e4"))?;
    capture_no_result(&destination.join("e3-no-result"))?;
    fs::write(destination.join("CAPTURE.txt"),
        b"AUTHOR DRAFT v3; only a successful actual test run qualifies these bytes.\nProduction base4652aa8f/tree8f3d4cf unchanged. Three original Case flows; no seal editing.\nAuthority and clock values are test fixtures, not deployed registration or consent.\n")?;
    Ok(())
}
