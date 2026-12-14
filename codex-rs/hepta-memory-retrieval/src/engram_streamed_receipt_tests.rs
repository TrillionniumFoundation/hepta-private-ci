use super::*;

pub(super) fn indexed_fixture() -> EngramSnapshotV1 {
    let relations = [
        SynapseRelationV1::Associative,
        SynapseRelationV1::Temporal,
        SynapseRelationV1::Causal,
        SynapseRelationV1::Procedural,
        SynapseRelationV1::Predictive,
        SynapseRelationV1::Supports,
        SynapseRelationV1::Inhibitory,
        SynapseRelationV1::Contradicts,
    ];
    let mut nodes = Vec::new();
    let mut edges = Vec::new();
    let unit = FixedQ32::ONE.raw();
    for i in 0..77_usize {
        let name = format!("cell:{i:03}");
        let mut supports = vec![support(u64::try_from(i + 1).expect("record"))];
        if i % 11 == 0 {
            supports.push(support(/*number*/ 700));
            supports.sort();
        }
        let mut n = node(
            &name,
            EngramPopulationV1::ALL[i % 7],
            supports,
            FixedQ32::from_raw([0, 1, unit / 8, unit][i % 4]),
        );
        if i % 9 == 0 {
            n.confidence = ProbabilityQ32::ZERO;
        }
        nodes.push(n);
        for (j, relation) in relations.into_iter().enumerate() {
            let target = (i + 1 + j * 9) % 77;
            let w = [0, 1, -1, unit / 8, -unit / 2, unit][(i + j) % 6];
            edges.push(synapse(
                &name,
                &format!("cell:{target:03}"),
                relation,
                FixedQ32::from_raw(w),
            ));
        }
        // Multiple relations on one endpoint pair, with both directions.
        let target = (i + 1) % 77;
        let other = format!("cell:{target:03}");
        edges.push(synapse(
            &name,
            &other,
            SynapseRelationV1::Contradicts,
            FixedQ32::from_raw(1),
        ));
        edges.push(synapse(
            &other,
            &name,
            SynapseRelationV1::Contradicts,
            FixedQ32::from_raw(1),
        ));
    }
    nodes.reverse();
    edges.reverse();
    EngramSnapshotV1::new(
        cue().snapshot_key.vector_digest,
        digest("indexed:test"),
        nodes,
        edges,
    )
    .expect("mixed snapshot")
}

