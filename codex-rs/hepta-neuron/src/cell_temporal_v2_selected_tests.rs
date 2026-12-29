//! Host inputs remain confined to the selected test process and fixture.
use super::*;
use crate as api;
#[path = "cell_local_document.rs"]
mod document;
#[path = "cell_local_control_tests.rs"]
mod local_control;
#[path = "cell_local_recovery.rs"]
mod recovery;
use crate::CellHostPlanV1;
use crate::CellHostProgressV1 as State;
use pretty_assertions::assert_eq;

fn freeze() {
    propose();
    let source = open_run("origin", table("origin", definition_v2()), false);
    let observed = checked(source.witnessed_step(&upstream()[MEMORY]));
    let mut bytes = observed.journal_header_digest.as_array().to_vec();
    bytes.extend_from_slice(&observed.shared_frame_anchor.sequence.to_be_bytes());
    bytes.extend_from_slice(observed.shared_frame_anchor.checkpoint_digest.as_array());
    store("selected", &bytes);
}

fn prior<'a>(step: &'a CellStepInputV1, initial: &'a [CellStepInputV1]) -> CellHostPlanV1<'a> {
    let bytes = checked(fs::read("selected"));
    assert_eq!(bytes.len(), 72);
    CellHostPlanV1 {
        source_step: step,
        source_header: Digest32::from_array(checked(bytes[..32].try_into())),
        source_head: JournalAnchor {
            sequence: u64::from_be_bytes(checked(bytes[32..40].try_into())),
            checkpoint_digest: Digest32::from_array(checked(bytes[40..].try_into())),
        },
        initial,
    }
}

