use pretty_assertions::assert_eq;

use super::*;

fn config(policy: PolicyV1) -> ConfigV1 {
    ConfigV1 {
        session_id: 7,
        q_index: 2,
        q_digest: Digest32::of_bytes(b"q"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: [b"t".as_slice(), b"a", b"i", b"v"].map(Digest32::of_bytes),
        policy,
    }
}

fn table(values: [f64; 5]) -> [ActionValueV1; 5] {
    [
        ActionV1::Emit,
        ActionV1::Refine(ModalityV1::Text),
        ActionV1::Refine(ModalityV1::Audio),
        ActionV1::Refine(ModalityV1::Image),
        ActionV1::Refine(ModalityV1::Video),
    ]
    .map(|action| ActionValueV1 {
        action,
        value: values[match action {
            ActionV1::Emit => 0,
            ActionV1::Refine(m) => 1 + m as usize,
        }],
        cost_macs: if action == ActionV1::Emit {
            330_240
        } else {
            8_704
        },
    })
}

fn choose(owner: &mut SessionV1, values: [f64; 5]) -> Result<ActionValueV1, PortfolioError> {
    let s = owner.snapshot();
    owner.choose(s.session_id, s.version, s.joint_digest(), &table(values))
}

#[test]
fn native_selects_each_modality_and_requires_isolated_feedback() -> Result<(), PortfolioError> {
    for modality in [
        ModalityV1::Text,
        ModalityV1::Audio,
        ModalityV1::Image,
        ModalityV1::Video,
    ] {
        let mut owner = SessionV1::new(config(PolicyV1::Adaptive))?;
        let initial = owner.snapshot();
        let mut values = [-2.0; 5];
        values[1 + modality as usize] = -1.0;
        assert_eq!(
            choose(&mut owner, values)?.action,
            ActionV1::Refine(modality)
        );
        let pending = owner.clone();
        assert_eq!(
            choose(&mut owner, values),
            Err(PortfolioError::PendingExecution)
        );
        let mut changed = initial.latent_digests;
        changed[(modality as usize + 1) % 4] = Digest32::of_bytes(b"unselected mutation");
        assert_eq!(
            owner.confirm_refinement(/*session_id*/ 7, /*version*/ 1, modality, changed),
            Err(PortfolioError::UnrelatedLatentChanged)
        );
        assert_eq!(owner, pending);
        changed = initial.latent_digests;
        changed[modality as usize] = Digest32::of_bytes(b"actual selected update");
        owner.confirm_refinement(/*session_id*/ 7, /*version*/ 1, modality, changed)?;
        assert_eq!(
            owner.choose(
                /*session_id*/ 7,
                /*version*/ 0,
                initial.joint_digest(),
                &table(values)
            ),
            Err(PortfolioError::SnapshotMismatch)
        );
        assert_eq!(
            owner.choose(
                /*session_id*/ 7,
                /*version*/ 1,
                initial.joint_digest(),
                &table(values)
            ),
            Err(PortfolioError::SnapshotMismatch)
        );
    }
    Ok(())
}

#[test]
fn committed_plan_is_immutable_and_emission_seals() -> Result<(), PortfolioError> {
    let mut owner = SessionV1::new(config(PolicyV1::Committed(vec![ModalityV1::Audio; 2])))?;
    for version in 1..=2 {
        let before = owner.clone();
        assert_eq!(
            choose(&mut owner, [0.0, 0.0, -3.0, 4.0, 0.0]),
            Err(PortfolioError::NonZeroIneligible)
        );
        assert_eq!(owner, before);
        assert_eq!(
            choose(&mut owner, [0.0, 0.0, -3.0, 0.0, 0.0])?.action,
            ActionV1::Refine(ModalityV1::Audio)
        );
        let hashes = owner.snapshot().latent_digests;
        owner.confirm_refinement(/*session_id*/ 7, version, ModalityV1::Audio, hashes)?;
    }
    assert_eq!(
        choose(&mut owner, [-1.0, 0.0, 0.0, 0.0, 0.0])?.action,
        ActionV1::Emit
    );
    let state = owner.snapshot();
    assert_eq!(
        (state.counts, state.remaining_macs, state.version),
        ([0, 2, 0, 0], 0, 3)
    );
    let before = owner.clone();
    assert_eq!(
        owner.confirm_emission(
            /*session_id*/ 7,
            /*version*/ 3,
            state.joint_digest(),
            [Digest32::ZERO; 4]
        ),
        Err(PortfolioError::InvalidOutputs)
    );
    assert_eq!(owner, before);
    owner.confirm_emission(
        /*session_id*/ 7,
        /*version*/ 3,
        state.joint_digest(),
        state.latent_digests,
    )?;
    assert_eq!(owner.output_digests(), Some(state.latent_digests));
    assert_eq!(choose(&mut owner, [0.0; 5]), Err(PortfolioError::Sealed));
    assert_eq!(
        owner.confirm_refinement(
            /*session_id*/ 7,
            /*version*/ 3,
            ModalityV1::Audio,
            state.latent_digests
        ),
        Err(PortfolioError::Sealed)
    );
    for policy in [PolicyV1::Clean, PolicyV1::Committed(Vec::new())] {
        let mut owner = SessionV1::new(config(policy))?;
        assert_eq!(
            choose(&mut owner, [-9.0, 0.0, 0.0, 0.0, 0.0])?.action,
            ActionV1::Emit
        );
        assert_eq!(owner.snapshot().remaining_macs, 17_408);
    }
    Ok(())
}

#[test]
fn finite_complete_tables_and_order_independent_ties() -> Result<(), PortfolioError> {
    let base = SessionV1::new(config(PolicyV1::Adaptive))?;
    let s = base.snapshot();
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let mut owner = base.clone();
        assert_eq!(
            choose(&mut owner, [0.0, value, 0.0, 0.0, 0.0]),
            Err(PortfolioError::NonFiniteValue)
        );
        assert_eq!(owner, base);
    }
    for (values, expected) in [
        ([0.0, 1e-12, 0.5e-12, 0.0, 0.0], ActionV1::Emit),
        (
            [-1.0, 0.0, 1e-12, 0.0, 0.0],
            ActionV1::Refine(ModalityV1::Text),
        ),
    ] {
        for rotation in 0..5 {
            let mut owner = base.clone();
            let mut entries = table(values);
            entries.rotate_left(rotation);
            assert_eq!(
                owner
                    .choose(s.session_id, s.version, s.joint_digest(), &entries)?
                    .action,
                expected
            );
        }
    }
    let mut owner = base.clone();
    let mut entries = table([0.0; 5]);
    assert_eq!(
        owner.choose(s.session_id, s.version, s.joint_digest(), &entries[..4]),
        Err(PortfolioError::InvalidTable)
    );
    entries[2] = entries[1];
    assert_eq!(
        owner.choose(s.session_id, s.version, s.joint_digest(), &entries),
        Err(PortfolioError::InvalidTable)
    );
    entries = table([0.0; 5]);
    entries[3].cost_macs -= 1;
    assert_eq!(
        owner.choose(s.session_id, s.version, s.joint_digest(), &entries),
        Err(PortfolioError::CostMismatch)
    );
    assert_eq!(owner, base);
    Ok(())
}

