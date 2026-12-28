//! Actual owner refusals and durable uncertain-use fences. No fabricated ACKs.
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use pretty_assertions::assert_eq;

fn denied(result: TestResult<Next>) -> TestResult<String> {
    Ok(match result {
        Err(error) => error.to_string(),
        Ok(result) => match result.outcome {
            Err(error) => error.to_string(),
            Ok(Err(error)) => error.to_string(),
            Ok(Ok(_)) => return Err("denied numerical call entered".into()),
        },
    })
}

#[tokio::test]
async fn typed_next_use_needs_distinct_exact_current_purpose_and_payload() -> TestResult {
    let n = Numerical::new()?;
    let prepared = Programmed::new("typed-purpose-denials", &n)
        .await?
        .prepare(Purpose::Publication)
        .await?;
    let (programmed, published) = cold(prepared).await?;
    for mode in [
        "old-model",
        "old-publication",
        "wrong-revision",
        "changed-input",
        "parent-binding",
        "changed-profile",
        "revoked-next-use",
        "corrupt-payload",
    ] {
        let name = format!("typed-denial:{mode}");
        let mut request = request(&published, &n.cases[0], &name)?;
        let (mut lease, scope) = issue(&programmed, &published, &request, &name)?;
        let mut journal = next_journal(&programmed, &name, scope)?;
        match mode {
            "old-model" => lease = CellHeadDualNextUseLeaseV1::new(id(MODEL_LEASE)?, 1)?,
            "old-publication" => lease = CellHeadDualNextUseLeaseV1::new(id(PUBLISH_LEASE)?, 1)?,
            "wrong-revision" => lease = CellHeadDualNextUseLeaseV1::new(id(&name)?, 2)?,
            "changed-input" => {
                request.input_q24 = n.cases[1].features_q24.clone();
                request.input_digest = canonical_shared_encoder_input_digest_v1(&request.input_q24);
            }
            "parent-binding" => request.binding_digest = n.binding.binding_digest,
            "changed-profile" => request.source_profile_digest = digest("different-source-profile"),
            "revoked-next-use" => {
                programmed.native.context.admin.revoke(&name, 1, [71; 32])?;
            }
            "corrupt-payload" => {}
            _ => return Err("undeclared purpose case".into()),
        }
        let result = if mode == "corrupt-payload" {
            let now = programmed.native.context.clock.now_unix_ms()? / 1000;
            let (snapshot, _) = programmed.publisher.files(
                &programmed.owner,
                published.binding().spec.artifact_digest,
                now,
            )?;
            let mut bytes = programmed.artifact.to_bytes()?;
            bytes[0] ^= 1;
            let path = programmed
                .native
                .context
                .root
                .join("corrupt-payload-copy.bin");
            std::fs::write(&path, bytes)?;
            programmed
                .native
                .owner
                .with_dual_next_use(
                    programmed.native.replay_request(),
                    &lease,
                    CellHeadDualNextUseMaterialV1 {
                        published: &published,
                        artifact_owner: &programmed.owner,
                        snapshot,
                        payload: File::open(path)?,
                        request: &request,
                        journal: &mut journal,
                        clock: programmed.native.context.clock.as_ref(),
                    },
                    |_| 999,
                )
                .await
                .map_err(Into::into)
        } else {
            run_next(&programmed, &published, &request, &lease, &mut journal).await
        };
        let error = denied(result)?;
        assert_eq!(journal.record_count(), 0);
        programmed.native.context.record(
            &format!("DENIAL_{mode}.json"),
            &json!({
                "error":error,"original_next_use_journal_records":journal.record_count(),
                "numeric_dispatch_admitted":false,"scope":scope.to_string(),"authority":"DENY_ALL"
            }),
        )?;
    }
    programmed.unchanged_training()?;
    programmed.native.close().await?;
    Ok(())
}

