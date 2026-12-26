//! The pinned typed split, numerical projection and governed candidate are distinct.
//! The evaluator fields below are explicitly local fixtures, never independent approvals.
use super::*;
use codex_hepta_neuron::CellStateSplitPlanV1 as Mapping;
use codex_hepta_plasticity as plastic;
use codex_hepta_types as types;
use types::{CellSplitV1, CellStateTransformKindV1 as Kind, CellStateTransformV1 as Transform};

#[derive(Serialize)]
pub(super) struct Proof {
    pre: String,
    post: String,
    plan: String,
    topology: String,
    original: String,
    children: Vec<String>,
    deltas: usize,
}

fn projected(p: &Panel, n: &Node, h: &CellHeadV1, scope: Digest32) -> R<SparseCheckpoint> {
    let width = p.actions;
    let cfg = SparseConfig {
        model_digest: h.head_digest(),
        normalization_digest: d("offline-first-action"),
        generation: h.generation(),
        width: 2 * width,
        top_k: 1,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: 0,
        inhibition: vec![],
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 4,
        threshold_rate_q24: Q / 8,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    };
    assert_eq!(n.probe.len(), 2);
    let logits = p.logits(n, h, &n.probe, "local-probe")?;
    assert_eq!(logits.len(), 2 * width);
    let mut state = None;
    for (j, &x) in n.probe.iter().enumerate() {
        assert_eq!(word(x, n.bit as usize), j);
        let mut drive = vec![0; 2 * width];
        let bins = j * width..(j + 1) * width;
        drive[bins.clone()].copy_from_slice(&logits[bins]);
        let step = SparseTick {
            scope_digest: scope,
            objective_digest: d("first-visible-action"),
            ndu_digest: d("local-probe"),
            body_digest: h.head_digest(),
            input_digest: Digest32::of_bytes(&x.to_le_bytes()),
            sequence: j as u64 + 1,
            monotonic_micros: j as u64 + 1,
            drive_q24: drive,
            prediction_q24: vec![0; 2 * width],
        };
        let (next, _) = sparse_tick(&cfg, &step, state.as_ref())?;
        state = Some(next);
    }
    state.ok_or_else(|| "empty probe".into())
}
fn change(
    n: &Node,
    head: &CellHeadV1,
    evidence: Digest32,
    parent: Digest32,
    pair: Digest32,
) -> R<plastic::CellSplitV1> {
    use plastic::*;
    let policy = CellSplitProposalSignalV1 {
        signal_id: id(&format!("test:signal:{}", n.index)),
        cell_id: head.cell_id().clone(),
        operation: CellSplitOperationV1::Split,
        baseline_generation: head.generation(),
        candidate_generation: head.generation().next()?,
        predecessor_digest: Some(parent),
        candidate_digest: Some(pair),
        evidence_digest: evidence,
        budget: CellSplitBudgetV1 {
            compute_micros: 1_000_000,
            memory_bytes: 1 << 20,
            storage_bytes: 1 << 20,
            network_bytes: 1 << 20,
        },
        risk: CellSplitRiskV1 {
            risk_ppm: 1_000_000,
            maximum_risk_ppm: 1_000_000,
            risk_evidence_digest: d("fixture:unassessed"),
        },
        rollback: CellSplitRollbackV1 {
            predecessor_digest: parent,
            procedure_digest: d("restore-original"),
            timeout_micros: 1_000_000,
        },
        guardrails: CellSplitGuardrailsV1 {
            canary: CellSplitCanaryV1 {
                cohort_digest: d("simulation-only"),
                maximum_exposure_ppm: 1,
                duration_micros: 1,
            },
            quarantine: CellSplitQuarantineV1 {
                trigger_digest: d("no-release"),
                duration_micros: 2_000_000,
            },
            holdout: CellSplitHoldoutV1 {
                cohort_digest: d("offline-development"),
                evaluation_digest: evidence,
                minimum_observations: 1,
            },
        },
    };
    let mut req = CellSplitPlannerRequestV1::new(
        id(&format!("fixture:plan:{}", n.index)),
        id("local-planner"),
        id("local-evaluator"),
        id("local-reviewer"),
        id("local-operator"),
        head.generation(),
        Some(policy),
    );
    let plan = plan_cell_split_v1(req.clone())?;
    verify_cell_split_v1(&plan)?;
    assert!(!plan.authority.grants_any());
    assert_eq!(
        plan.status,
        CellSplitPlanStatusV1::RequiresIndependentReview
    );
    assert_ne!(plan.no_change_candidate(), plan.change_candidate());
    let choice = plan
        .change_candidate()
        .ok_or("missing split")?
        .candidate_id
        .clone();
    req.generator_selected_candidate_id = Some(choice);
    assert!(plan_cell_split_v1(req).is_err());
    Ok(plan)
}

