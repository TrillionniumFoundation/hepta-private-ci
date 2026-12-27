//! Finite neural-forward integration fixture. Four scalar decoded channels are
//! synthetic, not natural media. The reference exhausts all two-step branches;
//! runtime confirmation hashes only the separately executed selected forward.

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use codex_hepta_bellman_operator::FrozenJointEntropicTargetV1;
    use codex_hepta_bellman_operator::JointFiniteHorizonPlanV1;
    use codex_hepta_bellman_operator::JointFiniteHorizonStageV1;
    use codex_hepta_bellman_operator::JointFiniteStateActionsV1;
    use codex_hepta_bellman_operator::JointWorldModelV1;
    use codex_hepta_bellman_operator::WorkControlV1;
    use codex_hepta_bellman_operator::WorldModelSampleV1;
    use codex_hepta_bellman_operator::fit_joint_transition_model;
    use codex_hepta_bellman_operator::solve_joint_finite_horizon_controlled_v1;
    use codex_hepta_ndu::JointPortfolioValuatorV1;
    use codex_hepta_ndu::ModalityPortfolioActionV1 as Action;
    use codex_hepta_ndu::ModalityPortfolioActionValueV1 as ActionValue;
    use codex_hepta_ndu::ModalityPortfolioConfigV1 as Config;
    use codex_hepta_ndu::ModalityPortfolioPhaseV1 as Phase;
    use codex_hepta_ndu::ModalityPortfolioPolicyV1 as Policy;
    use codex_hepta_ndu::ModalityPortfolioSessionV1 as Session;
    use codex_hepta_ndu::PortfolioEmitValueV1;
    use codex_hepta_ndu::PortfolioJointContextV1;
    use codex_hepta_ndu::PortfolioModalityV1 as Modality;
    use codex_hepta_ndu::joint_portfolio_emit_id_v1;
    use codex_hepta_ndu::joint_portfolio_refine_id_v1;
    use codex_hepta_ndu::joint_portfolio_state_id_v1;
    use codex_hepta_ndu::joint_portfolio_terminal_id_v1;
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
        quality(state.condition, outputs(state))
    }

    fn quality(condition: f64, y: [f64; 4]) -> f64 {
        let error = y.iter().map(|v| (v - condition).powi(2)).sum::<f64>() / 4.0;
        let mut disagreement = 0.0;
        for a in 0..4 {
            for b in (a + 1)..4 {
                disagreement += (y[a] - y[b]).powi(2) / 6.0;
            }
        }
        -error - 0.2 * disagreement
    }

    fn quantized_terminal(state: &ForwardState) -> f64 {
        quantize(terminal(state))
    }

    fn quantize(value: f64) -> f64 {
        assert!((-1.0..=1.0).contains(&value));
        let scale = FixedQ32::ONE.raw() as f64;
        (value * scale).round() / scale
    }

    fn action_id(action: Action) -> StableId {
        match action {
            Action::Emit => joint_portfolio_emit_id_v1().unwrap(),
            Action::Refine(modality) => joint_portfolio_refine_id_v1(modality).unwrap(),
        }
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
        payoff: fn(&ForwardState) -> f64,
    ) -> f64 {
        let state_id = joint_portfolio_state_id_v1(&state.owner, state.context).unwrap();
        let mut best = payoff(state);
        if state.owner.snapshot().total_refinements() < 2 {
            for modality in MODALITIES {
                let mut exponents = [0.0; 2];
                for (index, noise) in [-1.0, 1.0].into_iter().enumerate() {
                    let next = hypothetical(state, modality, noise);
                    let continuation = reference(&next, values, samples, payoff);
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

    // Build laws by actual forward enumeration, without computing any Q/V.
    // Emit earns its Q32 terminal quality once; later absorption earns zero.
    fn finite_forward_laws(
        initial: &ForwardState,
        terminal_id: &StableId,
    ) -> (Vec<JointWorldModelV1>, Vec<Vec<JointFiniteStateActionsV1>>) {
        let initial_id = joint_portfolio_state_id_v1(&initial.owner, initial.context).unwrap();
        let mut live = BTreeMap::from([(initial_id, initial.clone())]);
        let mut models = Vec::new();
        let mut layers = Vec::new();
        for stage_index in 0..3 {
            let mut next_live = BTreeMap::new();
            let mut declarations = Vec::new();
            let mut samples = Vec::new();
            for (state_id, state) in &live {
                let mut actions = Vec::new();
                for spec in state
                    .owner
                    .action_specs()
                    .unwrap()
                    .into_iter()
                    .filter(|s| s.eligible)
                {
                    let action = action_id(spec.action);
                    actions.push(action.clone());
                    let branches = match spec.action {
                        Action::Emit => vec![(
                            terminal_id.clone(),
                            FixedQ32::from_raw(
                                (quantized_terminal(state) * FixedQ32::ONE.raw() as f64) as i64,
                            ),
                        )],
                        Action::Refine(modality) => [-1.0, 1.0]
                            .into_iter()
                            .map(|noise| {
                                let next = hypothetical(state, modality, noise);
                                let successor =
                                    joint_portfolio_state_id_v1(&next.owner, next.context).unwrap();
                                next_live.entry(successor.clone()).or_insert(next);
                                (successor, FixedQ32::from_raw(-FixedQ32::ONE.raw() / 64))
                            })
                            .collect(),
                    };
                    for (next_state_id, outcome) in branches {
                        let sample_name = format!("full-tree-{stage_index}-{}", samples.len());
                        samples.push(WorldModelSampleV1 {
                            sample_id: id(&sample_name),
                            state_id: state_id.clone(),
                            action_id: action.clone(),
                            next_state_id,
                            outcome,
                            evidence_digest: digest(sample_name.as_bytes()),
                        });
                    }
                }
                declarations.push(JointFiniteStateActionsV1 {
                    state_id: state_id.clone(),
                    actions,
                });
            }
            if stage_index > 0 {
                let hold = id("mp1-absorbing-hold-v1");
                declarations.push(JointFiniteStateActionsV1 {
                    state_id: terminal_id.clone(),
                    actions: vec![hold.clone()],
                });
                let sample_name = format!("absorbing-{stage_index}");
                samples.push(WorldModelSampleV1 {
                    sample_id: id(&sample_name),
                    state_id: terminal_id.clone(),
                    action_id: hold,
                    next_state_id: terminal_id.clone(),
                    outcome: FixedQ32::ZERO,
                    evidence_digest: digest(sample_name.as_bytes()),
                });
            }
            models.push(
                fit_joint_transition_model(
                    id(&format!("finite-forward-stage-{stage_index}")),
                    digest(format!("{}-stage-{stage_index}", initial.context).as_bytes()),
                    samples,
                )
                .unwrap(),
            );
            layers.push(declarations);
            live = next_live;
        }
        assert!(live.is_empty());
        (models, layers)
    }

    #[test]
    fn encoded_joint_forward_reaches_sealed_outputs_on_every_noise_path() {
        let mut total_refinements = 0;
        let mut observed_modalities = [false; 4];
        for condition in [-0.7, -0.2, 0.25, 0.75] {
            let initial = encoded(condition);
            let mut values = BTreeMap::new();
            let mut samples = Vec::new();
            reference(&initial, &mut values, &mut samples, terminal);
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

    #[test]
    fn planned_continuations_drive_actual_mp1_forwards_and_match_independent_paths() {
        let contract = digest(b"q32-terminal-quality-net-refinement-fee-once-v1");
        let terminal_id = joint_portfolio_terminal_id_v1(contract).unwrap();
        let mut strict_refinement_choices = 0;
        let mut emitted_paths = 0;
        for condition in [-0.7, -0.2, 0.25, 0.75] {
            let initial = encoded(condition);
            let mut oracle = BTreeMap::new();
            let mut oracle_samples = Vec::new();
            let oracle_root = reference(
                &initial,
                &mut oracle,
                &mut oracle_samples,
                quantized_terminal,
            );
            let (models, declarations) = finite_forward_laws(&initial, &terminal_id);
            let plan = JointFiniteHorizonPlanV1 {
                plan_id: id("finite-mp1-forward-plan"),
                contract_digest: contract,
                eta: ETA,
                stages: models
                    .iter()
                    .zip(declarations)
                    .map(|(model, states)| JointFiniteHorizonStageV1 { model, states })
                    .collect(),
                terminal_values: vec![(terminal_id.clone(), 0.0)],
            };
            let (work, _) = WorkControlV1::new(
                /*max_duration_millis*/ 60_000, /*max_operations*/ 10_000,
            )
            .unwrap();
            let receipt = solve_joint_finite_horizon_controlled_v1(&plan, &work).unwrap();
            for layer in &receipt.stages {
                for state in &layer.states {
                    let expected = if state.state_id == terminal_id {
                        0.0
                    } else {
                        oracle[&state.state_id]
                    };
                    assert!((state.value_f64 - expected).abs() < 1e-11);
                }
            }
            // Only planner values feed these targets; oracle values are used for assertions.
            let valuators = models
                .iter()
                .enumerate()
                .map(|(depth, model)| {
                    let continuation = if depth + 1 == models.len() {
                        plan.terminal_values.clone()
                    } else {
                        receipt.stages[depth + 1]
                            .states
                            .iter()
                            .map(|state| (state.state_id.clone(), state.value_f64))
                            .collect()
                    };
                    let target = FrozenJointEntropicTargetV1::new(
                        id(&format!("planned-mp1-next-layer-{depth}")),
                        contract,
                        ETA,
                        continuation,
                    )
                    .unwrap();
                    let target_digest = target.digest();
                    let valuator = JointPortfolioValuatorV1::new(
                        model.clone(),
                        target,
                        /*objective_index*/ 0,
                        digest(b"joint fixture objective v1"),
                    )
                    .unwrap();
                    (valuator, target_digest)
                })
                .collect::<Vec<_>>();
            let mut path_moments = Vec::new();
            for noises in [[-1.0, -1.0], [-1.0, 1.0], [1.0, -1.0], [1.0, 1.0]] {
                let mut state = initial.clone();
                let mut net_utility = 0.0;
                let mut refinements = 0_u64;
                for (depth, noise) in noises
                    .into_iter()
                    .map(Some)
                    .chain(std::iter::once(None))
                    .enumerate()
                {
                    let before = state.owner.snapshot();
                    let state_id =
                        joint_portfolio_state_id_v1(&state.owner, state.context).unwrap();
                    let planned = receipt.stages[depth]
                        .states
                        .iter()
                        .find(|s| s.state_id == state_id)
                        .unwrap();
                    let scores = state
                        .owner
                        .action_specs()
                        .unwrap()
                        .into_iter()
                        .filter(|spec| spec.eligible)
                        .map(|spec| {
                            let value = match spec.action {
                                Action::Emit => quantized_terminal(&state),
                                Action::Refine(modality) => {
                                    let moment = [-1.0, 1.0]
                                        .into_iter()
                                        .map(|noise| {
                                            let next = hypothetical(&state, modality, noise);
                                            let next_id = joint_portfolio_state_id_v1(
                                                &next.owner,
                                                next.context,
                                            )
                                            .unwrap();
                                            (-ETA * (-FEE + oracle[&next_id])).exp() / 2.0
                                        })
                                        .sum::<f64>();
                                    -moment.ln() / ETA
                                }
                            };
                            (spec.action, value)
                        })
                        .collect::<Vec<_>>();
                    let mut ranked = scores.clone();
                    ranked.sort_by(|left, right| right.1.total_cmp(&left.1));
                    let context = PortfolioJointContextV1 {
                        snapshot: before,
                        generation_context: state.context,
                    };
                    let (valuator, target_digest) = &valuators[depth];
                    let decision = valuator
                        .choose_joint_emit(&mut state.owner, context, &work)
                        .unwrap();
                    assert_eq!(
                        (
                            decision.before,
                            decision.model_digest,
                            decision.target_digest
                        ),
                        (before, receipt.stages[depth].model_digest, *target_digest)
                    );
                    assert_eq!(decision.table.estimates().len(), scores.len());
                    for estimate in decision.table.estimates() {
                        let expected = scores
                            .iter()
                            .find(|(action, _)| action_id(*action) == estimate.source.action_id)
                            .unwrap()
                            .1;
                        assert!((estimate.value_f64 - expected).abs() < 1e-11);
                    }
                    assert!((planned.value_f64 - ranked[0].1).abs() < 1e-11);
                    // MP1 uses 1e-12, while the planner retains exact F64 ties.
                    // Compare actions only under a larger independently computed gap.
                    if ranked.len() == 1 || ranked[0].1 - ranked[1].1 > 1e-9 {
                        assert_eq!(
                            (decision.selected.action, planned.selected_action_id.clone()),
                            (ranked[0].0, action_id(ranked[0].0))
                        );
                        if matches!(decision.selected.action, Action::Refine(_)) {
                            strict_refinement_choices += 1;
                        }
                    }
                    assert_eq!(
                        decision.after.remaining_macs,
                        before.remaining_macs - decision.selected.cost_macs
                    );
                    match decision.selected.action {
                        Action::Refine(modality) => {
                            assert_eq!(
                                state.owner.snapshot().phase,
                                Phase::AwaitRefinement(modality)
                            );
                            net_utility -= FEE;
                            refinements += 1;
                            execute_refinement(
                                &mut state,
                                modality,
                                noise.expect("at most two refinements"),
                            );
                            assert_eq!(
                                (
                                    state.owner.snapshot().phase,
                                    state.owner.snapshot().remaining_macs,
                                    state.owner.snapshot().latent_digests
                                ),
                                (
                                    Phase::Ready,
                                    decision.after.remaining_macs,
                                    latent_hashes(state.latent)
                                )
                            );
                        }
                        Action::Emit => {
                            assert_eq!(
                                (state.owner.snapshot().phase, state.owner.output_digests()),
                                (Phase::AwaitOutputs, None)
                            );
                            let decoded = outputs(&state);
                            let actual_digests = latent_hashes(decoded);
                            net_utility += quantize(quality(state.condition, decoded));
                            let pending = state.owner.snapshot();
                            state
                                .owner
                                .confirm_emission(
                                    pending.session_id,
                                    pending.version,
                                    pending.joint_digest(),
                                    actual_digests,
                                )
                                .unwrap();
                            assert_eq!(state.owner.output_digests(), Some(actual_digests));
                            emitted_paths += 1;
                            break;
                        }
                    }
                }
                assert_eq!(
                    (
                        state.owner.snapshot().phase,
                        state.owner.snapshot().remaining_macs
                    ),
                    (
                        Phase::Sealed,
                        351_232 - 3_584 - 330_240 - 8_704 * refinements
                    )
                );
                path_moments.push((-ETA * net_utility).exp());
            }
            // These are independently executed paths, with one fee per actual refine
            // and one actual terminal quality. Unused future noise still has mass 1/4.
            let actual_root = -(path_moments.iter().sum::<f64>() / 4.0).ln() / ETA;
            assert!((actual_root - receipt.stages[0].states[0].value_f64).abs() < 1e-10);
            assert!((actual_root - oracle_root).abs() < 1e-10);
        }
        assert!(strict_refinement_choices > 0);
        assert_eq!(emitted_paths, 16);
    }
}
