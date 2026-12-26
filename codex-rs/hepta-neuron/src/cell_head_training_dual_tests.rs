use super::*;
use pretty_assertions::assert_eq;

struct DualNumerical {
    numerical: Numerical,
    binding: CellActionHeadBindingV1,
    supervision: CellActionHeadTrainingSpecV1,
    plan: CellHeadDualUpdatePlanV1,
}

impl DualNumerical {
    fn new(temp: &Temp, mode: &str) -> TestResult<(Self, FixtureAuthority)> {
        let (numerical, authority) = numerical(temp, mode)?;
        let old = numerical.learner()?;
        let (_, _, binding, supervision) = old.training_admission_material()?;
        let binding = CellActionHeadBindingV1::for_numerical_shared_features(
            binding.spec.clone(),
            &numerical.parent,
        )?;
        let supervision = supervision.clone();
        drop(old);
        let c = CellHeadActionOnlyDualCostV1::for_shape(
            numerical.data.training.len(),
            numerical.parent.head().input_width(),
            numerical.parent.head().action_width(),
        )?;
        let plan = CellHeadDualUpdatePlanV1 {
            numerical: CellHeadActionOnlyDualPlanV1 {
                ridge_q24: 4 * Q as u64,
                maximum_gap: CellHeadDualGapThresholdV1::from_canonical(
                    /*mantissa*/ 1, /*binary_exponent*/ 0,
                )?,
                maximum_parameter_delta_q24: numerical.plan.ridge.maximum_parameter_delta_q24,
                budget: CellHeadActionOnlyDualBudgetV1 {
                    maximum_fp_proposal_products: c.fp_proposal_products,
                    maximum_statistics_products: c.statistics_products,
                    maximum_certificate_products: c.certificate_products,
                    maximum_bound_squares: c.bound_squares,
                    maximum_numerical_payload_bytes: c.numerical_payload_bytes,
                },
            },
            maximum_completion_verification_products: c.statistics_products
                + c.certificate_products
                + c.bound_squares,
            maximum_retention_error_increase_q48: numerical
                .plan
                .maximum_retention_error_increase_q48,
            maximum_retention_output_delta_q24: numerical.plan.maximum_retention_output_delta_q24,
        };
        Ok((
            Self {
                numerical,
                binding,
                supervision,
                plan,
            },
            authority,
        ))
    }
    fn learner(&self) -> TestResult<CellHeadUpdateLearnerV1<'_>> {
        Ok(CellHeadUpdateLearnerV1::new_for_action_only_dual(
            &self.binding,
            &self.supervision,
            &self.numerical.parent,
            &self.numerical.data,
            &self.plan,
        )?)
    }
}

fn approve_exact_fixture_intent(temp: &Temp, p: &CellHeadTrainingPreviewV1) -> TestResult {
    // Existing test-only original administrator, not a production lease issuer.
    let mut policy: serde_json::Value =
        serde_json::from_slice(&fs::read(temp.0.join("fixture-authority-policy"))?)?;
    policy["complete_use"] = serde_json::json!(p.use_digest().into_array());
    temp.write("fixture-authority-policy", &serde_json::to_vec(&policy)?)
}

