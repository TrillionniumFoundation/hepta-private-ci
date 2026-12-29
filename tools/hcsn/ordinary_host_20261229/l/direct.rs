#![cfg(unix)]
//! Isolated signed ledger integration. No daemon, provider or production authority.
use std::fs::File;
use std::path::Path;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::{Digest32, FixedQ32};

#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
use owners::{digest, id, TestResult};

fn contract(input: u8) -> Digest32 {
    Digest32::of_parts(&[b"fixture.parity8.input.v1", &[input]])
}

fn observation(input: u8, answer: u8) -> Digest32 {
    Digest32::of_parts(&[b"fixture.parity8.observed.v1", &[input, answer]])
}

fn fingerprint(path: &Path) -> TestResult<Digest32> {
    if path.metadata()?.len() > 8 * 1024 * 1024 { return Err("fixture exceeded bound".into()); }
    Ok(Digest32::of_bytes(&std::fs::read(path)?))
}

#[test]
fn int02_direct() -> TestResult<()> {
    for word in 0u16..=255 {
        assert_eq!(model(format!("{word:08b}").as_bytes()), Some((word.count_ones() & 1) as usize));
    }
    for invalid in ["", "0011010", "011000011", "1001111z"] {
        assert!(model(invalid.as_bytes()).is_none());
    }
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("int02-measured-ledger");
    let now = owners::now_ms()?;
    let (mut writer, signing) = owners::learning(&path, owners::WitnessMode::Writable, now)?;
    let mut total = 0usize;
    for word in [0b1010_0110u8, 0b1010_0111u8] {
        for invert in [false, true] {
            let name = format!("bounded-{word}-{}", u8::from(invert));
            let mut decision = owners::decision(&name)?;
            decision.run_snapshot_digest = contract(word);
            decision.support_digest = contract(word);
            decision.completeness.state_digest = contract(word);
            let evidence = signing.sign(
                LearningEvidenceRoleV1::Generator, &decision_signing_payload_v2(&decision)?,
            )?;
            let pred = writer.snapshot()?.head_digest;
            let receipt = writer.append_decision(pred, decision.clone(), &evidence, owners::now_ms()?)?;
            assert_eq!(receipt.disposition, AppendDisposition::Appended);
            let input = format!("{word:08b}");
            let observed = model(input.as_bytes()).ok_or("invalid bounded input")? as u8 ^ u8::from(invert);
            let exact = observed == (word.count_ones() & 1) as u8;
            assert_eq!(exact, !invert);
            let measured = owners::now_ms()?;
            let outcome = AuthenticatedOutcomeV1 {
                record_id: id(&format!("{name}.record"))?,
                outcome_id: id(&format!("{name}.observed"))?,
                episode_id: decision.episode_id,
                observer: signing.principals[1].clone(),
                observed_at: Some(measured),
                value: Some(if exact { FixedQ32::ONE } else { FixedQ32::ZERO }),
                unit_profile_digest: digest("fixture.parity8.exact-bit"),
                support_digest: observation(word, observed),
                watermark: OutcomeWatermarkV1 {
                    latest_observable_at: measured,
                    expected_delay_profile_digest: digest("fixture.parity8.immediate"),
                    terminality: OutcomeTerminalityV1::Terminal,
                    censoring_reason: None,
                    correction_predecessor: None,
                    finalized_at: Some(measured),
                },
            };
            let signed = signing.sign(LearningEvidenceRoleV1::Observer, &outcome_signing_payload_v2(&outcome))?;
            let before = writer.snapshot()?;
            let mut mismatched = outcome.clone();
            mismatched.value = Some(if exact { FixedQ32::ZERO } else { FixedQ32::ONE });
            assert!(writer.append_outcome(receipt.chain_digest, mismatched, &signed, measured).is_err());
            assert!(writer.append_outcome(receipt.chain_digest, outcome.clone(), &evidence, measured).is_err());
            assert_eq!(writer.snapshot()?, before);
            let append = writer.append_outcome(receipt.chain_digest, outcome.clone(), &signed, measured)?;
            assert_eq!(append.disposition, AppendDisposition::Appended);
            let after = writer.snapshot()?;
            let replay = writer.append_outcome(receipt.chain_digest, outcome.clone(), &signed, measured)?;
            assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
            assert_eq!(append.event_digest, replay.event_digest);
            let history = writer.historical_outcome_receipt(receipt.chain_digest, &outcome, &signed)?
                .ok_or("missing exact history")?;
            assert_eq!(history.append.event_digest, append.event_digest);
            assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
            assert_eq!(writer.snapshot()?, after);
            total += 2;
            assert_eq!(after.records().len(), total);
        }
    }
    let head = writer.snapshot()?.head_digest;
    assert_eq!(total, 8);
    drop(writer);
    drop(signing);
    let paths = [path.join("ledger"), path.join("witness")];
    let before = [fingerprint(&paths[0])?, fingerprint(&paths[1])?];
    let child = std::process::Command::new(std::env::current_exe()?)
        .args(["--ignored", "--exact", "--test-threads=1", "int02_child_inspect"])
        .env_clear()
        .env("HOME", temp.path())
        .env("TMPDIR", temp.path())
        .env("INT02_EXPECTED_HEAD", head.to_string())
        .output()?;
    assert!(child.status.success());
    assert!(String::from_utf8_lossy(&child.stdout).contains("1 passed; 0 failed;"));
    assert_eq!(before, [fingerprint(&paths[0])?, fingerprint(&paths[1])?]);
    Ok(())
}

#[test]
#[ignore = "only on the parent test's newly closed fixture"]
fn int02_child_inspect() -> TestResult<()> {
    let expected = std::env::var("INT02_EXPECTED_HEAD")?;
    let path = std::env::temp_dir().canonicalize()?.join("int02-measured-ledger");
    assert_eq!(path.canonicalize()?, path);
    let binding = digest("native-ledger-binding");
    let witness = LedgerWitnessStore::recover(File::open(path.join("witness"))?, binding)?;
    let anchor = witness.frontier()?.anchor;
    assert_eq!(anchor.sequence, 8);
    assert_eq!(anchor.chain_digest.to_string(), expected);
    let state = inspect_ledger(File::open(path.join("ledger"))?, binding, 64, anchor)?;
    assert_eq!(state.head_digest, anchor.chain_digest);
    assert_eq!(state.records().len(), 8);
    for (i, pair) in state.records().chunks_exact(2).enumerate() {
        let LedgerEvent::AuthenticatedDecisionV2(decision) = &pair[0].event else {
            return Err("expected signed decision".into());
        };
        let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &pair[1].event else {
            return Err("expected signed observation".into());
        };
        let input = [166u8, 166, 167, 167][i];
        let answer = [0u8, 1, 1, 0][i];
        assert_eq!(decision.episode_id, outcome.episode_id);
        assert_ne!(decision.generator_id, outcome.observer_id);
        assert_ne!(decision.generator_controller_id, outcome.observer_controller_id);
        assert_eq!(decision.support_digest, contract(input));
        assert_eq!(outcome.support_digest, observation(input, answer));
        let value = if i % 2 == 0 { FixedQ32::ONE } else { FixedQ32::ZERO };
        assert_eq!(outcome.value, Some(value));
        assert_eq!(outcome.terminality, AuthenticatedOutcomeTerminality::Terminal);
    }
    let stale = LedgerAnchor { sequence: 2, chain_digest: state.records()[1].chain_digest };
    assert!(inspect_ledger(File::open(path.join("ledger"))?, binding, 64, stale).is_err());
    Ok(())
}
