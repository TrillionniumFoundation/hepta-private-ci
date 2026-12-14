// Frozen pre-index algorithms. Keep this oracle independent of production indexes.
use super::*;

impl EngramSnapshotV1 {
    pub(super) fn validate_reference(&self) -> Result<(), EngramErrorV1> {
        if self.generation_vector_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_generation_vector"));
        }
        if self.engram_generation_digest.is_zero() {
            return Err(EngramErrorV1::EmptyDigest("engram_generation"));
        }
        if self.nodes.len() > MAX_ENGRAM_NODES {
            return Err(EngramErrorV1::NodeLimitExceeded);
        }
        if self.synapses.len() > MAX_ENGRAM_SYNAPSES {
            return Err(EngramErrorV1::SynapseLimitExceeded);
        }
        if self.authority.grants_any() {
            return Err(EngramErrorV1::AuthorityGranted);
        }
        if !strictly_sorted_by(&self.nodes, |node| node.node_id.clone()) {
            return Err(EngramErrorV1::NonCanonical("nodes"));
        }
        let mut node_ids = BTreeSet::new();
        for node in &self.nodes {
            node.validate(self.generation_vector_digest)?;
            if !node_ids.insert(node.node_id.clone()) {
                return Err(EngramErrorV1::DuplicateNode(node.node_id.to_string()));
            }
        }
        let mut edges = BTreeSet::new();
        let mut previous = None;
        for synapse in &self.synapses {
            synapse.validate(self.generation_vector_digest)?;
            if !node_ids.contains(&synapse.source_node_id)
                || !node_ids.contains(&synapse.target_node_id)
            {
                return Err(EngramErrorV1::MissingSynapseEndpoint);
            }
            let key = synapse_key(synapse);
            if !edges.insert(key.clone()) {
                return Err(EngramErrorV1::DuplicateSynapse);
            }
            if previous.as_ref().is_some_and(|value| value >= &key) {
                return Err(EngramErrorV1::NonCanonical("synapses"));
            }
            previous = Some(key);
        }
        if self.snapshot_digest != self.compute_reference_digest() {
            return Err(EngramErrorV1::DigestMismatch("engram_snapshot"));
        }
        Ok(())
    }

    #[must_use]
    pub(super) fn compute_reference_digest(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(ENGRAM_SNAPSHOT_DOMAIN);
        push_digest(&mut bytes, self.generation_vector_digest);
        push_digest(&mut bytes, self.engram_generation_digest);
        push_len(&mut bytes, self.nodes.len());
        for node in &self.nodes {
            push_id(&mut bytes, &node.node_id);
            bytes.push(population_code(node.population));
            push_i64(&mut bytes, node.threshold.raw());
            push_u64(&mut bytes, node.confidence.raw());
            push_len(&mut bytes, node.support.len());
            for support in &node.support {
                push_id(&mut bytes, &support.record_id);
                push_u64(&mut bytes, support.record_revision.get());
            }
        }
        push_len(&mut bytes, self.synapses.len());
        for synapse in &self.synapses {
            push_id(&mut bytes, &synapse.source_node_id);
            push_id(&mut bytes, &synapse.target_node_id);
            bytes.push(relation_code(synapse.relation));
            push_i64(&mut bytes, synapse.weight.raw());
            push_digest(&mut bytes, synapse.support_digest);
        }
        Digest32::of_bytes(&bytes)
    }
}
pub(super) fn settle_engram(
    cue: &MemoryCueV1,
    union: &CandidateUnionV1,
    snapshot: &EngramSnapshotV1,
    policy: &EngramDynamicsPolicyV1,
) -> Result<EngramRecallReceiptV1, EngramErrorV1> {
    cue.validate().map_err(EngramErrorV1::Recall)?;
    union.validate().map_err(EngramErrorV1::Recall)?;
    snapshot.validate_reference()?;
    policy.validate()?;
    if cue.digest() != union.cue_digest {
        return Err(EngramErrorV1::NonCanonical("engram_cue"));
    }
    if cue.snapshot_key.vector_digest != union.generation_vector_digest
        || cue.snapshot_key.vector_digest != snapshot.generation_vector_digest
    {
        return Err(EngramErrorV1::GenerationMismatch);
    }
    if snapshot.nodes.len() > usize::try_from(policy.maximum_nodes).unwrap_or(usize::MAX)
        || snapshot.synapses.len() > usize::try_from(policy.maximum_synapses).unwrap_or(usize::MAX)
    {
        return Err(EngramErrorV1::PolicyBoundExceeded);
    }

    let candidate_scores = union
        .entries
        .iter()
        .map(|entry| {
            (
                EngramSupportV1 {
                    record_id: entry.record.record_id.clone(),
                    record_revision: entry.record.revision,
                },
                entry.weighted_score,
            )
        })
        .collect::<BTreeMap<_, _>>();

    let node_map = snapshot
        .nodes
        .iter()
        .map(|node| (node.node_id.clone(), node))
        .collect::<BTreeMap<_, _>>();
    let seeds = snapshot
        .nodes
        .iter()
        .filter(|node| {
            node.support
                .iter()
                .any(|support| candidate_scores.contains_key(support))
        })
        .map(|node| node.node_id.clone())
        .collect::<BTreeSet<_>>();
    if seeds.is_empty() {
        return empty_receipt(union, snapshot, policy);
    }

    let expanded = expand_nodes(snapshot, &node_map, &seeds, policy)?;
    let mut direct = BTreeMap::new();
    for node_id in &expanded {
        let node = node_map
            .get(node_id)
            .copied()
            .ok_or(EngramErrorV1::MissingNode)?;
        let drive = node
            .support
            .iter()
            .filter_map(|support| candidate_scores.get(support).copied())
            .try_fold(FixedQ32::ZERO, |acc, value| {
                acc.checked_add(value)
                    .map_err(|_| EngramErrorV1::Arithmetic)
            })?
            .clamp(FixedQ32::ZERO, FixedQ32::ONE)
            .map_err(|_| EngramErrorV1::Arithmetic)?;
        direct.insert(node_id.clone(), drive);
    }

    let mut activation = expanded
        .iter()
        .map(|node_id| (node_id.clone(), FixedQ32::ZERO))
        .collect::<BTreeMap<_, _>>();
    let mut incoming_synapses = BTreeMap::new();
    for synapse in &snapshot.synapses {
        if synapse.weight != FixedQ32::ZERO
            && expanded.contains(&synapse.source_node_id)
            && expanded.contains(&synapse.target_node_id)
        {
            incoming_synapses
                .entry(synapse.target_node_id.clone())
                .or_insert_with(Vec::new)
                .push(synapse);
        }
    }

    let mut last_paths = Vec::new();
    let mut traversed_synapses = 0_usize;
    for _step in 0..policy.maximum_settling_steps {
        let mut raw = BTreeMap::new();
        let mut paths = Vec::new();
        for node_id in &expanded {
            let node = node_map
                .get(node_id)
                .copied()
                .ok_or(EngramErrorV1::MissingNode)?;
            let previous = activation.get(node_id).copied().unwrap_or(FixedQ32::ZERO);
            let mut value = direct
                .get(node_id)
                .copied()
                .unwrap_or(FixedQ32::ZERO)
                .checked_add(
                    previous
                        .checked_mul(policy.leak)
                        .map_err(|_| EngramErrorV1::Arithmetic)?,
                )
                .and_then(|value| value.checked_sub(node.threshold))
                .map_err(|_| EngramErrorV1::Arithmetic)?;
            for synapse in incoming_synapses
                .get(node_id)
                .into_iter()
                .flat_map(|synapses| synapses.iter().copied())
            {
                traversed_synapses = traversed_synapses
                    .checked_add(1)
                    .ok_or(EngramErrorV1::Arithmetic)?;
                let source = activation
                    .get(&synapse.source_node_id)
                    .copied()
                    .unwrap_or(FixedQ32::ZERO);
                if source <= FixedQ32::ZERO {
                    continue;
                }
                let magnitude = source
                    .checked_mul(abs_fixed(synapse.weight)?)
                    .map_err(|_| EngramErrorV1::Arithmetic)?;
                let negative = synapse.relation.negative() || synapse.weight < FixedQ32::ZERO;
                let contribution = if negative {
                    FixedQ32::ZERO
                        .checked_sub(magnitude)
                        .map_err(|_| EngramErrorV1::Arithmetic)?
                } else {
                    magnitude
                };
                value = value
                    .checked_add(contribution)
                    .map_err(|_| EngramErrorV1::Arithmetic)?;
                if contribution != FixedQ32::ZERO {
                    paths.push(EngramActivationPathV1 {
                        source_node_id: synapse.source_node_id.clone(),
                        target_node_id: synapse.target_node_id.clone(),
                        relation: synapse.relation,
                        contribution,
                    });
                }
            }
            raw.insert(
                node_id.clone(),
                value
                    .clamp(FixedQ32::ZERO, FixedQ32::ONE)
                    .map_err(|_| EngramErrorV1::Arithmetic)?,
            );
        }
        activation = sparse_select(&raw, &node_map, policy)?;
        last_paths = paths;
    }

    let mut active_nodes = activation
        .iter()
        .filter_map(|(node_id, activation)| {
            (*activation > FixedQ32::ZERO && *activation >= policy.minimum_activation)
                .then_some((node_id, activation))
        })
        .map(|(node_id, activation)| {
            let node = node_map
                .get(node_id)
                .copied()
                .ok_or(EngramErrorV1::MissingNode)?;
            Ok(ActiveEngramNodeV1 {
                node_id: node_id.clone(),
                population: node.population,
                activation: *activation,
                confidence: node.confidence,
                support: node.support.clone(),
            })
        })
        .collect::<Result<Vec<_>, EngramErrorV1>>()?;
    active_nodes.sort_by(|left, right| {
        right
            .activation
            .cmp(&left.activation)
            .then_with(|| left.node_id.cmp(&right.node_id))
    });
    active_nodes.truncate(usize::try_from(policy.maximum_active_nodes).unwrap_or(usize::MAX));
    let active_ids = active_nodes
        .iter()
        .map(|node| node.node_id.clone())
        .collect::<BTreeSet<_>>();

    let mut activation_paths = last_paths
        .into_iter()
        .filter(|path| {
            active_ids.contains(&path.source_node_id) && active_ids.contains(&path.target_node_id)
        })
        .collect::<Vec<_>>();
    activation_paths.sort_by(|left, right| {
        abs_raw(right.contribution.raw())
            .cmp(&abs_raw(left.contribution.raw()))
            .then_with(|| left.source_node_id.cmp(&right.source_node_id))
            .then_with(|| left.target_node_id.cmp(&right.target_node_id))
            .then_with(|| left.relation.cmp(&right.relation))
    });
    activation_paths.dedup_by(|left, right| {
        left.source_node_id == right.source_node_id
            && left.target_node_id == right.target_node_id
            && left.relation == right.relation
    });
    activation_paths
        .truncate(usize::try_from(policy.maximum_activation_paths).unwrap_or(usize::MAX));

    let contradictions = snapshot
        .synapses
        .iter()
        .filter(|synapse| {
            synapse.relation == SynapseRelationV1::Contradicts
                && synapse.weight != FixedQ32::ZERO
                && active_ids.contains(&synapse.source_node_id)
                && active_ids.contains(&synapse.target_node_id)
        })
        .map(|synapse| {
            let (left_node_id, right_node_id) = if synapse.source_node_id <= synapse.target_node_id
            {
                (
                    synapse.source_node_id.clone(),
                    synapse.target_node_id.clone(),
                )
            } else {
                (
                    synapse.target_node_id.clone(),
                    synapse.source_node_id.clone(),
                )
            };
            EngramContradictionV1 {
                left_node_id,
                right_node_id,
            }
        })
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();

    let selected_support = active_nodes
        .iter()
        .flat_map(|node| node.support.iter().cloned())
        .filter(|support| candidate_scores.contains_key(support))
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect::<Vec<_>>();
    let coverage = ratio_probability(selected_support.len(), candidate_scores.len())?;
    let confidence = active_confidence(&active_nodes)?;
    let mut resources = EngramResourceReceiptV1 {
        candidate_records: u32::try_from(union.entries.len()).unwrap_or(u32::MAX),
        expanded_nodes: u32::try_from(expanded.len()).unwrap_or(u32::MAX),
        traversed_synapses: u32::try_from(traversed_synapses).unwrap_or(u32::MAX),
        active_nodes: u32::try_from(active_nodes.len()).unwrap_or(u32::MAX),
        settling_steps: policy.maximum_settling_steps,
        receipt_digest: Digest32::ZERO,
    };
    resources.receipt_digest = resources.compute_digest();
    let mut receipt = EngramRecallReceiptV1 {
        generation_vector_digest: snapshot.generation_vector_digest,
        engram_snapshot_digest: snapshot.snapshot_digest,
        dynamics_policy_digest: policy.digest(),
        active_nodes,
        activation_paths,
        contradictions,
        selected_support,
        coverage,
        confidence,
        settling_steps: policy.maximum_settling_steps,
        resources,
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.receipt_digest = receipt.compute_receipt_digest();
    receipt.validate()?;
    Ok(receipt)
}

pub(super) fn recall_with_engram(
    cue: &MemoryCueV1,
    retrieval_policy: &RetrievalPolicyV1,
    candidates: Vec<RetrievalChannelCandidateV1>,
    engram_snapshot: &EngramSnapshotV1,
    dynamics_policy: &EngramDynamicsPolicyV1,
) -> Result<RecallPacketV1, EngramErrorV1> {
    cue.validate().map_err(EngramErrorV1::Recall)?;
    retrieval_policy.validate().map_err(EngramErrorV1::Recall)?;
    let union =
        build_candidate_union(cue, retrieval_policy, candidates).map_err(EngramErrorV1::Recall)?;
    let score_admitted = score_admitted_entries(&union.entries, retrieval_policy);
    let admitted = risk_admitted_entries(&score_admitted, retrieval_policy);
    let admitted_union = build_admitted_union(&union, &admitted).map_err(EngramErrorV1::Recall)?;
    let engram = settle_engram(cue, &admitted_union, engram_snapshot, dynamics_policy)?;

    let (_, mut selections) = select_engram_candidates(&admitted_union, retrieval_policy, &engram);
    let contradiction_policy = if dynamics_policy.contradiction_forces_abstention {
        EngramContradictionPolicy::ForceAbstention
    } else {
        EngramContradictionPolicy::DeferToRetrieval
    };
    let disposition = engram_disposition(
        &union,
        retrieval_policy,
        &engram,
        &selections,
        contradiction_policy,
    );
    let omitted_count = if disposition == RecallDispositionV1::Recalled {
        u32::try_from(union.entries.len().saturating_sub(selections.len())).unwrap_or(u32::MAX)
    } else {
        selections.clear();
        0
    };

    let mut packet = RecallPacketV1 {
        cue_digest: union.cue_digest,
        policy_digest: union.policy_digest,
        candidate_union_digest: union.union_digest,
        generation_vector_digest: union.generation_vector_digest,
        disposition,
        selections,
        omitted_count,
        distinct_channels: admitted_union.distinct_channels,
        engram: Some(engram),
        packet_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    packet.packet_digest = packet.compute_packet_digest();
    packet.validate().map_err(EngramErrorV1::Recall)?;
    Ok(packet)
}

fn expand_nodes(
    snapshot: &EngramSnapshotV1,
    node_map: &BTreeMap<StableId, &EngramNodeV1>,
    seeds: &BTreeSet<StableId>,
    policy: &EngramDynamicsPolicyV1,
) -> Result<BTreeSet<StableId>, EngramErrorV1> {
    let mut selected = seeds.clone();
    let mut frontier = seeds.clone();
    let maximum_nodes = usize::try_from(policy.maximum_nodes).unwrap_or(usize::MAX);
    for _ in 0..policy.maximum_graph_hops {
        if frontier.is_empty() || selected.len() >= maximum_nodes {
            break;
        }
        let mut next = BTreeSet::new();
        for synapse in snapshot
            .synapses
            .iter()
            .filter(|synapse| synapse.weight != FixedQ32::ZERO)
        {
            let mut consider = Vec::new();
            if frontier.contains(&synapse.source_node_id) {
                consider.push(synapse.target_node_id.clone());
            }
            if matches!(
                synapse.relation,
                SynapseRelationV1::Associative | SynapseRelationV1::Contradicts
            ) && frontier.contains(&synapse.target_node_id)
            {
                consider.push(synapse.source_node_id.clone());
            }
            for node_id in consider {
                if selected.len() >= maximum_nodes || selected.contains(&node_id) {
                    continue;
                }
                if !node_map.contains_key(&node_id) {
                    return Err(EngramErrorV1::MissingNode);
                }
                selected.insert(node_id.clone());
                next.insert(node_id);
            }
        }
        frontier = next;
    }
    Ok(selected)
}

fn sparse_select(
    raw: &BTreeMap<StableId, FixedQ32>,
    node_map: &BTreeMap<StableId, &EngramNodeV1>,
    policy: &EngramDynamicsPolicyV1,
) -> Result<BTreeMap<StableId, FixedQ32>, EngramErrorV1> {
    let mut selected = BTreeMap::new();
    let maximum_per_population =
        usize::try_from(policy.maximum_active_per_population).unwrap_or(usize::MAX);
    for population in EngramPopulationV1::ALL {
        let mut group = raw
            .iter()
            .filter_map(|(node_id, value)| {
                node_map
                    .get(node_id)
                    .filter(|node| node.population == population && *value > FixedQ32::ZERO)
                    .map(|_| (node_id.clone(), *value))
            })
            .collect::<Vec<_>>();
        group.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
        group.truncate(maximum_per_population);
        for (rank, (node_id, value)) in group.into_iter().enumerate() {
            let inhibition = scalar_mul(policy.lateral_inhibition, rank)?;
            let inhibited = value
                .checked_sub(inhibition)
                .unwrap_or(FixedQ32::ZERO)
                .clamp(FixedQ32::ZERO, FixedQ32::ONE)
                .map_err(|_| EngramErrorV1::Arithmetic)?;
            selected.insert(node_id, inhibited);
        }
    }
    let mut ranked = selected.into_iter().collect::<Vec<_>>();
    ranked.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
    ranked.truncate(usize::try_from(policy.maximum_active_nodes).unwrap_or(usize::MAX));
    let active = ranked.into_iter().collect::<BTreeMap<_, _>>();
    Ok(raw
        .keys()
        .map(|node_id| {
            (
                node_id.clone(),
                active.get(node_id).copied().unwrap_or(FixedQ32::ZERO),
            )
        })
        .collect())
}

fn synapse_key(synapse: &SynapseV1) -> (StableId, StableId, SynapseRelationV1) {
    (
        synapse.source_node_id.clone(),
        synapse.target_node_id.clone(),
        synapse.relation,
    )
}

fn strictly_sorted_by<T, K: Ord>(values: &[T], key: impl Fn(&T) -> K) -> bool {
    values.windows(2).all(|pair| key(&pair[0]) < key(&pair[1]))
}
