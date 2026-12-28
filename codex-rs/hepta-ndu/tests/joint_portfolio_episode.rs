//! Integration of the frozen-episode contract with the MP1 owner and joint
//! estimator. Execution acknowledgements use deterministic digest fixtures;
//! this test does not execute a decoder or represent natural media.

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
    use codex_hepta_bellman_operator::JointActionTableError;
    use codex_hepta_bellman_operator::JointWorldModelV1;
    use codex_hepta_bellman_operator::WorkControlError;
    use codex_hepta_bellman_operator::WorkControlV1;
    use codex_hepta_bellman_operator::WorldModelError;
    use codex_hepta_bellman_operator::WorldModelSampleV1;
    use codex_hepta_bellman_operator::fit_joint_transition_model;
    use codex_hepta_ndu::JointEmissionError;
    use codex_hepta_ndu::JointPortfolioEpisodeV1;
    use codex_hepta_ndu::JointPortfolioError;
    use codex_hepta_ndu::ModalityPortfolioActionV1 as Action;
    use codex_hepta_ndu::ModalityPortfolioActionValueV1 as ActionValue;
    use codex_hepta_ndu::ModalityPortfolioConfigV1 as Config;
    use codex_hepta_ndu::ModalityPortfolioError as OwnerError;
    use codex_hepta_ndu::ModalityPortfolioPhaseV1 as Phase;
    use codex_hepta_ndu::ModalityPortfolioPolicyV1 as Policy;
    use codex_hepta_ndu::ModalityPortfolioSessionV1 as Session;
    use codex_hepta_ndu::PortfolioModalityV1 as Modality;
    use codex_hepta_ndu::joint_portfolio_emit_id_v1;
    use codex_hepta_ndu::joint_portfolio_refine_id_v1;
    use codex_hepta_ndu::joint_portfolio_state_id_v1;
    use codex_hepta_ndu::joint_portfolio_terminal_id_v1;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::FixedQ32;
    use codex_hepta_types::StableId;
    use pretty_assertions::assert_eq;

    fn digest(label: &str) -> Digest32 {
        Digest32::of_bytes(label.as_bytes())
    }

    fn id(label: &str) -> StableId {
        StableId::new(label).unwrap()
    }

    fn config() -> Config {
        Config {
            session_id: 71,
            q_index: 0,
            q_digest: digest("episode-objective"),
            budget_macs: 351_232,
            init_macs: 3_584,
            max_refinements: 2,
            decoder_macs: [6_656, 69_632, 53_248, 200_704],
            refine_macs: [8_704; 4],
            latent_digests: ["text", "audio", "image", "video"].map(digest),
            policy: Policy::Adaptive,
        }
    }

    fn control(units: u64) -> WorkControlV1 {
        WorkControlV1::new(/*max_duration_millis*/ 60_000, units)
            .unwrap()
            .0
    }

    fn refined(owner: &Session, modality: Modality) -> Session {
        let mut next = owner.clone();
        let before = owner.snapshot();
        let values = owner.action_specs().unwrap().map(|spec| ActionValue {
            action: spec.action,
            value: if spec.action == Action::Refine(modality) {
                1.0
            } else {
                0.0
            },
            cost_macs: spec.cost_macs,
        });
        next.choose(
            before.session_id,
            before.version,
            before.joint_digest(),
            &values,
        )
        .unwrap();
        let pending = next.snapshot();
        let mut latents = pending.latent_digests;
        latents[modality as usize] = digest(&format!("fixture-{modality:?}-{}", pending.version));
        next.confirm_refinement(pending.session_id, pending.version, modality, latents)
            .unwrap();
        next
    }

    fn fixture(last_supported_depth: usize) -> (JointWorldModelV1, FrozenJointEntropicTargetV1) {
        let context = digest("immutable-generator-and-conditioning");
        let contract = digest("joint-net-utility");
        let terminal = joint_portfolio_terminal_id_v1(contract).unwrap();
        let mut values = BTreeMap::from([(terminal.clone(), 0.0)]);
        let mut samples = Vec::new();
        let mut owner = Session::new(config()).unwrap();
        for depth in 0..=last_supported_depth {
            let state_id = joint_portfolio_state_id_v1(&owner, context).unwrap();
            let mut rows = Vec::new();
            for spec in owner
                .action_specs()
                .unwrap()
                .into_iter()
                .filter(|s| s.eligible)
            {
                match spec.action {
                    Action::Emit => {
                        for reward in [depth as i64, depth as i64 + 2] {
                            rows.push((
                                joint_portfolio_emit_id_v1().unwrap(),
                                terminal.clone(),
                                reward * FixedQ32::ONE.raw() / 4,
                            ));
                        }
                    }
                    Action::Refine(modality) => {
                        let next = refined(&owner, modality);
                        let next_id = joint_portfolio_state_id_v1(&next, context).unwrap();
                        // Supplied frozen continuation tests the composition
                        // contract; it is not an optimality or fitting result.
                        values.insert(
                            next_id.clone(),
                            if modality == Modality::Audio {
                                0.75
                            } else {
                                -0.5
                            },
                        );
                        rows.push((joint_portfolio_refine_id_v1(modality).unwrap(), next_id, 0));
                    }
                }
            }
            for (action_id, next_state_id, reward) in rows {
                let label = format!("sample-{}", samples.len());
                samples.push(WorldModelSampleV1 {
                    sample_id: id(&label),
                    state_id: state_id.clone(),
                    action_id,
                    next_state_id,
                    outcome: FixedQ32::from_raw(reward),
                    evidence_digest: digest(&label),
                });
            }
            if depth < last_supported_depth {
                owner = refined(&owner, Modality::Audio);
            }
        }
        let model =
            fit_joint_transition_model(id("episode-model"), digest("episode-dataset"), samples)
                .unwrap();
        let target = FrozenJointEntropicTargetV1::new(
            id("episode-target"),
            contract,
            /*eta*/ 1.25,
            values.into_iter().collect(),
        )
        .unwrap();
        (model, target)
    }

    fn episode(last_supported_depth: usize) -> JointPortfolioEpisodeV1 {
        let (model, target) = fixture(last_supported_depth);
        JointPortfolioEpisodeV1::new(
            config(),
            model,
            target,
            digest("immutable-generator-and-conditioning"),
        )
        .unwrap()
    }

    #[test]
    fn frozen_identity_survives_two_refinement_acks_and_final_output_confirmation() {
        let mut episode = episode(/*last_supported_depth*/ 2);
        let frozen = episode.frozen_identity();
        let mut reference = Session::new(config()).unwrap();
        for _ in 0..2 {
            let decision = episode.choose_joint_emit(&control(/*units*/ 18)).unwrap();
            assert_eq!(decision.selected.action, Action::Refine(Modality::Audio));
            assert_eq!(
                (decision.model_digest, decision.target_digest),
                (frozen.model_digest, frozen.target_digest)
            );
            assert!(decision.after.remaining_macs >= 330_240);
            let pending = episode.snapshot();
            assert_eq!(
                episode.choose_joint_emit(&control(/*units*/ 18)),
                Err(JointEmissionError::Portfolio(JointPortfolioError::Owner(
                    OwnerError::PendingExecution
                )))
            );
            assert_eq!(episode.snapshot(), pending);
            reference = refined(&reference, Modality::Audio);
            let actual_latents = reference.snapshot().latent_digests;
            let mut wrong_latents = actual_latents;
            wrong_latents[0] = digest("unrelated-text-change");
            assert_eq!(
                episode.confirm_refinement(
                    pending.session_id,
                    pending.version,
                    Modality::Audio,
                    wrong_latents
                ),
                Err(OwnerError::UnrelatedLatentChanged)
            );
            assert_eq!(episode.snapshot(), pending);
            episode
                .confirm_refinement(
                    pending.session_id,
                    pending.version,
                    Modality::Audio,
                    actual_latents,
                )
                .unwrap();
            assert_eq!(episode.snapshot(), reference.snapshot());
            assert_eq!(episode.frozen_identity(), frozen);
        }
        let decision = episode.choose_joint_emit(&control(/*units*/ 6)).unwrap();
        assert_eq!(decision.selected.action, Action::Emit);
        let pending = episode.snapshot();
        assert_eq!(
            (
                pending.remaining_macs,
                pending.phase,
                episode.output_digests()
            ),
            (0, Phase::AwaitOutputs, None)
        );
        let outputs = [
            "decoded-text",
            "decoded-audio",
            "decoded-image",
            "decoded-video",
        ]
        .map(digest);
        assert_eq!(
            episode.confirm_emission(
                pending.session_id,
                pending.version - 1,
                pending.joint_digest(),
                outputs
            ),
            Err(OwnerError::SnapshotMismatch)
        );
        assert_eq!(episode.snapshot(), pending);
        assert_eq!(
            episode.confirm_emission(
                pending.session_id,
                pending.version,
                pending.joint_digest(),
                [Digest32::ZERO; 4]
            ),
            Err(OwnerError::InvalidOutputs)
        );
        assert_eq!(episode.snapshot(), pending);
        episode
            .confirm_emission(
                pending.session_id,
                pending.version,
                pending.joint_digest(),
                outputs,
            )
            .unwrap();
        assert_eq!(
            (
                episode.snapshot().phase,
                episode.output_digests(),
                episode.frozen_identity()
            ),
            (Phase::Sealed, Some(outputs), frozen)
        );
    }

    #[test]
    fn estimation_failures_and_cancellation_do_not_advance_or_charge_the_episode() {
        let mut episode = episode(/*last_supported_depth*/ 2);
        let before = (
            episode.snapshot(),
            episode.output_digests(),
            episode.frozen_identity(),
        );
        assert_eq!(
            episode.choose_joint_emit(&control(/*units*/ 12)),
            Err(JointEmissionError::Portfolio(
                JointPortfolioError::Estimation(JointActionTableError::WorkControl(
                    WorkControlError::OperationBudgetExceeded
                ))
            ))
        );
        let (cancelled, cancellation) = WorkControlV1::new(
            /*max_duration_millis*/ 60_000, /*max_operations*/ 18,
        )
        .unwrap();
        cancellation.cancel();
        assert_eq!(
            episode.choose_joint_emit(&cancelled),
            Err(JointEmissionError::Portfolio(
                JointPortfolioError::WorkControl(WorkControlError::Cancelled)
            ))
        );
        assert_eq!(
            (
                episode.snapshot(),
                episode.output_digests(),
                episode.frozen_identity()
            ),
            before
        );
    }

    #[test]
    fn unsupported_acknowledged_successor_does_not_rebind_the_frozen_model() {
        let mut episode = episode(/*last_supported_depth*/ 0);
        let frozen = episode.frozen_identity();
        episode.choose_joint_emit(&control(/*units*/ 18)).unwrap();
        let pending = episode.snapshot();
        let next = refined(&Session::new(config()).unwrap(), Modality::Audio);
        episode
            .confirm_refinement(
                pending.session_id,
                pending.version,
                Modality::Audio,
                next.snapshot().latent_digests,
            )
            .unwrap();
        let before = episode.snapshot();
        assert_eq!(
            episode.choose_joint_emit(&control(/*units*/ 18)),
            Err(JointEmissionError::Portfolio(
                JointPortfolioError::Estimation(JointActionTableError::WorldModel(
                    WorldModelError::UnsupportedStateAction
                ))
            ))
        );
        assert_eq!(
            (
                episode.snapshot(),
                episode.frozen_identity(),
                episode.output_digests()
            ),
            (before, frozen, None)
        );
    }
}
