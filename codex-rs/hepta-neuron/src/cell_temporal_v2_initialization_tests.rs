//! Process-local test policy for an externally pinned pair of first steps.
//! A phase may exit immediately after a durable commit, without returning a
//! receipt to its parent. Only this test's own short-lived child can do that.
use super::*;
use crate::CellInitializationProgressV1 as Progress;
use pretty_assertions::assert_eq;
use std::io::Write;

const INIT_ENV: &str = "HEPTA_TEST_TEMPORAL_V2_INITIALIZE";

fn plan() -> [CellStepInputV1; 2] {
    [query("child", MEMORY, 50, 1), query("child", PEER, 51, 0)]
}

fn choose(
    source: &Owner,
    child: &Owner,
    steps: &[CellStepInputV1],
    index: usize,
    packet: &[u8],
) -> Result<bool, CellExecutionError> {
    let expected = table("child", recipe(packet));
    let bound = child
        .version_vector()
        .iter()
        .zip(&expected)
        .all(|((id, digest), row)| {
            id == &row.scope.cell_id && *digest == checked(row.definition.semantic_digest())
        });
    Ok(bound && steps == plan() && index < steps.len() && selected(source, packet)?)
}

fn commit_without_ack(index: usize) -> ! {
    let packet = checked(fs::read("proposal"));
    let left = table("origin", definition_v2());
    let right = table("child", recipe(&packet));
    let (a, b) = (pins(&left), pins(&right));
    let source = open_run("origin", left, false);
    let mut child = open_run("child", right, index == MEMORY);
    let steps = plan();
    let prior = (index == PEER).then(|| checked(child.witnessed_step(&steps[MEMORY])));
    for (slot, q) in steps.iter().enumerate() {
        let state = checked(child.snapshot(&q.scope));
        assert_eq!(state.revision, u64::from(slot < index));
        assert_eq!(state.checkpoint.is_some(), slot < index);
    }
    let mut p = Ports::new();
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut child,
        &a,
        &b,
        d("frontier"),
        Some(d("retired")),
    ));
    assert_eq!(checked(link.progress()), CellFrontierProgressV1::Hold);
    let result = checked(link.initialize_one_if_selected(
        &steps,
        &CellRoleEncoderV1(&p.enc),
        &mut p.model,
        || steps[index].monotonic_micros + 1,
        |source, child, actual, next| {
            assert_eq!(index, next);
            choose(source, child, actual, next, &packet)
        },
    ));
    let Progress::Committed {
        index: committed,
        receipt,
    } = result
    else {
        panic!("expected a new first commit");
    };
    assert_eq!(committed, index);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    let after = checked(child.witnessed_step(&steps[index]));
    assert_eq!(after.receipt, *receipt);
    assert_eq!(after.partition_snapshot.revision, 1);
    if let Some(prior) = prior {
        let first = checked(child.witnessed_step(&steps[MEMORY]));
        assert_eq!(first.receipt, prior.receipt);
        assert_eq!(first.partition_snapshot, prior.partition_snapshot);
        assert_eq!(first.shared_frame_anchor, after.shared_frame_anchor);
        assert!(prior.shared_frame_anchor.sequence < after.shared_frame_anchor.sequence);
        p.counts(0, 1);
    } else {
        assert_eq!(after.receipt.bundle_digest, Digest32::of_bytes(&packet));
        assert!(
            checked(child.snapshot(&steps[PEER].scope))
                .checkpoint
                .is_none()
        );
        p.counts(1, 0);
    }
    // No saved receipt, handoff token or next index. Exit without dropping
    // either owner. The caller must recover solely from the original files.
    let mut stdout = std::io::stdout().lock();
    checked(writeln!(stdout, "DURABLE_SLOT index={index}"));
    checked(stdout.flush());
    std::process::exit(0)
}

