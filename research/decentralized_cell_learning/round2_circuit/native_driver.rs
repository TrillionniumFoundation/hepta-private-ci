//! Actual conditional numerical execution; no network or effect authority.
mod native_input;
#[path = "../../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs"]
mod route;

use std::cell::Cell;
use std::fs::OpenOptions;
use std::io::BufWriter;
use std::io::Write;
use std::path::Path;
use std::rc::Rc;
use std::time::Instant;

use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use native_input::Model;
use native_input::Query;
use native_input::Request;
use native_input::Result;
use route::CellCircuitBranchV1;
use route::CellCircuitDecisionV1;
use route::CellCircuitRoutePolicyV1;
use serde_json::json;
use serde_json::Value;

#[derive(Default)]
struct Counts {
    encoder: Rc<Cell<u64>>,
    route_attempts: u64,
    route_completed: u64,
    policy_decisions_completed: u64,
    selected_attempts: u64,
    selected_completed: u64,
    direct_attempts: u64,
    direct_completed: u64,
}

impl Counts {
    fn value(&self) -> Value {
        json!({"encoder_driver_calls": self.encoder.get(),
            "route_api_attempts": self.route_attempts, "route_api_completed": self.route_completed,
            "policy_decisions_completed": self.policy_decisions_completed,
            "selected_api_attempts": self.selected_attempts, "selected_api_completed": self.selected_completed,
            "direct_head_attempts": self.direct_attempts, "direct_head_completed": self.direct_completed})
    }

    fn direct(
        &mut self,
        head: &CellHeadV1,
        batch: &SharedFeatureBatchV1,
    ) -> Result<CellHeadOutputV1> {
        self.direct_attempts += 1;
        let output = head.evaluate(batch)?;
        self.direct_completed += 1;
        Ok(output)
    }
}

struct SuppliedFeatures(Rc<Cell<u64>>);

impl SharedEncoderDriver for SuppliedFeatures {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.0.set(self.0.get() + 1);
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}

struct Plan {
    batch: SharedFeatureBatchV1,
    decisions: Vec<CellCircuitDecisionV1>,
    selected: Option<usize>,
}

fn request(query: &Query, model: &Model) -> Result<SharedEncoderRequestV1> {
    Ok(SharedEncoderRequestV1 {
        request_id: StableId::new(&query.request_id)?,
        generation: model.generation,
        encoder_digest: model.encoder,
        input_digest: canonical_shared_encoder_input_digest_v1(&query.features_q24),
        input_features_q24: query.features_q24.clone(),
    })
}

fn policies(model: &Model, actions: &[String]) -> Result<Vec<CellCircuitRoutePolicyV1>> {
    let mut offset = 0;
    model
        .widths
        .iter()
        .enumerate()
        .map(|(block, width)| {
            let children = model
                .experts
                .iter()
                .enumerate()
                .map(|(i, heads)| {
                    Ok(CellCircuitBranchV1 {
                        edge_id: StableId::new(format!("expert-{i}"))?,
                        head: heads[block].clone(),
                    })
                })
                .collect::<Result<Vec<_>>>()?;
            let schema = serde_json::to_vec(&actions[offset..offset + width])?;
            offset += width;
            Ok(CellCircuitRoutePolicyV1::greedy(
                model.router.clone(),
                children,
                StableId::new("abstain")?,
                Digest32::of_bytes(b"round2.cached-q24-features.v1"),
                Digest32::of_bytes(&schema),
            )?)
        })
        .collect()
}

fn evaluate_policies(
    policies: &[CellCircuitRoutePolicyV1],
    batch: &SharedFeatureBatchV1,
    counts: &mut Counts,
) -> Result<Vec<CellCircuitDecisionV1>> {
    if policies.is_empty() {
        return Ok(Vec::new());
    }
    #[cfg(hepta_shared_router)]
    {
        counts.route_attempts += 1;
        let decisions = CellCircuitRoutePolicyV1::evaluate_routes_shared_router(policies, batch)?;
        counts.route_completed += 1;
        counts.policy_decisions_completed += decisions.len() as u64;
        Ok(decisions)
    }
    #[cfg(not(hepta_shared_router))]
    {
        policies
            .iter()
            .map(|policy| {
                counts.route_attempts += 1;
                let decision = policy.evaluate_route(batch)?;
                counts.route_completed += 1;
                counts.policy_decisions_completed += 1;
                Ok(decision)
            })
            .collect()
    }
}