pub(super) fn run(phase: &str) {
    if phase == "host-select" {
        freeze();
        return;
    }
    if let Some(action) = phase.strip_prefix("host-control-") {
        local_control::run(action);
        return;
    }
    let packet = checked(fs::read("proposal"));
    if phase == "host-file" {
        export_inputs(&packet);
        return;
    }
    let left = table("origin", definition_v2());
    let right = table("child", recipe(&packet));
    let (a, b) = (pins(&left), pins(&right));
    let mut source = open_run("origin", left, false);
    if phase == "host-refresh" {
        let mut ports = Ports::new();
        ports.apply(&mut source, &query("origin", PEER, 80, 0));
        ports.counts(0, 1);
        return;
    }
    let create = phase == "host-first";
    if create {
        assert!(checked(selected(&source, &packet)));
    }
    let mut child = open_run("child", right, create);
    let first = plan();
    let source_step = &upstream()[MEMORY];
    let contract = prior(source_step, &first);
    let mut ports = Ports::new();
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut child,
        &a,
        &b,
        d("frontier"),
        Some(d("retired")),
    ));
    let policy = |source: &Owner, child: &Owner, input: &CellStepInputV1| {
        let allowed = first.contains(input)
            || [65, 66, 76]
                .into_iter()
                .any(|t| &query("child", MEMORY, t, 0) == input);
        let bound = child
            .version_vector()
            .iter()
            .zip(&b)
            .all(|((id, digest), pin)| {
                id == &pin.scope.cell_id && digest == &pin.definition_digest
            });
        Ok(allowed && bound && selected(source, &packet)?)
    };
    match phase {
        "host-declined" | "host-first" | "host-second" => {
            let index = usize::from(!create);
            assert_eq!(
                checked(link.host_progress(&contract)),
                State::Initialize(index)
            );
            let result = checked(link.initialize_selected(
                &contract,
                &CellRoleEncoderV1(&ports.enc),
                &mut ports.model,
                || first[index].monotonic_micros + 1,
                |source, child, input| {
                    assert_eq!(input, &first[index]);
                    assert!(checked(policy(source, child, input)));
                    Ok(phase != "host-declined")
                },
            ));
            if phase == "host-declined" {
                assert_eq!(result, Progress::Hold);
                ports.counts(0, 0);
            } else {
                let Progress::Committed {
                    index: actual,
                    receipt,
                } = result
                else {
                    panic!("first step missing")
                };
                assert_eq!(actual, index);
                assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
                assert_eq!(
                    checked(child.witnessed_step(&first[index])).receipt,
                    *receipt
                );
                if create {
                    ports.counts(1, 0);
                } else {
                    remember(&child, &first[PEER], "peer.commit");
                    ports.counts(0, 1);
                }
            }
        }
        "host-next" | "host-follow" | "host-use" | "host-replay" => {
            let time = match phase {
                "host-next" => 65,
                "host-follow" => 66,
                _ => 76,
            };
            let input = query("child", MEMORY, time, 0);
            assert_eq!(checked(link.host_progress(&contract)), State::Continue);
            let result = checked(link.step_selected(
                &contract,
                &CellRoleEncoderV1(&ports.enc),
                &mut ports.model,
                input.clone(),
                || time + 1,
                policy,
            ));
            let used = checked(result.ok_or("missing continuation"));
            assert_eq!(used.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(used, checked(child.witnessed_step(&input)).receipt);
            match phase {
                "host-next" => remember(&child, &input, "fraction.commit"),
                "host-use" => remember(&child, &input, "use.commit"),
                _ => {}
            }
            if time == 76 {
                assert_eq!(used.representation.drive_q24[1], 10_824_010);
                verify_archive(&mut child);
            }
            ports.counts(usize::from(phase != "host-replay"), 0);
        }
        "host-pending" => {
            assert_eq!(
                link.host_progress(&contract),
                Err(CellExecutionError::InferencePending)
            );
            assert_eq!(
                link.initialize_selected(
                    &contract,
                    &CellRoleEncoderV1(&ports.enc),
                    &mut ports.model,
                    || panic!("pending"),
                    |_, _, _| panic!("pending")
                ),
                Err(CellExecutionError::InferencePending)
            );
            ports.counts(0, 0);
        }
        "host-changed" | "host-stopped" | "host-close-memory" | "host-close-peer"
        | "host-closed" | "host-archived" => {
            let expected = match phase {
                "host-changed" => State::Hold,
                "host-close-peer" => State::Retire(first[PEER].scope.clone()),
                "host-closed" | "host-archived" => State::Closed,
                _ => State::Retire(first[MEMORY].scope.clone()),
            };
            assert_eq!(checked(link.host_progress(&contract)), expected);
            let held = checked(link.step_selected(
                &contract,
                &CellRoleEncoderV1(&ports.enc),
                &mut ports.model,
                query("child", MEMORY, 100, 0),
                || panic!("stopped"),
                |_, _, _| panic!("stopped"),
            ));
            assert!(held.is_none());
            let mut approvals = 0;
            let status = checked(
                link.retire_selected_one(&contract, |scope, frontier, epoch| {
                    assert_eq!(State::Retire(scope.clone()), expected);
                    assert_eq!(frontier, d("retired"));
                    assert_eq!(epoch, 2);
                    approvals += 1;
                    Ok(phase != "host-stopped")
                }),
            );
            assert_eq!(approvals, usize::from(matches!(expected, State::Retire(_))));
            let next = match phase {
                "host-close-memory" => State::Retire(first[PEER].scope.clone()),
                "host-close-peer" | "host-closed" | "host-archived" => State::Closed,
                _ => State::Hold,
            };
            assert_eq!(status, next);
            if matches!(phase, "host-closed" | "host-archived") {
                for q in &first {
                    let snapshot = checked(child.snapshot(&q.scope));
                    assert_eq!(snapshot.writer_epoch, 2);
                    assert!(snapshot.checkpoint.is_none());
                }
                if phase == "host-archived" {
                    verify_archive(&mut child);
                }
            }
            ports.counts(0, 0);
        }
        _ => panic!("unexpected selected host phase"),
    }
}

fn exercise(name: &str, label: &str, phases: &[&str]) {
    let (_, module) = checked(module_path!().split_once("::").ok_or("module name"));
    scenario(&format!("{module}::{name}"), label, phases);
}