#[tokio::test]
async fn typed_next_use_original_sources_current_and_ancestor_remain_required() -> TestResult {
    for mode in [
        "source-policy-0",
        "source-policy-1",
        "current-owner",
        "withdrawn-parent",
    ] {
        let n = Numerical::new()?;
        let prepared = Programmed::new(&format!("typed-owner-denial-{mode}"), &n)
            .await?
            .prepare(Purpose::Publication)
            .await?;
        let (mut programmed, published) = cold(prepared).await?;
        let name = format!("typed-denial:{mode}");
        let request = request(&published, &n.cases[0], &name)?;
        let (lease, scope) = issue(&programmed, &published, &request, &name)?;
        let mut journal = next_journal(&programmed, &name, scope)?;
        match mode {
            "source-policy-0" | "source-policy-1" => {
                let index = usize::from(mode.ends_with('1'));
                programmed
                    .native
                    .owner
                    .revoke_shared_experience(
                        &programmed.native.context.access(),
                        &programmed.native.expected[index],
                    )
                    .await?;
            }
            "current-owner" => {
                programmed
                    .native
                    .context
                    .admin
                    .revoke(CURRENT_LEASE, 1, [72; 32])?;
            }
            "withdrawn-parent" => {
                let now = programmed.native.context.clock.now_unix_ms()? / 1000;
                programmed
                    .publisher
                    .withdraw_parent(&mut programmed.owner, now)?;
            }
            _ => return Err("undeclared original-owner case".into()),
        }
        let error =
            denied(run_next(&programmed, &published, &request, &lease, &mut journal).await)?;
        assert_eq!(journal.record_count(), 0);
        programmed.unchanged_training()?;
        programmed.native.context.record("ORIGINAL_OWNER_DENIAL.json", &json!({
            "case":mode,"error":error,"original_next_use_journal_records":journal.record_count(),
            "numeric_dispatch_admitted":false,"authority":"DENY_ALL"
        }))?;
        programmed.native.close().await?;
    }
    Ok(())
}

struct RevokeAfterAdmission {
    original: FileAnchorWitnessStore,
    admin: Arc<AuthorityLeaseRegistry>,
    lease_id: String,
}
impl AnchorWitnessStore for RevokeAfterAdmission {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.original.current()
    }
    fn compare_and_swap(
        &mut self,
        previous: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.original.compare_and_swap(previous, next)?;
        if next.sequence == 1 {
            self.admin
                .revoke(&self.lease_id, 1, [73; 32])
                .map_err(|_| WitnessStoreError::Indeterminate)?;
        }
        Ok(())
    }
}

#[tokio::test]
async fn typed_next_use_admitted_unknown_survives_cold_recovery_and_fresh_permission() -> TestResult
{
    let n = Numerical::new()?;
    let prepared = Programmed::new("typed-admitted-unknown", &n)
        .await?
        .prepare(Purpose::Publication)
        .await?;
    let (programmed, published) = cold(prepared).await?;
    let name = "typed-next:admitted-unknown";
    let request = request(&published, &n.cases[0], name)?;
    let (lease, scope) = issue(&programmed, &published, &request, name)?;
    let root = &programmed.native.context.root;
    private_dir(&root.join("retained-control/next-use-witnesses"))?;
    let open = |path| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(path)
    };
    let witness = FileAnchorWitnessStore::open(
        open(root.join("retained-control/next-use-witnesses").join(name))?,
        JournalScope {
            scope_digest: scope,
            objective_digest: digest("strict-dual-next-use-actual-numeric-v1"),
        },
        Generation::new(1)?,
        2,
    )?;
    let wrapped = RevokeAfterAdmission {
        original: witness,
        admin: programmed.native.context.admin.clone(),
        lease_id: name.into(),
    };
    let mut journal = CellHeadDualNextUseJournalV1::open(
        open(root.join(format!("{name}.journal")))?,
        wrapped,
        scope,
    )?;
    let first = denied(run_next(&programmed, &published, &request, &lease, &mut journal).await)?;
    assert_eq!(journal.record_count(), 1);
    drop(journal);
    let mut recovered = next_journal(&programmed, name, scope)?;
    assert_eq!(recovered.record_count(), 1);
    // Revocations are permanent in this epoch. A genuinely NEW owner-issued
    // lease may permit this exact input, but cannot reset the old attempt.
    let (fresh, same_scope) = issue(
        &programmed,
        &published,
        &request,
        "typed-next:fresh-permission",
    )?;
    assert_eq!(same_scope, scope);
    let repeated =
        denied(run_next(&programmed, &published, &request, &fresh, &mut recovered).await)?;
    assert!(repeated.contains("next-use original attempt already admitted"));
    assert_eq!(recovered.record_count(), 1);
    programmed.native.context.record("ADMITTED_UNKNOWN_DENIAL.json",&json!({
        "after_actual_admission_revocation":first,"after_cold_recovery_and_new_lease":repeated,
        "original_next_use_journal_records":recovered.record_count(),"source_scope":scope.to_string(),
        "new_owner_permission_did_not_reset_attempt":true,"authority":"DENY_ALL"
    }))?;
    programmed.unchanged_training()?;
    programmed.native.close().await?;
    Ok(())
}