fn examine(phase: &str) {
    let packet = checked(fs::read("proposal"));
    let left = table("origin", definition_v2());
    let right = table("child", recipe(&packet));
    let (a, b) = (pins(&left), pins(&right));
    let source = open_run("origin", left, false);
    let mut child = open_run("child", right, false);
    let steps = plan();
    let mut p = Ports::new();
    let already = checked(child.witnessed_step(&steps[MEMORY]));
    assert_eq!(already.partition_snapshot.revision, 1);
    assert_eq!(already.receipt.bundle_digest, Digest32::of_bytes(&packet));
    if phase == "defer" {
        assert!(checked(choose(&source, &child, &steps, PEER, &packet)));
        let step = steps[PEER].clone();
        let now = step.monotonic_micros + 1;
        let ready = checked(child.prepare_deferred_step(&CellRoleEncoderV1(&p.enc), step, now));
        let CellDeferredPreparationV1::Ready(prepared) = ready else {
            panic!("expected an unadmitted peer");
        };
        let pending = checked(child.admit_deferred_step(*prepared, now));
        assert_eq!(pending.input(), &steps[PEER]);
        assert_eq!(p.model.sparse.executions, 0);
        return;
    }
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut child,
        &a,
        &b,
        d("frontier"),
        Some(d("retired")),
    ));
    let mut selected_count = 0;
    let result = link.initialize_one_if_selected(
        &steps,
        &CellRoleEncoderV1(&p.enc),
        &mut p.model,
        || panic!("no execution permitted"),
        |source, child, actual, next| {
            assert_eq!(phase, "decline");
            assert_eq!(next, PEER);
            assert!(checked(choose(source, child, actual, next, &packet)));
            selected_count += 1;
            Ok(false)
        },
    );
    assert_eq!(selected_count, usize::from(phase == "decline"));
    match phase {
        "decline" | "retired" => {
            assert_eq!(checked(result), Progress::Hold);
            assert_eq!(checked(link.progress()), CellFrontierProgressV1::Hold);
            let next = checked(link.step_if_current(
                &CellRoleEncoderV1(&p.enc),
                &mut p.model,
                query("child", MEMORY, 65, 0),
                || panic!("no clock"),
                |_, _, _| panic!("incomplete cohort"),
            ));
            assert!(next.is_none());
            assert_eq!(checked(child.snapshot(&steps[PEER].scope)).revision, 0);
        }
        "pending" => {
            assert_eq!(result, Err(CellExecutionError::InferencePending));
            assert_eq!(link.progress(), Err(CellExecutionError::InferencePending));
        }
        "complete" => {
            assert_eq!(checked(result), Progress::Complete);
            assert_eq!(
                checked(link.progress()),
                CellFrontierProgressV1::CheckSelection
            );
            let peer = checked(child.witnessed_step(&steps[PEER]));
            assert_eq!(peer.partition_snapshot.revision, 1);
            assert_eq!(already.shared_frame_anchor, peer.shared_frame_anchor);
        }
        _ => panic!("unknown phase"),
    }
    p.counts(0, 0);
}

fn continue_after_pair() {
    let packet = checked(fs::read("proposal"));
    let left = table("origin", definition_v2());
    let right = table("child", recipe(&packet));
    let (a, b) = (pins(&left), pins(&right));
    let source = open_run("origin", left, false);
    let mut child = open_run("child", right, false);
    let steps = plan();
    let first = checked(child.witnessed_step(&steps[MEMORY]));
    remember(&child, &steps[PEER], "peer.commit");
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut child,
        &a,
        &b,
        d("frontier"),
        Some(d("retired")),
    ));
    let step = query("child", MEMORY, 65, 0);
    let mut p = Ports::new();
    let result = checked(link.step_if_current(
        &CellRoleEncoderV1(&p.enc),
        &mut p.model,
        step.clone(),
        || 66,
        |source, child, input| {
            assert_eq!(input, &step);
            Ok(
                checked(child.witnessed_step(&steps[MEMORY])).receipt == first.receipt
                    && selected(source, &packet)?,
            )
        },
    ));
    let next = checked(result.ok_or("continuation held"));
    assert_eq!(next.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(next.checkpoint_before, first.receipt.checkpoint_after);
    let late = checked(link.initialize_one_if_selected(
        &steps,
        &CellRoleEncoderV1(&p.enc),
        &mut p.model,
        || panic!("already advanced"),
        |_, _, _, _| panic!("later state cannot initialize"),
    ));
    assert_eq!(late, Progress::Hold);
    remember(&child, &step, "fraction.commit");
    p.counts(1, 0);
}

