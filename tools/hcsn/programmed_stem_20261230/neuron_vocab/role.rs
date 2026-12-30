fn verified<T, E: std::fmt::Debug>(r: Result<T, E>) -> T {
    r.unwrap()
}
fn tag(s: &str) -> Digest32 {
    digest(s.as_bytes())
}
fn scope(run: &str) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("agent"),
        cell_id: id("cell"),
        run_id: id(run),
        principal_digest: tag("principal"),
    }
}

fn describe<K: CellKernelV1>(
    base: &CellDefinitionV1<K>,
    role: CellRoleV1,
    window: Digest32,
) -> (CellDefinitionV2, CellRoleMetricProfileV1) {
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        tag("objective"),
        tag("direct.symbol.agreement"),
        tag("mechanism.only.no.qualification"),
        window,
    );
    let cap = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: tag("paired.vocab.two.by.nine.q24.v1"),
        output_schema_digest: tag("advisory.base16.limb.v1"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: tag("inputs"),
        output_port_digest: tag("outputs"),
        termination_port_digest: tag("terminal"),
        owner_module: id("proposal"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: tag("budget"),
        evaluation_profile_digest: verified(profile.content_digest()),
        authority: AuthorityPosture::DENY_ALL,
    };
    let typed = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope("read-window").digest(),
        lineage_digest: Digest32::of_parts(&[b"vocab.generation", base.bundle_digest.as_array()]),
        role,
        owner_module: cap.owner_module.clone(),
        capability_profile: cap,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: tag("abi"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("observer"),
        authority: AuthorityPosture::DENY_ALL,
    };
    (typed, profile)
}

type TypedCell = CellDefinitionV1<CellRoleKernelV1<SparseConfig>>;
type Owner = CellPartitionOwnerV1<CellRoleKernelV1<SparseConfig>>;
fn create_cell(
    native: SparseConfig,
    cfg: NeuronRuntimeConfigV1,
    window: Digest32,
) -> (TypedCell, Owner) {
    let base = CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: cfg.model_manifest_digest,
        state_schema_digest: tag("research.vocab.sparse.v1"),
        runtime: cfg,
        native,
        candidates: (0..17)
            .map(|i| CellCandidateV1 {
                candidate_id: id(&format!("limb-{i}")),
                activation_index: i,
                kind: if i == 16 {
                    CellCandidateKindV1::Abstain
                } else {
                    CellCandidateKindV1::SlowPath
                },
            })
            .collect(),
        max_input_bytes: 1024,
        max_queue_age_micros: 1_000_000,
        max_resident_bytes: 1 << 20,
    };
    let location = scope("read-window");
    let (typed, profile) = describe(&base, CellRoleV1::MemoryRead, window);
    assert!(
        base.clone()
            .bind_role(
                CellFamilyV1::Control,
                &location,
                typed.clone(),
                profile.clone()
            )
            .is_err()
    );
    let def = base
        .bind_role(CellFamilyV1::Memory, &location, typed, profile)
        .unwrap();
    let mut owner = Owner::new(1, 2050).unwrap();
    owner.admit(location, &def, window, 1).unwrap();
    (def, owner)
}

struct Link<'a>(&'a NeuronRuntimeOutputV1);
impl Link<'_> {
    fn stamp(&self) -> Vec<u8> {
        let r = self.0;
        assert_eq!(r.signal.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(r.tick.abstain, r.signal.abstain);
        let mut stamp = vec![u8::from(r.tick.abstain)];
        stamp.extend_from_slice(r.tick.checkpoint_after.as_array());
        stamp.extend_from_slice(r.tick.activation_digest.as_array());
        stamp.extend_from_slice(&r.tick.confidence_ppm.to_le_bytes());
        stamp.extend_from_slice(&r.tick.ood_ppm.to_le_bytes());
        stamp
    }
}
impl CellInputEncoderV1 for Link<'_> {
    fn encode(
        &self,
        r: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let stamp = self.stamp();
        if r.observation.len() != 18 * 8 + stamp.len() || !r.observation.ends_with(&stamp) {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let x = r.observation[..18 * 8]
            .chunks_exact(8)
            .map(|b| i64::from_le_bytes(b.try_into().unwrap()))
            .collect();
        Ok(CellEncodedInputV1 {
            feature_vector_q24: x,
            encoder_digest: r.encoder_digest,
            consumed_bytes: r.observation.len(),
            truncated_bytes: 0,
        })
    }
}
fn commit_one(
    def: &TypedCell,
    owner: &mut Owner,
    head: &mut Local<'_>,
    window: Digest32,
    n: u64,
    features: &[i64],
    tick: &NeuronRuntimeOutputV1,
) -> usize {
    let link = Link(tick);
    let encoder = CellRoleEncoderV1(&link);
    let mut observation: Vec<_> = features.iter().flat_map(|v| v.to_le_bytes()).collect();
    observation.extend(link.stamp());
    let start = Instant::now();
    let now = || n * 20_000_000 + start.elapsed().as_micros() as u64;
    let input = CellStepInputV1 {
        operation_id: id(&format!("step.{n}")),
        scope: scope("read-window"),
        source_frontier: window,
        objective_digest: tag("objective"),
        ndu_snapshot_digest: tag("no.online.update"),
        monotonic_micros: now(),
        deadline_micros: n * 20_000_000 + 10_000_000,
        observation,
        candidates: def
            .candidates
            .iter()
            .map(|c| CellCandidateMaskV1 {
                candidate_id: c.candidate_id.clone(),
                allowed: c.kind == CellCandidateKindV1::Abstain
                    || (!tick.signal.abstain && tick.signal.signals_q24[c.activation_index] > 0),
            })
            .collect(),
    };
    if n == 3 {
        let mut damaged = input.clone();
        *damaged.observation.last_mut().unwrap() ^= 1;
        assert!(matches!(
            prepare_cell_step(def, owner, &encoder, damaged, now()),
            Err(CellExecutionError::EncodingMismatch)
        ));
        assert!(def.role_evidence_digest(owner, &input, window).is_err());
    }
    let prepared = prepare_cell_step(def, owner, &encoder, input.clone(), now()).unwrap();
    let inferred = infer_cell_with_clock(prepared, owner, head, now).unwrap();
    let proposal = decide_cell(inferred, now()).unwrap();
    let r = commit_cell_step(owner, proposal, now()).unwrap();
    assert!(!r.authority.grants_any() && !r.deadline_exceeded);
    assert_eq!(
        (r.confidence_ppm, r.ood_ppm),
        (tick.tick.confidence_ppm, tick.tick.ood_ppm)
    );
    match enter_cell_step(def, owner, &encoder, input.clone(), now()).unwrap() {
        CellStepEntryV1::Replayed(receipt) => assert_eq!(*receipt, r),
        _ => panic!("unexpected repeat"),
    }
    let selected = def
        .candidates
        .iter()
        .position(|c| c.candidate_id == r.selected_candidate)
        .unwrap();
    if selected < 16 {
        assert!(!tick.tick.abstain);
        assert_eq!(tick.tick.active_indices, vec![selected as u32]);
        assert!(
            !def.role_evidence_digest(owner, &input, window)
                .unwrap()
                .is_zero()
        );
    }
    selected
}