// Frozen flat validator used only for differential tests and timings.
impl EngramRecallReceiptV1 {
    fn flat_validate(&self) -> Result<(), EngramErrorV1> {
        if self.generation_vector_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_generation_vector"));
        }
        if self.engram_snapshot_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_snapshot"));
        }
        if self.dynamics_policy_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_policy"));
        }
        if self.settling_steps == 0 || self.settling_steps > MAX_ENGRAM_SETTLING_STEPS {
            return Err(EngramErrorV1::SettlingStepLimitExceeded);
        }
        if self.active_nodes.len() > MAX_ACTIVE_NODES {
            return Err(EngramErrorV1::ActiveNodeLimitExceeded);
        }
        if self.activation_paths.len() > MAX_ACTIVATION_PATHS {
            return Err(EngramErrorV1::ActivationPathLimitExceeded);
        }
        if self.selected_support.len() > MAX_GENERATION_BOUND_CANDIDATES {
            return Err(EngramErrorV1::PolicyBoundExceeded);
        }
        if self.contradictions.len() > MAX_ENGRAM_SYNAPSES {
            return Err(EngramErrorV1::SynapseLimitExceeded);
        }
        let mut active_ids = BTreeSet::new();
        let mut population_counts = BTreeMap::<EngramPopulationV1, usize>::new();
        let mut previous_active: Option<&ActiveEngramNodeV1> = None;
        for node in &self.active_nodes {
            if node.support.len() > MAX_GENERATION_BOUND_CANDIDATES {
                return Err(EngramErrorV1::PolicyBoundExceeded);
            }
            if node.activation <= FixedQ32::ZERO || node.activation > FixedQ32::ONE {
                return Err(EngramErrorV1::ScoreOutOfRange("active_node_activation"));
            }
            if node.support.is_empty() {
                return Err(EngramErrorV1::EmptySupport(node.node_id.to_string()));
            }
            if !strictly_sorted_unique(&node.support) {
                return Err(EngramErrorV1::NonCanonical("active_node_support"));
            }
            if !active_ids.insert(node.node_id.clone()) {
                return Err(EngramErrorV1::DuplicateNode(node.node_id.to_string()));
            }
            let population_count = population_counts.entry(node.population).or_insert(0);
            *population_count = population_count
                .checked_add(1)
                .ok_or(EngramErrorV1::Arithmetic)?;
            if *population_count > MAX_ACTIVE_PER_POPULATION {
                return Err(EngramErrorV1::ActivePopulationLimitExceeded);
            }
            if let Some(left) = previous_active {
                let ordered = left.activation > node.activation
                    || (left.activation == node.activation && left.node_id < node.node_id);
                if !ordered {
                    return Err(EngramErrorV1::NonCanonical("active_nodes"));
                }
            }
            previous_active = Some(node);
        }

        let mut path_keys = BTreeSet::new();
        let mut previous_path: Option<&EngramActivationPathV1> = None;
        for path in &self.activation_paths {
            if path.source_node_id == path.target_node_id
                || !active_ids.contains(&path.source_node_id)
                || !active_ids.contains(&path.target_node_id)
            {
                return Err(EngramErrorV1::MissingSynapseEndpoint);
            }
            if path.contribution == FixedQ32::ZERO || abs_fixed(path.contribution)? > FixedQ32::ONE
            {
                return Err(EngramErrorV1::ScoreOutOfRange(
                    "activation_path_contribution",
                ));
            }
            if path.relation.negative() && path.contribution > FixedQ32::ZERO {
                return Err(EngramErrorV1::NonCanonical("activation_path_sign"));
            }
            if !path_keys.insert((
                path.source_node_id.clone(),
                path.target_node_id.clone(),
                path.relation,
            )) {
                return Err(EngramErrorV1::DuplicateSynapse);
            }
            if let Some(left) = previous_path
                && !activation_path_before(left, path)
            {
                return Err(EngramErrorV1::NonCanonical("activation_paths"));
            }
            previous_path = Some(path);
        }

        if !strictly_sorted_unique(&self.selected_support) {
            return Err(EngramErrorV1::NonCanonical("selected_support"));
        }
        if self.selected_support.iter().any(|support| {
            !self
                .active_nodes
                .iter()
                .any(|node| node.support.binary_search(support).is_ok())
        }) {
            return Err(EngramErrorV1::NonCanonical("selected_support"));
        }
        if !strictly_sorted_unique(&self.contradictions) {
            return Err(EngramErrorV1::NonCanonical("contradictions"));
        }
        if self.contradictions.iter().any(|contradiction| {
            contradiction.left_node_id >= contradiction.right_node_id
                || !active_ids.contains(&contradiction.left_node_id)
                || !active_ids.contains(&contradiction.right_node_id)
        }) {
            return Err(EngramErrorV1::NonCanonical("contradictions"));
        }
        if self.authority.grants_any() {
            return Err(EngramErrorV1::AuthorityGranted);
        }
        self.resources.validate()?;
        if usize::try_from(self.resources.traversed_synapses).unwrap_or(0)
            < self.activation_paths.len().max(self.contradictions.len())
            || self.resources.settling_steps != self.settling_steps
            || usize::try_from(self.resources.active_nodes).unwrap_or(usize::MAX)
                != self.active_nodes.len()
            || usize::try_from(self.resources.expanded_nodes).unwrap_or(0) < self.active_nodes.len()
            || usize::try_from(self.resources.candidate_records).unwrap_or(0)
                < self.selected_support.len()
        {
            return Err(EngramErrorV1::NonCanonical("engram_resources"));
        }
        let expected_coverage = ratio_probability(
            self.selected_support.len(),
            usize::try_from(self.resources.candidate_records)
                .map_err(|_| EngramErrorV1::Arithmetic)?,
        )?;
        if self.coverage != expected_coverage {
            return Err(EngramErrorV1::NonCanonical("engram_coverage"));
        }
        if self.confidence != active_confidence(&self.active_nodes)? {
            return Err(EngramErrorV1::NonCanonical("engram_confidence"));
        }
        if self.receipt_digest != self.flat_digest() {
            return Err(EngramErrorV1::DigestMismatch("engram_recall"));
        }
        Ok(())
    }

    #[must_use]
    fn flat_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(ENGRAM_RECALL_DOMAIN);
        push_digest(&mut bytes, self.generation_vector_digest);
        push_digest(&mut bytes, self.engram_snapshot_digest);
        push_digest(&mut bytes, self.dynamics_policy_digest);
        push_u64(&mut bytes, self.coverage.raw());
        push_u64(&mut bytes, self.confidence.raw());
        bytes.push(self.settling_steps);
        push_digest(&mut bytes, self.resources.receipt_digest);
        push_len(&mut bytes, self.active_nodes.len());
        for node in &self.active_nodes {
            push_id(&mut bytes, &node.node_id);
            bytes.push(population_code(node.population));
            push_i64(&mut bytes, node.activation.raw());
            push_u64(&mut bytes, node.confidence.raw());
            push_len(&mut bytes, node.support.len());
            for support in &node.support {
                push_id(&mut bytes, &support.record_id);
                push_u64(&mut bytes, support.record_revision.get());
            }
        }
        push_len(&mut bytes, self.activation_paths.len());
        for path in &self.activation_paths {
            push_id(&mut bytes, &path.source_node_id);
            push_id(&mut bytes, &path.target_node_id);
            bytes.push(relation_code(path.relation));
            push_i64(&mut bytes, path.contribution.raw());
        }
        push_len(&mut bytes, self.contradictions.len());
        for contradiction in &self.contradictions {
            push_id(&mut bytes, &contradiction.left_node_id);
            push_id(&mut bytes, &contradiction.right_node_id);
        }
        push_len(&mut bytes, self.selected_support.len());
        for support in &self.selected_support {
            push_id(&mut bytes, &support.record_id);
            push_u64(&mut bytes, support.record_revision.get());
        }
        Digest32::of_bytes(&bytes)
    }
}

