use std::path::Path;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_automation::CircuitActivationCompletionV2;
use codex_hepta_automation::CircuitDecisionReceiptV2;
use codex_hepta_automation::CircuitDefinitionV2;
use codex_hepta_automation::CircuitEdgeV2;
use codex_hepta_automation::CircuitFleetLeaseRefV1;
use codex_hepta_automation::CircuitNodeRoleV2;
use codex_hepta_automation::CircuitNodeV2;
use codex_hepta_automation::CircuitPortV2;
use codex_hepta_automation::TaskFlowFence;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_intelligence::CellCircuitDecisionV1;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;

use crate::native_profile::Profile;
use crate::native_profile::Result;
use crate::native_profile::digest;

const AGENT: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c58";

pub fn now() -> u64 {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_millis(),
    )
    .expect("epoch fits u64")
}

pub fn fence() -> Result<TaskFlowFence> {
    Ok(TaskFlowFence::new(
        AgentId::parse(AGENT)?,
        "local-numerical-qualification",
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        "qualification-only-fence",
    )?)
}

pub fn layout(output: &Path, phase: &str, profile: &Profile) -> Result<HeptaAgentLayout> {
    if phase == "prepare" {
        std::fs::create_dir(output)?;
        std::fs::write(output.join("profile.sha256"), profile.raw_digest.as_str())?;
    } else if std::fs::read_to_string(output.join("profile.sha256"))? != profile.raw_digest.as_str()
    {
        return Err("frozen profile changed before recovery".into());
    }
    let root = output.canonicalize()?;
    let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
    let agent = AgentId::parse(AGENT)?;
    if phase == "prepare" {
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace)?;
        let manifest = AgentManifest::new(
            agent,
            WorkspaceBinding::new(workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?;
        Ok(registry.register(manifest)?.layout)
    } else {
        Ok(FleetRegistry::open_existing(fleet)?
            .load_agent(&agent)?
            .layout)
    }
}

fn port(name: &str, schema: &Sha256Digest) -> CircuitPortV2 {
    CircuitPortV2::new(name, schema.clone()).expect("frozen port")
}

pub fn definitions(profile: &Profile) -> Result<(CircuitDefinitionV2, Vec<CircuitDefinitionV2>)> {
    let mut nodes = vec![
        CircuitNodeV2::new("router", CircuitNodeRoleV2::Decide).with_ports(
            vec![port("in", &profile.input_schema)],
            vec![port("features", &profile.input_schema)],
        ),
        CircuitNodeV2::new("success", CircuitNodeRoleV2::ExitSuccess)
            .with_ports(vec![port("in", &profile.output_schema)], vec![]),
        CircuitNodeV2::new("abstain", CircuitNodeRoleV2::ExitAbstain)
            .with_ports(vec![port("in", &profile.input_schema)], vec![]),
    ];
    let mut edges = vec![CircuitEdgeV2::new(
        profile.abstain_edge.as_str(),
        "router",
        "features",
        "abstain",
        "in",
    )];
    let resource =
        Sha256Digest::for_bytes(b"local-numerical-qualification-no-production-resource-authority");
    let mut children = Vec::new();
    for (index, branch) in profile.branches.iter().enumerate() {
        let name = format!("child-{index}");
        nodes.push(
            CircuitNodeV2::new(&name, CircuitNodeRoleV2::OrganCall).with_ports(
                vec![port("in", &profile.input_schema)],
                vec![port("logits", &profile.output_schema)],
            ),
        );
        edges.push(CircuitEdgeV2::new(
            branch.edge_id.as_str(),
            "router",
            "features",
            &name,
            "in",
        ));
        edges.push(CircuitEdgeV2::new(
            format!("return-{index}"),
            &name,
            "logits",
            "success",
            "in",
        ));
        children.push(CircuitDefinitionV2::new(
            format!("qual-child-{index}"),
            /*version*/ 1,
            /*predecessor_digest*/ None,
            /*compatibility_source_digest*/ None,
            "evaluate",
            vec![
                CircuitNodeV2::new("evaluate", CircuitNodeRoleV2::TransformGuard).with_ports(
                    vec![port("in", &profile.input_schema)],
                    vec![port("logits", &profile.output_schema)],
                ),
                CircuitNodeV2::new("success", CircuitNodeRoleV2::ExitSuccess)
                    .with_ports(vec![port("in", &profile.output_schema)], vec![]),
            ],
            vec![CircuitEdgeV2::new(
                "finish", "evaluate", "logits", "success", "in",
            )],
            vec![],
            digest(branch.head.head_digest()),
            digest(branch.head.head_digest()),
            resource.clone(),
            /*max_rounds*/ 1,
            /*max_activations*/ 2,
        )?);
    }
    let parent = CircuitDefinitionV2::new(
        "qual-cell-route",
        /*version*/ 1,
        /*predecessor_digest*/ None,
        /*compatibility_source_digest*/ None,
        "router",
        nodes,
        edges,
        vec![],
        digest(profile.policy.policy_digest()),
        digest(profile.policy.candidate_set_digest()),
        resource,
        /*max_rounds*/ 1,
        /*max_activations*/ 3,
    )?;
    if parent.compile_plan()?.authority_granted {
        return Err("unexpected authority".into());
    }
    Ok((parent, children))
}

pub fn qualification_lease(definition: &CircuitDefinitionV2) -> CircuitFleetLeaseRefV1 {
    let tag = Sha256Digest::for_bytes(b"local-fixture-not-a-signed-production-fleet-grant");
    CircuitFleetLeaseRefV1 {
        allocation_id: "qualification-allocation".into(),
        host_id: "local-qualification".into(),
        host_generation: 1,
        authority_epoch: 1,
        lease_generation: 1,
        expires_at_ms: now() + 3_600_000,
        semantic_digest: tag.clone(),
        verified_use_witness_digest: tag.clone(),
        resource_profile_digest: definition.resource_profile_digest.clone(),
        remaining_projection_digest: tag,
    }
}

pub fn completion(
    id: &str,
    output: Sha256Digest,
    receipt: Sha256Digest,
    selected: Option<String>,
) -> CircuitActivationCompletionV2 {
    CircuitActivationCompletionV2 {
        completion_id: id.into(),
        output_digest: output,
        receipt_digest: receipt,
        selected_edge_id: selected,
        decision_receipt: None,
        join_receipts: vec![],
        child_run_id: None,
        effect_step_id: None,
    }
}

pub fn route_completion(
    profile: &Profile,
    decision: &CellCircuitDecisionV1,
    feature_digest: Sha256Digest,
) -> Result<CircuitActivationCompletionV2> {
    if decision.policy_digest() != profile.policy.policy_digest()
        || !profile
            .policy
            .edge_ids()
            .any(|edge| edge == decision.selected_edge())
    {
        return Err("route policy mismatch".into());
    }
    let mut result = completion(
        "native-route",
        feature_digest,
        digest(decision.decision_digest()),
        Some(decision.selected_edge().to_string()),
    );
    result.decision_receipt = Some(CircuitDecisionReceiptV2 {
        candidate_set_digest: digest(profile.policy.candidate_set_digest()),
        policy_digest: digest(profile.policy.policy_digest()),
        model_receipt_digest: digest(decision.router_output().action_digest),
        selected_edge_id: decision.selected_edge().to_string(),
        propensity_micros: Some(1_000_000),
    });
    Ok(result)
}
