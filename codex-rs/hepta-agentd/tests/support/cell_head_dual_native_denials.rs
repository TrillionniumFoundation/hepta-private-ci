use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn dual_native_each_original_policy_revocation_denies_before_admission() -> TestResult {
    for index in 0..2 {
        let n = Numerical::new(/*width*/ 1024)?;
        let native = Native::new(
            &format!("policy-revoke-{index}"),
            &n,
            Documents::Actual,
            Window::Stable,
        )
        .await?;
        let mut learner = n.learner()?;
        let request = n.request(&learner)?;
        let (mut journal, preview) = native
            .preview(&learner, &request, Hook::ObserveOnly)
            .await?;
        let model = native.context.issue_model(
            cell_head_dual_model_update_binding_v1(&preview)?,
            Duration::from_secs(60),
        )?;
        native
            .owner
            .revoke_shared_experience(&native.context.access(), &native.expected[index])
            .await?;
        let mut entered = false;
        let output = native
            .owner
            .with_dual_replay(native.replay_request(), |entry| {
                entered = true;
                journal
                    .admit(&mut learner, &request, &mut entry.authorization(&model))?
                    .run_with(|_| ())
            })
            .await;
        assert!(output.is_err());
        assert!(!entered);
        assert!(learner.attempt_receipt().is_none());
        assert_eq!(
            journal.readback(&request)?,
            CellHeadDualTrainingStatusV1::Empty
        );
        assert_eq!(native.checks.load(Ordering::SeqCst), 0);
        native.context.record("POLICY_REVOKED.json",&serde_json::json!({"revoked_policy":native.expected[index].policy_id().as_str(),
            "public_error":output.err().map(|e|e.to_string()),"entered":entered,"fit_attempted":false,"original_journal_empty":true}))?;
        drop(journal);
        native.close().await?;
    }
    Ok(())
}

#[tokio::test]
async fn dual_native_old_model_purpose_or_revoked_original_lease_never_fits() -> TestResult {
    for mode in ["old-purpose", "revoked", "wrong-revision"] {
        let n = Numerical::new(/*width*/ 1024)?;
        let native = Native::new(mode, &n, Documents::Actual, Window::Stable).await?;
        let mut learner = n.learner()?;
        let request = n.request(&learner)?;
        let (mut journal, preview) = native
            .preview(&learner, &request, Hook::ObserveOnly)
            .await?;
        let mut binding = cell_head_dual_model_update_binding_v1(&preview)?;
        if mode == "old-purpose" {
            binding.operation_class =
                "cell.head.fit.budgeted-strict-source-set.action-only.v1".into();
            binding.destination_id = "hepta.neuron.cell-head-source-set-training".into();
        }
        let mut model = native
            .context
            .issue_model(binding, Duration::from_secs(60))?;
        if mode == "revoked" {
            native
                .context
                .admin
                .revoke(MODEL_LEASE, /*expected_revision*/ 1, [61; 32])?;
        }
        if mode == "wrong-revision" {
            model = CellHeadDualModelUpdateLeaseV1::new(
                native.context.admin.verifier(),
                id(MODEL_LEASE)?,
                /*revision*/ 2,
            )?;
        }
        let output = native
            .owner
            .with_dual_replay(native.replay_request(), |entry| {
                journal
                    .admit(&mut learner, &request, &mut entry.authorization(&model))?
                    .run_with(|_| ())
            })
            .await?;
        output.memory_postcheck?;
        output
            .current_postcheck
            .ok_or("missing Current postcheck")??;
        assert!(matches!(
            output.outcome,
            Err(CellHeadTrainingErrorV1::ModelUpdateDenied)
        ));
        assert!(learner.attempt_receipt().is_none());
        assert_eq!(
            journal.readback(&request)?,
            CellHeadDualTrainingStatusV1::Empty
        );
        native.context.record("MODEL_DENIED.json",&serde_json::json!({"case":mode,"fit_attempted":false,"journal_empty":true,"error":"ModelUpdateDenied"}))?;
        drop(journal);
        native.close().await?;
    }
    Ok(())
}

#[tokio::test]
async fn dual_native_plausible_relabelled_memory_and_missing_or_duplicate_policy_refuse()
-> TestResult {
    for mode in ["relabelled", "missing-policy", "duplicate-policy"] {
        let n = Numerical::new(/*width*/ 1024)?;
        let docs = if mode == "relabelled" {
            Documents::Relabelled
        } else {
            Documents::Actual
        };
        let mut native = Native::new(mode, &n, docs, Window::Stable).await?;
        if mode == "missing-policy" {
            native.expected.pop();
        }
        if mode == "duplicate-policy" {
            native.expected.push(native.expected[0].clone());
        }
        let mut entered = false;
        let output = native
            .owner
            .with_dual_replay(native.replay_request(), |_| {
                entered = true;
                Ok(())
            })
            .await;
        let refused = match output {
            Err(_) => true,
            Ok(output) => output.outcome.is_err(),
        };
        assert!(refused);
        assert!(!entered);
        native.context.record(
            "COMPLETE_DATA_DENIED.json",
            &serde_json::json!({"case":mode,"entered":entered,"refused":refused,
            "fit_attempted":false,"relabelled_payload_canonical_before_memory":mode=="relabelled"}),
        )?;
        native.close().await?;
    }
    Ok(())
}