fn run(args: &[String], counts: &mut Counts, start: Instant) -> Result<Value> {
    if args.len() != 4 {
        return Err("usage: native_driver mode request.json journal.jsonl".into());
    }
    let mode = args[1].as_str();
    if ![
        "pooled",
        "fixed",
        "random",
        "dense_mean",
        "learned_lazy",
        "learned_eager",
        "binding_probe_request",
        "binding_probe_features",
    ]
    .contains(&mode)
    {
        return Err("unknown execution mode".into());
    }
    let (input, raw) = Request::read(Path::new(&args[2]))?;
    let model = input.model()?;
    let learned = mode.starts_with("learned_") || mode.starts_with("binding_probe_");
    let policies = if learned {
        policies(&model, &input.action_ids)?
    } else {
        Vec::new()
    };
    let loaded_ns = start.elapsed().as_nanos();
    let mut owner = SharedEncoderOwnerV1::new(
        model.encoder,
        model.generation,
        SuppliedFeatures(Rc::clone(&counts.encoder)),
    )?;
    let mut journal = if learned {
        Some(BufWriter::with_capacity(
            65_536,
            OpenOptions::new()
                .create_new(true)
                .write(true)
                .open(&args[3])?,
        ))
    } else {
        None
    };
    let mut plans = Vec::with_capacity(input.queries.len());
    for query in &input.queries {
        let selected = match mode {
            "pooled" => Some(0),
            "fixed" => Some(input.fixed_expert),
            "random" => {
                let digest = Digest32::of_bytes(
                    format!("hepta-circuit-random-v1:41:{}", query.source_id).as_bytes(),
                );
                let prefix: [u8; 8] = digest.as_array()[..8].try_into()?;
                Some((u64::from_be_bytes(prefix) % model.experts.len() as u64) as usize)
            }
            _ => None,
        };
        let mut roster = Vec::new();
        if learned {
            roster.push(model.router.cell_id().clone());
        }
        for (i, heads) in model.experts.iter().enumerate() {
            if selected.is_none() || selected == Some(i) {
                roster.extend(heads.iter().map(|head| head.cell_id().clone()));
            }
        }
        let batch = owner.encode_for_cells(&request(query, &model)?, &roster)?;
        let mut decisions = Vec::new();
        let mut selected = selected;
        for (block, decision) in evaluate_policies(&policies, &batch, counts)?
            .into_iter()
            .enumerate()
        {
            let index: usize = decision
                .selected_edge()
                .as_str()
                .strip_prefix("expert-")
                .ok_or("unexpected abstention")?
                .parse()?;
            if selected.is_some_and(|prior| prior != index) {
                return Err("block routers disagree".into());
            }
            selected = Some(index);
            serde_json::to_writer(
                journal.as_mut().ok_or("missing route journal")?,
                &json!({
                "request_id": query.request_id, "block": block, "expert": index,
                "policy_digest": decision.policy_digest().to_string(),
                "decision_digest": decision.decision_digest().to_string(),
                "router_action_digest": decision.router_output().action_digest.to_string()}),
            )?;
            journal
                .as_mut()
                .ok_or("missing route journal")?
                .write_all(b"\n")?;
            decisions.push(decision);
        }
        plans.push(Plan {
            batch,
            decisions,
            selected,
        });
    }
    if let Some(journal) = &mut journal {
        journal.flush()?;
        journal.get_ref().sync_all()?;
        // The newly created journal's directory entry must also survive a crash.
        let parent = Path::new(&args[3])
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or(Path::new("."));
        std::fs::File::open(parent)?.sync_all()?;
    }
    let journal_bytes = journal
        .as_ref()
        .map(|file| file.get_ref().metadata().map(|m| m.len()))
        .transpose()?
        .unwrap_or(0);
    let planned_ns = start.elapsed().as_nanos();
    if mode.starts_with("binding_probe_") {
        let mut changed = request(&input.queries[0], &model)?;
        if mode == "binding_probe_request" {
            changed.request_id = StableId::new(format!("{}-changed", changed.request_id.as_str()))?;
        } else {
            changed.input_features_q24[0] += 1;
            changed.input_digest =
                canonical_shared_encoder_input_digest_v1(&changed.input_features_q24);
        }
        let batch = owner.encode_for_cells(&changed, plans[0].batch.cell_ids())?;
        counts.selected_attempts += 1;
        policies[0].evaluate_selected(&plans[0].decisions[0], &batch)?;
        return Err("changed binding unexpectedly accepted".into());
    }
    let mut rows = Vec::with_capacity(plans.len());
    let mut discarded = Vec::new();
    for plan in &plans {
        let mut scores = Vec::new();
        let mut action_digests = Vec::new();
        if mode == "dense_mean" {
            for (block, width) in model.widths.iter().enumerate() {
                let mut sums = vec![0_i128; *width];
                for heads in &model.experts {
                    let output = counts.direct(&heads[block], &plan.batch)?;
                    action_digests.push(output.action_digest.to_string());
                    for (sum, score) in sums
                        .iter_mut()
                        .zip(output.action_logits_q24.iter().copied())
                    {
                        *sum += i128::from(score);
                    }
                }
                scores.extend(
                    sums.into_iter()
                        .map(|sum| (sum / model.experts.len() as i128) as i64),
                );
            }
        } else {
            let selected = plan.selected.ok_or("missing selected expert")?;
            for (block, head) in model.experts[selected].iter().enumerate() {
                if mode == "learned_eager" {
                    for (i, heads) in model.experts.iter().enumerate() {
                        if i != selected {
                            discarded.extend_from_slice(
                                counts
                                    .direct(&heads[block], &plan.batch)?
                                    .action_digest
                                    .as_array(),
                            );
                        }
                    }
                }
                let output = if learned {
                    counts.selected_attempts += 1;
                    let output = policies[block]
                        .evaluate_selected(&plan.decisions[block], &plan.batch)?
                        .ok_or("unexpected selected abstention")?;
                    counts.selected_completed += 1;
                    output
                } else {
                    counts.direct(head, &plan.batch)?
                };
                action_digests.push(output.action_digest.to_string());
                scores.extend(output.action_logits_q24.iter().copied());
            }
        }
        rows.push(
            json!({"request_id": plan.batch.request_id().as_str(), "selected_expert": plan.selected,
            "scores_q24": scores, "action_digests": action_digests}),
        );
    }
    Ok(
        json!({"mode": mode, "shared_router": cfg!(hepta_shared_router),
        "request_sha256": Digest32::of_bytes(&raw).to_string(),
        "journal_bytes": journal_bytes, "discarded_output_digest": Digest32::of_bytes(&discarded).to_string(),
        "phase_ns": {"load_and_model": loaded_ns, "batch_route_and_journal": planned_ns-loaded_ns,
            "expert_and_response_build": start.elapsed().as_nanos()-planned_ns}, "rows": rows}),
    )
}

fn main() {
    let start = Instant::now();
    let mut counts = Counts::default();
    let result = run(&std::env::args().collect::<Vec<_>>(), &mut counts, start);
    let (mut value, failed) = match result {
        Ok(value) => (value, false),
        Err(error) => (json!({"error": error.to_string()}), true),
    };
    value["status"] = json!(if failed { "error" } else { "ok" });
    value["counters"] = counts.value();
    value["driver_before_serialization_ns"] = json!(start.elapsed().as_nanos());
    println!(
        "{}",
        serde_json::to_string(&value).expect("bounded response serialization")
    );
    if failed {
        std::process::exit(1);
    }
}
