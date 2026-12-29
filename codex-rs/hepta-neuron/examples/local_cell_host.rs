//! Explicit opt-in, single-command development client of the selected Cell API.
//! Run only in a caller-controlled disposable local copy with the original
//! matching witness files. Open may finish recovery. The client cannot run
//! fresh inference. Retirement is a separate explicit write to one local slot.
//! A pinned document identifies inputs and gives no execution authority.
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_neuron as api;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleMetricProfileV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Digest32;
use serde_json::json;
use std::error::Error;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;

#[path = "../src/cell_local_document.rs"]
mod document;
#[path = "../src/cell_local_recovery.rs"]
mod recovery;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
type Bound = CellRoleKernelV1<CellMixedKernelV1>;
type Run = CellPopulationRunV1<FileAnchorWitnessStore, Bound>;
type State = CellHostProgressV1;

// Bind only the two documented local profiles. Check the caller's original
// definition identity (including role and metric profile) on both owners.
fn partition(item: &document::Slot, active: Digest32) -> Result<CellJournalPartitionV1<Bound>> {
    let scope = item.pin.scope.clone();
    let base = item.definition.clone();
    let (family, role) = match &base.native {
        CellMixedKernelV1::TemporalV2(_) => (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
        CellMixedKernelV1::Sparse(_) => (CellFamilyV1::Learning, CellRoleV1::Plasticity),
        CellMixedKernelV1::Temporal(_) => return Err("unsupported role".into()),
    };
    let metrics = CellRoleMetricProfileV1::standard_for_role(
        role,
        item.objective,
        item.baseline,
        item.acceptance,
        item.window,
    );
    let capability_profile = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: item.observations,
        output_schema_digest: item.output,
        state_schema_digest: base.state_schema_digest,
        input_port_digest: item.input_port,
        output_port_digest: item.output_port,
        termination_port_digest: item.terminal,
        owner_module: item.owner.clone(),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role: None,
        objective_digest: item.objective,
        resource_budget_digest: item.budget,
        evaluation_profile_digest: metrics.content_digest().map_err(|_| "invalid profile")?,
        authority: AuthorityPosture::DENY_ALL,
    };
    let typed = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope.digest(),
        lineage_digest: item.lineage,
        role,
        owner_module: item.owner.clone(),
        capability_profile,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: item.abi,
        objective_digest: item.objective,
        fallback_role: None,
        evidence_owner: item.evidence_owner.clone(),
        authority: AuthorityPosture::DENY_ALL,
    };
    let definition = base.bind_role(family, &scope, typed, metrics)?;
    if definition.semantic_digest()? != item.pin.definition_digest
        || definition.runtime.generation != item.pin.generation
    {
        return Err("caller pin mismatch".into());
    }
    Ok(CellJournalPartitionV1 {
        scope,
        definition,
        source_frontier: active,
        writer_epoch: item.pin.writer_epoch,
    })
}

fn open(name: &str, owner: &document::Owner, active: Digest32) -> Result<Run> {
    let specs = owner
        .slots
        .iter()
        .map(|p| partition(p, active))
        .collect::<Result<Vec<_>>>()?;
    let file = |suffix: &str| -> Result<File> {
        let path = format!("{name}.{suffix}");
        let info = std::fs::symlink_metadata(&path)?;
        if !info.is_file() || info.len() == 0 {
            return Err("existing regular files required".into());
        }
        Ok(OpenOptions::new().read(true).write(true).open(path)?)
    };
    let witness = FileAnchorWitnessStore::open(
        file("witness")?,
        JournalScope {
            scope_digest: owner.witness_scope,
            objective_digest: owner.witness_objective,
        },
        owner.witness_generation,
        owner.witness_limit,
    )?;
    Ok(Run::open_with_kernel(
        file("journal")?,
        witness,
        specs,
        owner.journal_limit,
    )?)
}

