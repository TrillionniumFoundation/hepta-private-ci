//! Durable frames and independent witness acknowledgement are separate facts.
use super::*;
use pretty_assertions::assert_eq;

#[derive(Clone, Copy)]
enum LostAck {
    AdmissionBeforeCommit,
    OutcomeBeforeCommit,
    OutcomeAfterCommit,
}
struct FaultingWitness {
    original: FileAnchorWitnessStore,
    fault: LostAck,
}
impl AnchorWitnessStore for FaultingWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.original.current()
    }
    fn compare_and_swap(
        &mut self,
        previous: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if matches!(self.fault, LostAck::AdmissionBeforeCommit) && next.sequence == 1
            || matches!(self.fault, LostAck::OutcomeBeforeCommit) && next.sequence == 2
        {
            return Err(WitnessStoreError::Indeterminate);
        }
        self.original.compare_and_swap(previous, next)?;
        if matches!(self.fault, LostAck::OutcomeAfterCommit) && next.sequence == 2 {
            return Err(WitnessStoreError::Indeterminate);
        }
        Ok(())
    }
}
fn original_witness(
    programmed: &Programmed,
    name: &str,
    scope: Digest32,
) -> TestResult<FileAnchorWitnessStore> {
    let path = programmed
        .native
        .context
        .root
        .join("retained-control/next-use-witnesses")
        .join(name);
    private_dir(path.parent().ok_or("witness parent")?)?;
    Ok(FileAnchorWitnessStore::open(
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path)?,
        JournalScope {
            scope_digest: scope,
            objective_digest: digest("strict-dual-next-use-actual-numeric-v1"),
        },
        Generation::new(1)?,
        2,
    )?)
}
fn tamper_unacknowledged_outcome(path: &std::path::Path, scope: Digest32) -> TestResult {
    let mut bytes = std::fs::read(path)?;
    let first_size = u32::from_be_bytes(bytes[40..44].try_into()?) as usize;
    let offset = 40 + first_size + 36;
    let previous: [u8; 32] = bytes[offset - 32..offset].try_into()?;
    let size = u32::from_be_bytes(bytes[offset..offset + 4].try_into()?) as usize;
    let mut payload: serde_json::Value =
        serde_json::from_slice(&bytes[offset + 4..offset + 4 + size])?;
    payload["binding"] = json!(digest("deliberately-forged-unacknowledged-binding").to_string());
    payload["output"]["logits_q24"][0] = json!(123_456_789);
    let payload = serde_json::to_vec(&payload)?;
    let anchor = Digest32::of_parts(&[
        b"HPTDNX01",
        scope.as_array(),
        &2_u64.to_be_bytes(),
        &previous,
        &payload,
    ]);
    bytes.truncate(offset);
    bytes.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    bytes.extend_from_slice(&payload);
    bytes.extend_from_slice(anchor.as_array());
    std::fs::write(path, bytes)?;
    Ok(())
}

#[tokio::test]
async fn typed_next_use_lost_ack_and_unanchored_forged_suffix_do_not_create_completion()
-> TestResult {
    for (name, fault, tamper) in [
        (
            "admission-unacknowledged",
            LostAck::AdmissionBeforeCommit,
            false,
        ),
        (
            "outcome-unacknowledged",
            LostAck::OutcomeBeforeCommit,
            false,
        ),
        (
            "outcome-forged-unanchored",
            LostAck::OutcomeBeforeCommit,
            true,
        ),
        (
            "outcome-ack-lost-after-commit",
            LostAck::OutcomeAfterCommit,
            false,
        ),
    ] {
        let n = Numerical::new()?;
        let prepared = Programmed::new(&format!("typed-recovery-{name}"), &n)
            .await?
            .prepare(Purpose::Publication)
            .await?;
        let (programmed, published) = cold(prepared).await?;
        let request = request(&published, &n.cases[0], name)?;
        let (lease, scope) = issue(&programmed, &published, &request, name)?;
        let witness = FaultingWitness {
            original: original_witness(&programmed, name, scope)?,
            fault,
        };
        let path = programmed
            .native
            .context
            .root
            .join(format!("{name}.journal"));
        let mut journal = CellHeadDualNextUseJournalV1::open(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create(true)
                .truncate(false)
                .open(&path)?,
            witness,
            scope,
        )?;
        let result = run_next(&programmed, &published, &request, &lease, &mut journal).await?;
        result.memory_postcheck?;
        result
            .current_postcheck
            .ok_or("fault Current postcheck missing")??;
        let work = if matches!(fault, LostAck::AdmissionBeforeCommit) {
            let error = result
                .outcome?
                .err()
                .ok_or("unacknowledged admission entered numerical call")?;
            assert_eq!(journal.record_count(), 0);
            json!({"admission_error":error.to_string(),"numeric_dispatch_admitted":false})
        } else {
            let actual = result.outcome??;
            assert!(actual.storage.is_err());
            assert!(actual.consumer.is_none());
            actual.source_postcheck?;
            actual.artifact_postcheck?;
            actual.purpose_postcheck?;
            actual.after_consumer_source?;
            actual.after_consumer_artifact?;
            actual.after_consumer_purpose?;
            actual.scope_exit?;
            assert_eq!(actual.attempt.cost.head_attempts, 1);
            assert_eq!(journal.record_count(), 1);
            json!({"actual_attempt":format!("{:?}",actual.attempt),"storage":format!("{:?}",actual.storage),
                "consumer_entered":false,"numeric_dispatch_admitted":true})
        };
        drop(journal);
        let witness_path = programmed
            .native
            .context
            .root
            .join("retained-control/next-use-witnesses")
            .join(name);
        let witness_before = std::fs::read(&witness_path)?;
        if tamper {
            tamper_unacknowledged_outcome(&path, scope)?;
        }
        let original = original_witness(&programmed, name, scope)?;
        let durable = original.current()?;
        drop(original);
        let expected_sequence = match fault {
            LostAck::AdmissionBeforeCommit => 0,
            LostAck::OutcomeBeforeCommit => 1,
            LostAck::OutcomeAfterCommit => 2,
        };
        assert_eq!(durable.map_or(0, |x| x.sequence), expected_sequence);
        let recovery = match next_journal(&programmed, name, scope) {
            Ok(mut recovered) => {
                assert!(matches!(fault, LostAck::OutcomeAfterCommit));
                assert_eq!(recovered.record_count(), 2);
                let duplicate =
                    run_next(&programmed, &published, &request, &lease, &mut recovered).await?;
                let error = duplicate
                    .outcome?
                    .err()
                    .ok_or("acknowledged call redispatched")?;
                assert!(
                    error
                        .to_string()
                        .contains("next-use original attempt already admitted")
                );
                json!({"acknowledged_records":recovered.record_count(),"duplicate":error.to_string()})
            }
            Err(error) => {
                assert!(!matches!(fault, LostAck::OutcomeAfterCommit));
                assert!(
                    error
                        .to_string()
                        .contains("unacknowledged suffix; reconciliation required")
                );
                json!({"recovery_refused":error.to_string(),"needs_reconciliation":true})
            }
        };
        assert_eq!(std::fs::read(witness_path)?, witness_before);
        programmed.native.context.record(
            "LOST_ACK_RECOVERY.json",
            &json!({
                "case":name,"actual_work":work,"durable_witness_sequence":expected_sequence,
                "tampered_unacknowledged_suffix_and_recomputed_chain":tamper,"recovery":recovery,
                "independent_witness_unchanged_by_open":true,"authority":"DENY_ALL"
            }),
        )?;
        programmed.unchanged_training()?;
        programmed.native.close().await?;
    }
    Ok(())
}