fn child(
    n: &Node,
    h: &CellHeadV1,
    j: usize,
    gate: Digest32,
    parent: Digest32,
) -> R<types::CellChildV1> {
    let dataset: Digest32 = n.key.parse()?;
    let stats: Digest32 = n.stats.parse()?;
    Ok(types::CellChildV1 {
        child_cell_id: h.cell_id().clone(),
        child_generation: h.generation(),
        child_scope_digest: d(&format!("scope:{parent}:{j}:{dataset}")),
        lineage_digest: d(&format!("lineage:{parent}:{stats}")),
        child_definition_digest: d(&format!("fixed:{}", h.head_digest())),
        child_bundle_digest: h.head_digest(),
        dataset_partition_digest: dataset,
        task_objective_digest: d("first-visible-action"),
        route_predicate_digest: d(&format!("branch:{gate}:{j}")),
        fallback_route_digest: parent,
        route_mode: types::CellRouteModeV1::Exclusive,
    })
}
fn mapping(channel: &[u8], slots: &[Vec<usize>]) -> Transform {
    Transform {
        kind: Kind::Partition,
        source_schema_digest: d("paired-actions-v1"),
        target_schema_digest: d("single-action-set-v1"),
        mapping_digest: canonical_partition_digest_v1(channel, slots),
    }
}
struct Bind<'a> {
    p: &'a Panel,
    node: &'a Node,
    head: &'a CellHeadV1,
    scope: Digest32,
    checkpoint: &'a SparseCheckpoint,
    evaluation_steps: usize,
}
impl Bind<'_> {
    fn contract(&self, slots: &[Vec<usize>]) -> R<CellSplitV1> {
        use types::*;
        let h = self.head;
        let n = self.node;
        let p = self.p;
        let parent = h.head_digest();
        let gate = d(&format!("route:{}:{}:{}", p.name, n.index, n.bit));
        let mut children = Vec::new();
        for j in 0..2 {
            let c = p.node(2 * n.index + j);
            children.push(child(c, &p.head(c)?, j, gate, parent)?);
        }
        let input = h.encoder_digest();
        let output = d(&format!("actions:{}:{}", p.name, p.actions));
        let bundles = children
            .iter()
            .map(|c| CellBundleBindingV1 {
                child_cell_id: c.child_cell_id.clone(),
                base_digest: input,
                organ_adapter_digest: output,
                cell_adapter_digest: c.route_predicate_digest,
                head_digest: c.child_bundle_digest,
                compatibility_digest: d("q24-65"),
            })
            .collect();
        let ports = children
            .iter()
            .map(|c| CellChildPortBindingV1 {
                child_cell_id: c.child_cell_id.clone(),
                input_port_digest: input,
                output_port_digest: output,
                termination_port_digest: d("advisory-only"),
                compatibility_digest: d("q24-affine"),
            })
            .collect();
        let bytes = (p.actions * 2 * 5 * 8) as u64;
        Ok(CellSplitV1 {
            split_id: id(&format!("split:{}", n.index)),
            proposer_id: id("local-planner"),
            evaluator_id: id("local-evaluator"),
            parent_cell_id: h.cell_id().clone(),
            organ_id: id(&p.name),
            parent_scope_digest: self.scope,
            predecessor_generation: h.generation(),
            successor_generation: h.generation().next()?,
            parent_definition_digest: d(&format!("fixed:{parent}")),
            parent_bundle_digest: parent,
            children,
            inheritance: CellBundleInheritanceV1 {
                base_mode: CellBundleModeV1::SharedImmutable,
                organ_adapter_mode: CellBundleModeV1::SharedImmutable,
                cell_adapter_mode: CellBundleModeV1::CloneMutable,
                head_mode: CellBundleModeV1::CloneMutable,
                compatibility_digest: d("fixed-route-adapter"),
                children: bundles,
            },
            state: CellStateSplitPlanV1 {
                recurrent: mapping(b"temporal", slots),
                eligibility: mapping(b"activation", slots),
                optimizer: Transform {
                    kind: Kind::Reset,
                    source_schema_digest: d("direct-system"),
                    target_schema_digest: d("fresh-statistics"),
                    mapping_digest: Digest32::ZERO,
                },
                cache_policy: CellCachePolicyV1::Revalidate,
                in_flight_policy: CellInFlightPolicyV1::Drain,
                state_evidence_digest: self.checkpoint.digest(),
            },
            ports: CellPortCompatibilityV1 {
                parent_input_port_digest: input,
                parent_output_port_digest: output,
                circuit_route_digest: gate,
                abi_digest: d("fixed64-q24"),
                children: ports,
            },
            // Logical accounting for an offline fixture. No measured latency SLA.
            resources: CellResourceDeltaV1 {
                inference_latency_micros: 0,
                training_steps: 2,
                communication_bytes: 0,
                migration_bytes: bytes,
                evaluation_steps: self.evaluation_steps as u64,
                resident_bytes: ((p.actions + 2) * 65 * 8) as u64,
                checkpoint_bytes: bytes,
            },
            retirement: CellParentRetirementPlanV1 {
                disposition: CellParentDispositionV1::Retire,
                drain_watermark_digest: d("no-live-requests"),
                tombstone_digest: d(&format!("fixture:{parent}")),
                deletion_lineage_digest: n.key.parse()?,
                rollback_digest: d(&format!("restore:{parent}")),
            },
            evaluation: CellSplitEvaluationBindingV1 {
                no_change_baseline_id: h.cell_id().clone(),
                evaluation_id: id("offline-check"),
                evaluator_id: id("local-evaluator"),
                evaluation_receipt_digest: Digest32::ZERO,
                retention_receipt_digest: Digest32::ZERO,
                negative_transfer_receipt_digest: Digest32::ZERO,
                cost_receipt_digest: Digest32::ZERO,
            },
            rollback_predecessor_digest: parent,
            evidence_digest: n.stats.parse()?,
        })
    }
}