// An observation client has neither an encoder nor a dispatching port.
struct Disabled;
impl CellInputEncoderV1<Bound> for Disabled {
    fn encode(
        &self,
        _: &CellEncodingRequestV1<'_, Bound>,
    ) -> std::result::Result<CellEncodedInputV1, CellExecutionError> {
        Err(CellExecutionError::EncodingMismatch)
    }
}
impl NeuronInferenceControlPort for Disabled {
    fn execute_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> std::result::Result<NeuronFeatureReceiptV1, NeuronModelError> {
        Err(NeuronModelError::Unavailable)
    }
}

fn show(state: &State, pins: &[CellFrontierSlotV1]) -> Result<String> {
    Ok(match state {
        State::Hold => "hold".to_owned(),
        State::Initialize(i) => format!("initialize-{i}"),
        State::Continue => "continue".to_owned(),
        State::Retire(scope) => format!(
            "retire-{}",
            pins.iter().position(|p| &p.scope == scope).ok_or("scope")?
        ),
        State::Closed => "closed".to_owned(),
    })
}

enum Action {
    Status,
    CheckFirst,
    CheckNext,
    Replay,
    Retire(usize),
    Recover {
        control_pin: Digest32,
        now_micros: u64,
    },
}

fn main() -> Result<()> {
    let mut args = std::env::args().skip(1);
    if args.next().as_deref() != Some("--local-development-v1") {
        return Err("explicit local opt-in required".into());
    }
    let action = match args.next().as_deref() {
        Some("recover-local-v2") => Action::Recover {
            control_pin: args
                .next()
                .ok_or("original control pin")?
                .parse()
                .map_err(|_| "control digest")?,
            now_micros: args.next().ok_or("original development clock")?.parse()?,
        },
        Some("status") => Action::Status,
        Some("check-first") => Action::CheckFirst,
        Some("check-next") => Action::CheckNext,
        Some("replay-current") => Action::Replay,
        Some("retire-local-slot") => Action::Retire(args.next().ok_or("slot index")?.parse()?),
        _ => return Err("unknown action".into()),
    };
    let path = args.next().ok_or("caller document path")?;
    let pin = args.next().ok_or("caller digest")?;
    if args.next().is_some() {
        return Err("unexpected arguments".into());
    }
    let mut raw = Vec::new();
    const LIMIT: u64 = 2 * 1024 * 1024;
    File::open(path)?.take(LIMIT + 1).read_to_end(&mut raw)?;
    if raw.len() as u64 > LIMIT || Digest32::of_bytes(&raw).to_string() != pin {
        return Err("expected original document".into());
    }
    let doc = document::Document::parse(&raw)?;
    let pins = |o: &document::Owner| o.slots.iter().map(|s| s.pin.clone()).collect::<Vec<_>>();
    let (a, b) = (pins(&doc.origin), pins(&doc.child));
    if let Action::Retire(i) = action {
        b.get(i).ok_or("retirement index")?;
    }
    let plan = CellHostPlanV1 {
        source_step: &doc.source_step,
        source_header: doc.source_header,
        source_head: doc.source_head,
        initial: &doc.initial,
    };
    let source = open("origin", &doc.origin, doc.active)?;
    let mut child = open("child", &doc.child, doc.active)?;
    let mut link =
        CellFrontierLinkV1::attach(&source, &mut child, &a, &b, doc.active, Some(doc.retired))?;
    // An outstanding continuation blocks all ordinary commands. Only this
    // explicit development action can inspect its original control record.
    if let Action::Recover {
        control_pin,
        now_micros,
    } = action
    {
        let slot = doc
            .child
            .slots
            .iter()
            .find(|s| s.pin.scope == doc.next.scope)
            .ok_or("scope")?;
        let spec = partition(slot, doc.active)?;
        let mut reader = recovery::LocalReadback {
            control_pin,
            principal: slot.pin.scope.principal_digest,
            semantic: canonical_cell_step_request_digest_v1(&spec.definition, &doc.next)?,
            epoch: slot.pin.writer_epoch,
            read_request: None,
            read_receipt: None,
        };
        let mut checked = false;
        let result = link.recover_selected(
            &plan,
            &recovery::TraceInput,
            &mut reader,
            doc.next.clone(),
            || now_micros,
            |_, _, request| {
                checked = true;
                Ok(request == &doc.next)
            },
        );
        let (status, current) = match result {
            Err(CellExecutionError::InferencePending) => ("pending", None),
            Err(e) => return Err(e.into()),
            Ok(None) => ("hold", None),
            Ok(Some(receipt)) => {
                let witnessed = child.witnessed_step(&doc.next)?;
                if witnessed.receipt != receipt || receipt.authority != AuthorityPosture::DENY_ALL {
                    return Err("decision mismatch".into());
                }
                let state = if reader.read_receipt.is_some() {
                    "recovered"
                } else {
                    "current"
                };
                (
                    state,
                    Some(json!({
                        "sequence":witnessed.shared_frame_anchor.sequence,
                        "head":witnessed.shared_frame_anchor.checkpoint_digest.to_string(),
                        "request":receipt.semantic_request_digest.to_string(),
                        "checkpoint":receipt.checkpoint_after.to_string(),
                        "revision":witnessed.partition_snapshot.revision,
                        "queue":receipt.cost.queue_age_micros,
                        "latency":receipt.cost.model_latency_micros,
                        "late":receipt.deadline_exceeded,
                    })),
                )
            }
        };
        println!(
            "{}",
            json!({"status":status,"policy_checked":checked,"current":current,
             "read_request":reader.read_request.map(|d|d.to_string()),
             "read_receipt":reader.read_receipt.map(|d|d.to_string()),
             "fresh_dispatch":false,"production":false})
        );
        return Ok(());
    }
    let before = link.host_progress(&plan)?;
    let mut checked = false;
    let mut witnessed = None;
    let mut changed = false;
    match action {
        Action::Recover { .. } => return Err("recovery route".into()),
        Action::Status => {}
        Action::CheckFirst => {
            let status = link.initialize_selected(
                &plan,
                &Disabled,
                &mut Disabled,
                || u64::MAX,
                |_, _, _| {
                    checked = true;
                    Ok(false)
                },
            )?;
            if status != CellInitializationProgressV1::Hold {
                return Err("unexpected initialization".into());
            }
        }
        Action::CheckNext | Action::Replay => {
            let receipt = link.step_selected(
                &plan,
                &Disabled,
                &mut Disabled,
                doc.next.clone(),
                || u64::MAX,
                |_, consumer, step| {
                    checked = true;
                    if matches!(action, Action::CheckNext) {
                        return Ok(false);
                    }
                    // Require the current witnessed receipt, not a historical match.
                    let actual = consumer.witnessed_step(step)?;
                    if actual.receipt.authority != AuthorityPosture::DENY_ALL {
                        return Ok(false);
                    }
                    witnessed = Some(actual);
                    Ok(true)
                },
            )?;
            if receipt.as_ref() != witnessed.as_ref().map(|v| &v.receipt) {
                return Err("replay identity".into());
            }
        }
        Action::Retire(index) => {
            let target = b.get(index).ok_or("missing slot")?;
            link.retire_selected_one(&plan, |scope, frontier, epoch| {
                checked = true;
                changed = scope == &target.scope
                    && frontier == doc.retired
                    && epoch == target.retired_epoch;
                Ok(changed)
            })?;
        }
    }
    let after = link.host_progress(&plan)?;
    if (after != before) != changed {
        return Err("unexpected transition".into());
    }
    let replay = witnessed.map(|v| {
        json!({
            "sequence":v.shared_frame_anchor.sequence,
            "head":v.shared_frame_anchor.checkpoint_digest.to_string(),
            "request":v.receipt.semantic_request_digest.to_string(),
            "checkpoint":v.receipt.checkpoint_after.to_string(),
            "revision":v.partition_snapshot.revision,
        })
    });
    println!(
        "{}",
        json!({"before":show(&before,&b)?,"after":show(&after,&b)?,"policy_checked":checked,
        "retired_one":changed,"replay":replay,"fresh_dispatch":false,"production":false})
    );
    Ok(())
}