#[test]
fn dual_durable_candidate_binds_exact_intent_certificate_and_original_cold_result() -> TestResult {
    let temp = Temp::new()?;
    let (f, mut authority) = DualNumerical::new(&temp, "candidate")?;
    let mut learner = f.learner()?;
    let r = f.numerical.request(&learner)?;
    let mut journal = temp.open()?;
    let preview = journal.preview(&learner, &r)?;
    assert_eq!(preview.fit_profile(), CELL_HEAD_ACTION_ONLY_DUAL_PROFILE_V1);
    assert_ne!(
        preview.use_digest(),
        codec::use_digest(&owners(), preview.inputs())?
    );
    assert!(matches!(
        journal.admit(&mut learner, &r, &mut authority),
        Err(E::AuthorizationChanged)
    ));
    assert!(learner.attempt_receipt().is_none());
    approve_exact_fixture_intent(&temp, &preview)?;
    let completed = journal.admit(&mut learner, &r, &mut authority)?.run()?;
    assert!(matches!(
        completed.attempt.result,
        Ok(CellUpdateOutcomeV1::Candidate(_))
    ));
    let actual = learner
        .dual_fit_observation()
        .ok_or("missing real dual fit")?;
    let evidence = journal
        .readback_dual_evidence(&r)?
        .ok_or("missing original numerical record")?;
    assert_eq!(evidence.proposed_artifact(), actual.artifact());
    assert_eq!(evidence.numerical_receipt(), actual.receipt());
    assert_eq!(evidence.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(
        completed.artifact.as_ref(),
        Some(evidence.proposed_artifact())
    );
    assert_eq!(authority.reads, (3, 2));
    let expected = journal.readback(&r)?;
    drop(journal);
    let mut cold = temp.open()?;
    assert_eq!(cold.readback(&r)?, expected);
    assert_eq!(cold.readback_dual_evidence(&r)?, Some(evidence));
    assert_eq!(authority.reads, (3, 2));
    let mut fresh = f.learner()?;
    assert!(matches!(
        cold.admit(&mut fresh, &r, &mut authority),
        Err(E::AttemptAlreadyAdmitted)
    ));
    assert!(fresh.attempt_receipt().is_none());
    let mut other = r.clone();
    other.budget.maximum_steps += 1;
    assert_eq!(cold.readback_dual_evidence(&other), Err(E::ContextMismatch));
    Ok(())
}

#[test]
fn dual_durable_no_update_and_failure_distinguish_real_proposal_from_success() -> TestResult {
    for mode in ["no-update", "fitter-refusal", "retention-refusal"] {
        let temp = Temp::new()?;
        let (f, mut authority) = DualNumerical::new(&temp, mode)?;
        let mut learner = f.learner()?;
        let r = f.numerical.request(&learner)?;
        let mut journal = temp.open()?;
        approve_exact_fixture_intent(&temp, &journal.preview(&learner, &r)?)?;
        let c = journal.admit(&mut learner, &r, &mut authority)?.run()?;
        assert_eq!(
            c.attempt.result,
            if mode == "no-update" {
                Ok(CellUpdateOutcomeV1::NoUpdate)
            } else {
                Err(CellExecutionError::InvalidInput)
            }
        );
        assert!(c.artifact.is_none());
        let evidence = journal.readback_dual_evidence(&r)?;
        assert_eq!(evidence.is_some(), mode != "fitter-refusal");
        if mode == "no-update" {
            let e = evidence
                .as_ref()
                .ok_or("missing no-update numerical observation")?;
            assert_eq!(
                e.proposed_artifact().head().weights_q24(),
                f.numerical.parent.head().weights_q24()
            );
            assert_eq!(
                e.proposed_artifact().head().bias_q24(),
                f.numerical.parent.head().bias_q24()
            );
            assert_eq!(
                e.numerical_receipt().certificate.gap_upper_bound.mantissa(),
                0
            );
        }
        assert_eq!(
            c.attempt.parent_retention_evaluations_attempted,
            match mode {
                "no-update" => 2,
                "fitter-refusal" => 0,
                _ => 1,
            }
        );
        let original = journal.readback(&r)?;
        drop(journal);
        let mut cold = temp.open()?;
        assert_eq!(cold.readback(&r)?, original);
        assert_eq!(cold.readback_dual_evidence(&r)?, evidence);
        assert_eq!(authority.reads, (2, 2));
    }
    Ok(())
}

#[test]
fn dual_cold_reader_recomputes_evidence_even_when_original_frames_are_witnessed() -> TestResult {
    let temp = Temp::new()?;
    let (f, mut authority) = DualNumerical::new(&temp, "no-update")?;
    let mut learner = f.learner()?;
    let r = f.numerical.request(&learner)?;
    let mut journal = temp.open()?;
    approve_exact_fixture_intent(&temp, &journal.preview(&learner, &r)?)?;
    let c = journal.admit(&mut learner, &r, &mut authority)?.run()?;
    let CellHeadTrainingStatusV1::Completed { admission, .. } = journal.readback(&r)? else {
        return Err("missing actual completion".into());
    };
    let e = journal
        .readback_dual_evidence(&r)?
        .ok_or("missing actual evidence")?;
    let original = String::from_utf8(dual_completion::encode(&c, &admission, Some(&e))?)?;
    for edit in [
        "unchanged",
        "missing",
        "gap",
        "statistics",
        "legacy-completion",
        "legacy-admission",
    ] {
        let bytes = match edit {
            "unchanged" | "legacy-admission" => original.as_bytes().to_vec(),
            "missing" => {
                let index = original
                    .find(",\"numerical_evidence\":")
                    .ok_or("missing wire field")?;
                format!("{},\"numerical_evidence\":null}}", &original[..index]).into_bytes()
            }
            "gap" => {
                assert_eq!(original.matches("\"gap\":[0,0]").count(), 1);
                original
                    .replacen("\"gap\":[0,0]", "\"gap\":[1,0]", /*count*/ 1)
                    .into_bytes()
            }
            "statistics" => {
                let from = format!(
                    "\"statistics\":{}",
                    serde_json::to_string(
                        &e.numerical_receipt()
                            .certificate
                            .statistics_digest
                            .into_array()
                    )?
                );
                let to = format!("\"statistics\":{}", serde_json::to_string(&[0_u8; 32])?);
                assert_eq!(original.matches(&from).count(), 1);
                original.replacen(&from, &to, /*count*/ 1).into_bytes()
            }
            _ => completion::encode(&c)?,
        };
        // Fault injection uses the actual private storage writer/witness. The
        // frames are valid; only the semantic cold evidence gate can reject.
        let isolated = Temp::new()?;
        let mut raw = isolated.open()?;
        let original_admission = String::from_utf8(codec::encode_admission(&admission)?)?;
        let admission_bytes = if edit == "legacy-admission" {
            original_admission
                .replacen(
                    "hepta.cell-head-training.dual-admission.v1",
                    "hepta.cell-head-training.admission.v1",
                    /*count*/ 1,
                )
                .into_bytes()
        } else {
            original_admission.into_bytes()
        };
        raw.store.persist(&admission_bytes)?;
        raw.store.persist(&bytes)?;
        let before = crate::journal_lock::snapshot_bytes(&mut raw.store.file)?;
        drop(raw);
        if edit == "unchanged" {
            let mut cold = isolated.open()?;
            assert_eq!(cold.readback_dual_evidence(&r)?, Some(e.clone()));
        } else {
            assert!(
                isolated.open().is_err(),
                "accepted changed evidence: {edit}"
            );
        }
        assert_eq!(fs::read(isolated.0.join("training"))?, before);
    }
    assert_eq!(authority.reads, (2, 2));
    Ok(())
}

#[test]
fn dual_lost_ack_and_current_revoke_never_restore_a_live_permit_or_refit() -> TestResult {
    for sequence in [1, 2] {
        let temp = Temp::new()?;
        let (f, mut authority) = DualNumerical::new(&temp, "no-update")?;
        let mut learner = f.learner()?;
        let r = f.numerical.request(&learner)?;
        let mut journal = CellHeadTrainingJournalV1::open(
            temp.file("training")?,
            LostAck {
                inner: temp.witness()?,
                sequence,
                fired: false,
            },
            owners(),
        )?;
        approve_exact_fixture_intent(&temp, &journal.preview(&learner, &r)?)?;
        let result = match journal.admit(&mut learner, &r, &mut authority) {
            Ok(permit) => permit.run().map(|_| ()),
            Err(error) => Err(error),
        };
        assert_eq!(result, Err(E::CommitUncertain));
        assert_eq!(journal.readback_dual_evidence(&r), Err(E::CommitUncertain));
        let attempt = learner.attempt_receipt().cloned();
        journal.recover()?;
        let expected = journal.readback(&r)?;
        let evidence = journal.readback_dual_evidence(&r)?;
        assert_eq!(evidence.is_some(), sequence == 2);
        assert_eq!(attempt.is_some(), sequence == 2);
        drop(journal);
        temp.change_policy(/*source*/ false, /*revision*/ 0)?;
        let mut cold = temp.open()?;
        assert_eq!(cold.readback(&r)?, expected);
        assert_eq!(cold.readback_dual_evidence(&r)?, evidence);
        let mut fresh = f.learner()?;
        assert!(matches!(
            cold.admit(&mut fresh, &r, &mut authority),
            Err(E::AttemptAlreadyAdmitted)
        ));
        assert!(fresh.attempt_receipt().is_none());
        assert_eq!(learner.attempt_receipt(), attempt.as_ref());
        assert_eq!(authority.reads, if sequence == 1 { (1, 1) } else { (2, 2) });
    }
    let temp = Temp::new()?;
    let (f, mut authority) = DualNumerical::new(&temp, "candidate")?;
    let mut learner = f.learner()?;
    let r = f.numerical.request(&learner)?;
    let mut journal = temp.open()?;
    approve_exact_fixture_intent(&temp, &journal.preview(&learner, &r)?)?;
    let permit = journal.admit(&mut learner, &r, &mut authority)?;
    temp.change_policy(/*source*/ false, /*revision*/ 0)?;
    assert_eq!(permit.run(), Err(E::ModelUpdateDenied));
    assert!(learner.attempt_receipt().is_none());
    assert_eq!(journal.readback_dual_evidence(&r)?, None);
    assert!(matches!(
        journal.readback(&r)?,
        CellHeadTrainingStatusV1::AdmittedUnknown(_)
    ));
    Ok(())
}