#[test]
fn streamed_receipt_matches_flat_encoding_and_rechecks_the_tail() {
    for supports in [2, 127, 512] {
        let (_, _, mut receipt) =
            ranking_fixture_with_outside_support(/*nodes_per_population*/ 2, supports);
        assert_eq!(receipt.compute_receipt_digest(), receipt.flat_digest());
        assert_eq!(receipt.validate(), Ok(()));
        let tail = receipt
            .active_nodes
            .last_mut()
            .expect("last active")
            .support
            .last_mut()
            .expect("last support");
        tail.record_id = id(&"z".repeat(128));
        tail.record_revision = revision(/*value*/ 17);
        assert_eq!(receipt.compute_receipt_digest(), receipt.flat_digest());
        assert_eq!(
            receipt.validate(),
            Err(EngramErrorV1::DigestMismatch("engram_recall"))
        );
        assert_eq!(receipt.validate(), receipt.flat_validate());
        receipt.receipt_digest = receipt.flat_digest();
        assert_eq!(receipt.validate(), Ok(()));
        receipt
            .active_nodes
            .last_mut()
            .expect("last active")
            .support
            .swap(0, 1);
        receipt.receipt_digest = receipt.flat_digest();
        assert_eq!(
            receipt.validate(),
            Err(EngramErrorV1::NonCanonical("active_node_support"))
        );
        assert_eq!(receipt.validate(), receipt.flat_validate());
    }
}

#[test]
fn streamed_receipt_preserves_relation_and_support_framing() {
    let mut policy = EngramDynamicsPolicyV1::product_default().expect("policy");
    policy.lateral_inhibition = FixedQ32::ZERO;
    let cue = cue();
    let candidates = (1..=77)
        .map(|i| candidate(i, FixedQ32::ONE.raw()))
        .collect();
    let union = build_candidate_union(&cue, &retrieval_policy(/*maximum_results*/ 16), candidates)
        .expect("union");
    let snapshot = indexed_fixture();
    let mut receipt = settle_engram(&cue, &union, &snapshot, &policy).expect("settled");
    assert!(!receipt.activation_paths.is_empty());
    assert!(!receipt.contradictions.is_empty());
    assert_eq!(receipt.compute_receipt_digest(), receipt.flat_digest());
    assert_eq!(receipt.flat_validate(), Ok(()));
    let first = id("a");
    let mut others = Vec::new();
    for i in 0..2048 {
        others.push(EngramContradictionV1 {
            left_node_id: first.clone(),
            right_node_id: id(&format!("z:{i:05}")),
        });
    }
    receipt.contradictions = others;
    assert_eq!(receipt.compute_receipt_digest(), receipt.flat_digest());
    assert_eq!(receipt.validate(), receipt.flat_validate());
    assert_eq!(
        receipt.validate(),
        Err(EngramErrorV1::NonCanonical("contradictions"))
    );
}

#[test]
#[ignore = "alternating full receipt validation with out-of-cut support"]
fn target_host_hnmf_receipt_alternating_outside_support() {
    let (_, _, receipt) = ranking_fixture_with_outside_support(
        MAX_ACTIVE_PER_POPULATION,
        /*supports_per_node*/ 512,
    );
    assert_eq!(receipt.active_nodes.len(), 448);
    let support_events: usize = receipt.active_nodes.iter().map(|n| n.support.len()).sum();
    assert_eq!(support_events, 229_376);
    assert_eq!(receipt.flat_validate(), Ok(()));
    assert_eq!(receipt.validate(), Ok(()));
    let flat = || {
        let t = std::time::Instant::now();
        let result = std::hint::black_box(&receipt).flat_validate();
        let elapsed = t.elapsed().as_micros();
        assert_eq!(result, Ok(()));
        elapsed
    };
    let streamed = || {
        let t = std::time::Instant::now();
        let result = std::hint::black_box(&receipt).validate();
        let elapsed = t.elapsed().as_micros();
        assert_eq!(result, Ok(()));
        elapsed
    };
    let mut flat_us = Vec::new();
    let mut streamed_us = Vec::new();
    for pair in 0..20 {
        if pair % 2 == 0 {
            flat_us.push(flat());
            streamed_us.push(streamed());
        } else {
            streamed_us.push(streamed());
            flat_us.push(flat());
        }
    }
    let digest = receipt.receipt_digest;
    eprintln!(
        "{{\"schema\":\"hepta.memory-retrieval.target-host.v1\",\"phase\":\"hnmf-receipt-alternating\",\"pairs\":20,\"active_nodes\":448,\"support_events\":229376,\"receipt_digest\":\"{digest}\",\"flat_us\":{flat_us:?},\"streamed_us\":{streamed_us:?}}}"
    );
}