fn scenario(case: &str, label: &str, phases: &[&str]) {
    if let Some(value) = std::env::var_os(INIT_ENV) {
        let phase = checked(value.into_string());
        let cwd = checked(std::env::current_dir());
        assert!(
            cwd.file_name()
                .is_some_and(|n| n.to_string_lossy().starts_with("hepta-cell-journal-"))
        );
        assert!(phases.contains(&phase.as_str()));
        match phase.as_str() {
            "first" => commit_without_ack(MEMORY),
            "second" => commit_without_ack(PEER),
            "decline" | "complete" | "defer" | "pending" | "retired" => examine(&phase),
            "continue" => continue_after_pair(),
            name if name.starts_with("host-") => selected::run(name),
            _ => stage(&phase),
        }
        return;
    }
    let temp = Fixture::new();
    let exe = checked(std::env::current_exe());
    for &phase in phases {
        let read_only = matches!(
            phase,
            "decline"
                | "complete"
                | "gap"
                | "cold-history"
                | "pending"
                | "retired"
                | "host-declined"
                | "host-replay"
                | "host-changed"
                | "host-stopped"
                | "host-closed"
                | "host-archived"
                | "host-pending"
        );
        let before = read_only.then(|| image(&temp));
        let out = checked(
            Command::new(&exe)
                .current_dir(&temp.0)
                .env(INIT_ENV, phase)
                .args(["--exact", case, "--nocapture", "--test-threads=1"])
                .output(),
        );
        assert!(
            out.status.success(),
            "phase {phase}: {} {}",
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        );
        let log = String::from_utf8_lossy(&out.stdout);
        let early = matches!(phase, "first" | "second");
        if early {
            let index = usize::from(phase == "second");
            assert!(log.contains(&format!("DURABLE_SLOT index={index}")));
            assert!(!log.contains("test result:"));
        } else {
            assert!(log.contains("1 passed; 0 failed; 0 ignored;"));
        }
        if let Some(before) = before {
            assert_eq!(before, image(&temp));
        }
        if label.starts_with("host-") {
            println!(
                "LEARN249 case={label} phase={phase} read_only={read_only} exit=0 early={early}"
            );
        } else {
            println!(
                "LEARN241 case={label} phase={phase} read_only={read_only} exit=0 early={early}"
            );
        }
    }
}

#[test]
fn resume_only_uncommitted_slots_then_consume_and_retire() {
    scenario(
        concat!(
            module_path!(),
            "::resume_only_uncommitted_slots_then_consume_and_retire"
        )
        .split_once("::")
        .map_or("", |(_, case)| case),
        "resume",
        &[
            "propose",
            "first",
            "decline",
            "second",
            "complete",
            "continue",
            "advance",
            "consume",
            "retire-source",
            "gap",
            "reset-memory",
            "reset-sparse",
            "cold-history",
        ],
    );
}

#[test]
fn source_retirement_holds_unfinished_initialization() {
    scenario(
        concat!(
            module_path!(),
            "::source_retirement_holds_unfinished_initialization"
        )
        .split_once("::")
        .map_or("", |(_, case)| case),
        "retired",
        &["propose", "first", "retire-source", "retired"],
    );
}

#[test]
fn pending_peer_needs_readback_after_restart() {
    scenario(
        concat!(
            module_path!(),
            "::pending_peer_needs_readback_after_restart"
        )
        .split_once("::")
        .map_or("", |(_, case)| case),
        "pending",
        &["propose", "first", "defer", "pending"],
    );
}

#[path = "cell_temporal_v2_selected_tests.rs"]
mod selected;
