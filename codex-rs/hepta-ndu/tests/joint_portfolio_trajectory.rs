//! Finite neural-forward integration fixture. Four scalar decoded channels are
//! synthetic, not natural media. The reference exhausts all two-step branches;
//! runtime confirmation hashes only the separately executed selected forward.

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
    use codex_hepta_bellman_operator::WorkControlV1;
    use codex_hepta_bellman_operator::WorldModelSampleV1;
    use codex_hepta_bellman_operator::fit_joint_transition_model;
    use codex_hepta_ndu::JointPortfolioValuatorV1;
    use codex_hepta_ndu::ModalityPortfolioActionV1 as Action;
    use codex_hepta_ndu::ModalityPortfolioActionValueV1 as ActionValue;
    use codex_hepta_ndu::ModalityPortfolioConfigV1 as Config;
    use codex_hepta_ndu::ModalityPortfolioPhaseV1 as Phase;
    use codex_hepta_ndu::ModalityPortfolioPolicyV1 as Policy;
    use codex_hepta_ndu::ModalityPortfolioSessionV1 as Session;
    use codex_hepta_ndu::PortfolioEmitValueV1;
    use codex_hepta_ndu::PortfolioModalityV1 as Modality;
    use codex_hepta_ndu::joint_portfolio_refine_id_v1;
    use codex_hepta_ndu::joint_portfolio_state_id_v1;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::FixedQ32;
    use codex_hepta_types::StableId;
    use pretty_assertions::assert_eq;

    const ETA: f64 = 1.75;
    const FEE: f64 = 1.0 / 64.0;
    const MODALITIES: [Modality; 4] = [
        Modality::Text,
        Modality::Audio,
        Modality::Image,
        Modality::Video,
    ];

    #[derive(Clone)]
    struct ForwardState {
        owner: Session,
        latent: [f64; 4],
        condition: f64,
        context: Digest32,
    }

    fn digest(bytes: &[u8]) -> Digest32 {
        Digest32::of_bytes(bytes)
    }

    fn id(text: &str) -> StableId {
        StableId::new(text).unwrap()
    }

    fn latent_hashes(latent: [f64; 4]) -> [Digest32; 4] {
        latent.map(|value| digest(&value.to_bits().to_be_bytes()))
    }

    fn encoded(condition: f64) -> ForwardState {
        // A condition supplied by the input request, not a held-out target label.
        let h = (0.8 * condition + 0.2 * condition.powi(2)).tanh();
        let latent = std::array::from_fn(|m| ((0.4 + 0.1 * m as f64) * h - 0.3).tanh());
        let mut context_bytes = b"finite-tanh-encoder-refiner-decoder-binary-noise-v1\0".to_vec();
        context_bytes.extend_from_slice(&condition.to_bits().to_be_bytes());
        let context = digest(&context_bytes);
        ForwardState {
            owner: Session::new(Config {
                session_id: 41,
                q_index: 0,
                q_digest: digest(b"joint fixture objective v1"),
                budget_macs: 351_232,
                init_macs: 3_584,
                max_refinements: 2,
                decoder_macs: [6_656, 69_632, 53_248, 200_704],
                refine_macs: [8_704; 4],
                latent_digests: latent_hashes(latent),
                policy: Policy::Adaptive,
            })
            .unwrap(),
            latent,
            condition,
            context,
        }
    }

    fn outputs(state: &ForwardState) -> [f64; 4] {
        std::array::from_fn(|m| (1.2 * state.latent[m] + 0.03 * m as f64).tanh())
    }

    fn terminal(state: &ForwardState) -> f64 {
        let y = outputs(state);
        let error = y.iter().map(|v| (v - state.condition).powi(2)).sum::<f64>() / 4.0;
        let mut disagreement = 0.0;
        for a in 0..4 {
            for b in (a + 1)..4 {
                disagreement += (y[a] - y[b]).powi(2) / 6.0;
            }
        }
        -error - 0.2 * disagreement
    }

    fn execute_refinement(state: &mut ForwardState, modality: Modality, noise: f64) {
        let index = modality as usize;
        state.latent[index] = (0.3 * state.latent[index]
            + 1.2 * state.condition
            + 0.1 * state.latent.iter().sum::<f64>() / 4.0
            + 0.08 * noise)
            .tanh();
        let pending = state.owner.snapshot();
        state
            .owner
            .confirm_refinement(
                pending.session_id,
                pending.version,
                modality,
                latent_hashes(state.latent),
            )
            .unwrap();
    }

    fn hypothetical(state: &ForwardState, modality: Modality, noise: f64) -> ForwardState {
        let mut next = state.clone();
        let specs = next.owner.action_specs().unwrap();
        let table = specs.map(|spec| ActionValue {
            action: spec.action,
            cost_macs: spec.cost_macs,
            value: if spec.action == Action::Refine(modality) {
                1.0
            } else {
                0.0
            },
        });
        let before = next.owner.snapshot();
        next.owner
            .choose(
                before.session_id,
                before.version,
                before.joint_digest(),
                &table,
            )
            .unwrap();
        execute_refinement(&mut next, modality, noise);
        next
    }

    fn reference(
        state: &ForwardState,
        values: &mut BTreeMap<StableId, f64>,
        samples: &mut Vec<WorldModelSampleV1>,
    ) -> f64 {
        let state_id = joint_portfolio_state_id_v1(&state.owner, state.context).unwrap();
        let mut best = terminal(state);
        if state.owner.snapshot().total_refinements() < 2 {
            for modality in MODALITIES {
                let mut exponents = [0.0; 2];
                for (index, noise) in [-1.0, 1.0].into_iter().enumerate() {
                    let next = hypothetical(state, modality, noise);
                    let continuation = reference(&next, values, samples);
                    exponents[index] = (-ETA * (-FEE + continuation)).exp();
                    let sample_name = format!("forward-sample-{}", samples.len());
                    samples.push(WorldModelSampleV1 {
                        sample_id: id(&sample_name),
                        state_id: state_id.clone(),
                        action_id: joint_portfolio_refine_id_v1(modality).unwrap(),
                        next_state_id: joint_portfolio_state_id_v1(&next.owner, next.context)
                            .unwrap(),
                        outcome: FixedQ32::from_raw(-FixedQ32::ONE.raw() / 64),
                        evidence_digest: digest(sample_name.as_bytes()),
                    });
                }
                let value = -((exponents[0] + exponents[1]) / 2.0).ln() / ETA;
                if value > best + 1e-12 {
                    best = value;
                }
            }
        }
        values.insert(state_id, best);
        best
    }

    #[test]
    fn encoded_joint_forward_reaches_sealed_outputs_on_every_noise_path() {
        let mut total_refinements = 0;
        let mut observed_modalities = [false; 4];
        for condition in [-0.7, -0.2, 0.25, 0.75] {
            let initial = encoded(condition);
            let mut values = BTreeMap::new();
            let mut samples = Vec::new();
            reference(&initial, &mut values, &mut samples);
            let model = fit_joint_transition_model(
                id("neural-fixture"),
                digest(b"enumerated-forward-v1"),
                samples,
            )
            .unwrap();
            let target = FrozenJointEntropicTargetV1::new(
                id("exact-finite-continuation"),
                digest(b"net-joint-units"),
                ETA,
                values.iter().map(|(s, v)| (s.clone(), *v)).collect(),
            )
            .unwrap();
            let target_digest = target.digest();
            let valuator = JointPortfolioValuatorV1::new(
                model,
                target,
                /*objective_index*/ 0,
                digest(b"joint fixture objective v1"),
            )
            .unwrap();
            for noises in [[-1.0, -1.0], [-1.0, 1.0], [1.0, -1.0], [1.0, 1.0]] {
                let mut state = initial.clone();
                let (work, _) = WorkControlV1::new(
                    /*max_duration_millis*/ 60_000, /*max_operations*/ 24,
                )
                .unwrap();
                for noise in noises.into_iter().map(Some).chain(std::iter::once(None)) {
                    let state_id =
                        joint_portfolio_state_id_v1(&state.owner, state.context).unwrap();
                    let emit = PortfolioEmitValueV1 {
                        snapshot: state.owner.snapshot(),
                        generation_context: state.context,
                        value: terminal(&state),
                        source_digest: digest(b"executed decoder criterion"),
                        contract_digest: digest(b"net-joint-units"),
                        target_digest,
                    };
                    let decision = valuator.choose(&mut state.owner, emit, &work).unwrap();
                    assert!((decision.selected.value - values[&state_id]).abs() < 1e-12);
                    match decision.selected.action {
                        Action::Emit => {
                            let actual_outputs = latent_hashes(outputs(&state));
                            let pending = state.owner.snapshot();
                            state
                                .owner
                                .confirm_emission(
                                    pending.session_id,
                                    pending.version,
                                    pending.joint_digest(),
                                    actual_outputs,
                                )
                                .unwrap();
                            assert_eq!(state.owner.output_digests(), Some(actual_outputs));
                            break;
                        }
                        Action::Refine(modality) => {
                            let Some(noise) = noise else {
                                panic!("a third refinement is ineligible");
                            };
                            observed_modalities[modality as usize] = true;
                            execute_refinement(&mut state, modality, noise);
                            total_refinements += 1;
                        }
                    }
                }
                assert_eq!(state.owner.snapshot().phase, Phase::Sealed);
            }
        }
        assert!(total_refinements > 0);
        assert!(
            observed_modalities
                .into_iter()
                .filter(|observed| *observed)
                .count()
                >= 2
        );
    }
}