pub(super) fn assess(p: &Panel, n: &Node, h: &CellHeadV1, dev: Digest32, count: usize) -> R<Proof> {
    let parent = h.head_digest();
    let scope = d(&format!("diagnostic-scope:{parent}"));
    let checkpoint = projected(p, n, h, scope)?;
    let slots = vec![
        (0..p.actions).collect::<Vec<_>>(),
        (p.actions..2 * p.actions).collect(),
    ];
    let b = Bind {
        p,
        node: n,
        head: h,
        scope,
        checkpoint: &checkpoint,
        evaluation_steps: count,
    };
    let mut spec = b.contract(&slots)?;
    let subject = spec.evaluation_subject_digest()?;
    assert!(spec.validate().is_err());
    let before = Mapping::from_pre_evaluation_contract(&spec, slots.clone(), slots.clone())?;
    let mut wrong = slots.clone();
    wrong.swap(0, 1);
    assert!(Mapping::from_pre_evaluation_contract(&spec, wrong, slots.clone()).is_err());
    let pair = d(&format!("paired-readout:{subject}"));
    let plan = change(n, h, subject, parent, pair)?;
    let states = checkpoint.split_state_v1(&before)?;
    assert_eq!(states.len(), 2);
    for (state, child) in states.iter().zip(&spec.children) {
        assert!(state.verify_digest() && state.child_cell_id == child.child_cell_id);
        assert_eq!(state.parent_checkpoint_digest, checkpoint.digest());
        assert_eq!(state.child_scope, child.child_scope_digest);
        assert_eq!(state.sequence, 2);
        assert_eq!(state.activation_q24.len(), p.actions);
    }
    let mut holdouts = Vec::new();
    for j in 0..2 {
        let c = p.node(2 * n.index + j);
        let sub = p.logits(c, &p.head(c)?, &p.development, "review")?;
        holdouts.push((sub.len() / p.actions, sha(&sub)));
    }
    assert_eq!(holdouts[0].0 + holdouts[1].0, count);
    let fixtures = d(&format!("local-unreviewed:{subject}:{dev}:{holdouts:?}"));
    spec.evaluation.evaluation_receipt_digest = fixtures;
    spec.evaluation.retention_receipt_digest = d(&format!("fixture-retention:{fixtures}"));
    spec.evaluation.negative_transfer_receipt_digest = d(&format!("fixture-transfer:{fixtures}"));
    spec.evaluation.cost_receipt_digest = d(&format!("fixture-cost:{subject}:{count}"));
    assert_eq!(spec.evaluation_subject_digest()?, subject);
    let post = spec.content_digest()?;
    let after = Mapping::from_contract(&spec, slots.clone(), slots)?;
    assert_eq!(before, after);
    assert_eq!(checkpoint.split_state_v1(&after)?, states);
    let mut missing = spec.clone();
    missing.evaluation.cost_receipt_digest = Digest32::ZERO;
    assert!(missing.content_digest().is_err());
    let binding = plastic::CellSplitTopologyCandidateV1 {
        proposal_digest: plan.plan_digest,
        candidate_id: plan
            .change_candidate()
            .ok_or("change")?
            .candidate_id
            .clone(),
        module_id: h.cell_id().clone(),
        predecessor_digest: parent,
        candidate_graph_digest: pair,
        split: spec,
    };
    let run = binding.build_runtime_candidate()?;
    run.validate()?;
    assert_eq!(run.deltas.len(), 3);
    assert_eq!(
        run.deltas[0].operation,
        types::RuntimeTopologyOperationV1::Split
    );
    assert_eq!(run.deltas[0].evidence_digest, post);
    assert!(
        run.deltas[1..]
            .iter()
            .all(|e| e.operation == types::RuntimeTopologyOperationV1::Add)
    );
    Ok(Proof {
        pre: subject.to_string(),
        post: post.to_string(),
        plan: plan.plan_digest.to_string(),
        topology: run.candidate_digest.to_string(),
        original: checkpoint.digest().to_string(),
        children: states.iter().map(|x| x.digest().to_string()).collect(),
        deltas: run.deltas.len(),
    })
}