#[test]
fn public_menu_and_joint_owner_follow_the_same_history() -> Result<(), PortfolioError> {
    let modes = [
        ModalityV1::Text,
        ModalityV1::Audio,
        ModalityV1::Image,
        ModalityV1::Video,
    ];
    let mut plans = vec![vec![]];
    for first in modes {
        plans.push(vec![first]);
        for second in modes {
            plans.push(vec![first, second]);
        }
    }
    for route in plans {
        let mut policies = vec![PolicyV1::Adaptive, PolicyV1::Committed(route.clone())];
        if route.is_empty() {
            policies.push(PolicyV1::Clean);
        }
        for policy in policies {
            let mut owner = SessionV1::new(config(policy.clone()))?;
            let profile = owner.profile_digest();
            for depth in 0..=route.len() {
                let expected = route
                    .get(depth)
                    .copied()
                    .map_or(ActionV1::Emit, ActionV1::Refine);
                let before = owner.clone();
                let offered = owner.eligible_actions()?;
                let menu = owner.ready_menu_v1()?;
                let actual: Vec<_> = menu
                    .iter()
                    .filter(|row| row.eligible)
                    .map(|row| (row.action, row.cost_macs))
                    .collect();
                assert_eq!(offered, actual);
                let valid: Vec<_> = table([0.0; 5])
                    .into_iter()
                    .filter(|row| {
                        if policy == PolicyV1::Adaptive {
                            depth < 2 || row.action == ActionV1::Emit
                        } else {
                            row.action == expected
                        }
                    })
                    .map(|row| (row.action, row.cost_macs))
                    .collect();
                assert_eq!(offered, valid);
                assert_eq!(owner, before);
                let mut values = [0.0; 5];
                for (index, row) in menu.iter().enumerate() {
                    assert_eq!(owner.action_cost(row.action), row.cost_macs);
                    if row.action == expected {
                        values[index] = 1.0;
                    }
                }
                let mut peer = owner.clone();
                let (selected, pending) = owner.choose_joint_v1(
                    owner.snapshot(),
                    |_, _, seen| -> Result<_, PortfolioError> {
                        assert_eq!(*seen, menu);
                        Ok(table(values))
                    },
                )?;
                assert_eq!(choose(&mut peer, values)?, selected);
                assert_eq!(selected.action, expected);
                assert_eq!(owner, peer);
                assert_eq!(owner.snapshot(), pending);
                assert_eq!(
                    owner.eligible_actions(),
                    Err(PortfolioError::PendingExecution)
                );
                assert_eq!(owner.ready_menu_v1(), Err(PortfolioError::PendingExecution));
                match expected {
                    ActionV1::Refine(mode) => {
                        let mut hashes = pending.latent_digests;
                        hashes[mode as usize] = Digest32::of_bytes(&[mode as u8, depth as u8]);
                        owner.confirm_refinement(
                            pending.session_id,
                            pending.version,
                            mode,
                            hashes,
                        )?;
                    }
                    ActionV1::Emit => {
                        owner.confirm_emission(
                            pending.session_id,
                            pending.version,
                            pending.joint_digest(),
                            [Digest32::of_bytes(b"test output"); 4],
                        )?;
                        assert_eq!(owner.eligible_actions(), Err(PortfolioError::Sealed));
                        assert_eq!(owner.ready_menu_v1(), Err(PortfolioError::Sealed));
                    }
                }
                assert_eq!(owner.profile_digest(), profile);
            }
        }
    }
    Ok(())
}