#[tokio::test]
async fn typed_next_use_actual_output_survives_later_purpose_revocation() -> TestResult {
    let n = Numerical::new()?;
    let prepared = Programmed::new("typed-after-consumer-revoke", &n)
        .await?
        .prepare(Purpose::Publication)
        .await?;
    let (programmed, published) = cold(prepared).await?;
    let name = "typed-next:after-consumer";
    let request = request(&published, &n.cases[0], name)?;
    let (lease, scope) = issue(&programmed, &published, &request, name)?;
    let mut journal = next_journal(&programmed, name, scope)?;
    let now = programmed.native.context.clock.now_unix_ms()? / 1000;
    let (snapshot, payload) = programmed.publisher.files(
        &programmed.owner,
        published.binding().spec.artifact_digest,
        now,
    )?;
    let result = programmed
        .native
        .owner
        .with_dual_next_use(
            programmed.native.replay_request(),
            &lease,
            CellHeadDualNextUseMaterialV1 {
                published: &published,
                artifact_owner: &programmed.owner,
                snapshot,
                payload,
                request: &request,
                journal: &mut journal,
                clock: programmed.native.context.clock.as_ref(),
            },
            |actual| {
                programmed
                    .native
                    .context
                    .admin
                    .revoke(name, 1, [74; 32])
                    .expect("actual original owner revoke");
                winner(
                    &actual
                        .outcome
                        .as_ref()
                        .expect("qualified actual next-use")
                        .action_logits_q24,
                )
            },
        )
        .await?;
    result.memory_postcheck?;
    result
        .current_postcheck
        .ok_or("post-consumer Current missing")??;
    let result = result.outcome??;
    result.storage?;
    result.source_postcheck?;
    result.artifact_postcheck?;
    result.purpose_postcheck?;
    result.after_consumer_source?;
    result.after_consumer_artifact?;
    assert!(result.after_consumer_purpose.is_err());
    // The original registry wrapper validates entry. Its successful return is
    // independent of the explicit fresh post-consumer revocation check.
    assert!(result.scope_exit.is_ok());
    assert_eq!(result.consumer, Some(expected(&n.cases[0])));
    assert_eq!(result.attempt.cost.head_attempts, 1);
    assert_eq!(journal.record_count(), 2);
    programmed.native.context.record(
        "ACTUAL_OUTPUT_THEN_REVOKED.json",
        &json!({
            "actual_output":format!("{:?}",result.attempt),"actual_consumer":result.consumer,
            "after_consumer_purpose":format!("{:?}",result.after_consumer_purpose),
            "scope_exit":format!("{:?}",result.scope_exit),"journal_records":journal.record_count(),
            "later_refusal_did_not_erase_actual_work":true,"authority":"DENY_ALL"
        }),
    )?;
    programmed.unchanged_training()?;
    programmed.native.close().await?;
    Ok(())
}