#[test]
fn host_selects_reopens_continues_replays_and_closes() {
    exercise(
        "host_selects_reopens_continues_replays_and_closes",
        "host-full",
        &[
            "host-select",
            "host-first",
            "host-declined",
            "host-second",
            "host-next",
            "host-follow",
            "host-use",
            "host-replay",
            "retire-source",
            "host-stopped",
            "host-close-memory",
            "host-close-peer",
            "host-archived",
        ],
    );
}

#[test]
fn host_retires_even_the_uninitialized_suffix() {
    exercise(
        "host_retires_even_the_uninitialized_suffix",
        "host-partial",
        &[
            "host-select",
            "first",
            "retire-source",
            "host-stopped",
            "host-close-memory",
            "host-close-peer",
            "host-closed",
        ],
    );
}

#[test]
fn host_reviews_a_changed_source_head_before_use() {
    exercise(
        "host_reviews_a_changed_source_head_before_use",
        "host-review",
        &[
            "host-select",
            "host-first",
            "host-second",
            "host-refresh",
            "host-changed",
        ],
    );
}

#[test]
fn host_keeps_deferred_peer_pending_on_reopen() {
    exercise(
        "host_keeps_deferred_peer_pending_on_reopen",
        "host-pending",
        &["host-select", "host-first", "defer", "host-pending"],
    );
}

fn document_owner(name: &str, trace: Trace) -> document::Owner {
    let rows = table(name, trace.clone());
    let expected = pins(&rows);
    let bases = [trace.into_mixed(), definition().into_mixed()];
    let slots = rows
        .iter()
        .zip(expected)
        .zip(bases)
        .map(|((spec, pin), mut base)| {
            base.cell_id = pin.scope.cell_id.clone();
            let binding = &spec.definition.native;
            let role = binding.role();
            let profile = binding.metric_profile();
            let cap = &role.capability_profile;
            assert_eq!(
                checked(base.clone().bind_role(
                    binding.family(),
                    &pin.scope,
                    role.clone(),
                    profile.clone()
                )),
                spec.definition
            );
            document::Slot {
                pin,
                definition: base,
                lineage: role.lineage_digest,
                abi: role.port_abi_digest,
                observations: cap.observation_schema_digest,
                output: cap.output_schema_digest,
                input_port: cap.input_port_digest,
                output_port: cap.output_port_digest,
                terminal: cap.termination_port_digest,
                owner: role.owner_module.clone(),
                evidence_owner: role.evidence_owner.clone(),
                objective: role.objective_digest,
                budget: cap.resource_budget_digest,
                baseline: profile.no_change_baseline_digest,
                acceptance: profile.acceptance_policy_digest,
                window: profile.future_window_digest,
            }
        })
        .collect();
    document::Owner {
        witness_scope: d("cell-owner-journal"),
        witness_objective: d("journal-owner"),
        witness_generation: checked(Generation::new(1)),
        witness_limit: 64,
        journal_limit: 96,
        slots,
    }
}

fn export_inputs(packet: &[u8]) {
    let source = open_run("origin", table("origin", definition_v2()), false);
    assert!(checked(selected(&source, packet)));
    let originals = upstream();
    let first = plan();
    let observed = prior(&originals[MEMORY], &first);
    for (filename, t) in [("next.json", 65), ("use.json", 76)] {
        let doc = document::Document {
            origin: document_owner("origin", definition_v2()),
            child: document_owner("child", recipe(packet)),
            active: d("frontier"),
            retired: d("retired"),
            source_step: observed.source_step.clone(),
            source_header: observed.source_header,
            source_head: observed.source_head,
            initial: first.to_vec(),
            next: query("child", MEMORY, t, 0),
        };
        let bytes = checked(doc.bytes());
        let parsed = checked(document::Document::parse(&bytes));
        assert_eq!(parsed.initial, first);
        assert_eq!(parsed.next, doc.next);
        assert_eq!(parsed.source_step, originals[MEMORY]);
        store(filename, &bytes);
    }
}

#[test]
fn host_exports_bound_local_documents_before_child_creation() {
    exercise(
        "host_exports_bound_local_documents_before_child_creation",
        "host-document",
        &["host-select", "host-file"],
    );
}
