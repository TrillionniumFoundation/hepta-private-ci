//! A host-selected V2 delay experiment. This module supplies test policy only.
use super::*;
use crate::cell_journal::tests::roles::describe;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::process::Command;
use std::time::Instant;

type Bound = CellRoleKernelV1<CellMixedKernelV1>;
type Owner = CellPopulationRunV1<FileAnchorWitnessStore, Bound>;
type Table = Vec<CellJournalPartitionV1<Bound>>;
type Trace = CellDefinitionV1<TemporalTraceConfigV2>;
const ENV: &str = "HEPTA_TEST_TEMPORAL_V2_SUCCESSOR";
const CASE: &str = "cell_journal::tests::temporal::v2::mixed::successor::typed_successor_consumes_fraction_then_retires_with_sparse_and_preserves_history";
const F: i128 = 1_i128 << 37;
const MEMORY: usize = 0;
const PEER: usize = 1;

fn store(path: &str, b: &[u8]) {
    let mut file = checked(OpenOptions::new().create_new(true).write(true).open(path));
    checked(file.write_all(b));
    checked(file.sync_all());
}

fn key(run: &str, slot: usize) -> CellScopeV1 {
    let mut key = scope(run);
    key.cell_id = id(if slot == MEMORY {
        "trace"
    } else {
        "plasticity"
    });
    key
}

fn table(run: &str, trace: Trace) -> Table {
    let roles = [
        (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
        (CellFamilyV1::Learning, CellRoleV1::Plasticity),
    ];
    [trace.into_mixed(), definition().into_mixed()]
        .into_iter()
        .enumerate()
        .map(|(i, mut base)| {
            let scope = key(run, i);
            base.cell_id = scope.cell_id.clone();
            let (family, role) = roles[i];
            let (mut desc, profile) = describe(&base, role);
            desc.scope_digest = scope.digest();
            CellJournalPartitionV1 {
                definition: checked(base.bind_role(family, &scope, desc, profile)),
                scope,
                source_frontier: d("frontier"),
                writer_epoch: 1,
            }
        })
        .collect()
}

fn open_run(run: &str, specs: Table, create: bool) -> Owner {
    let file = |suffix: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(create)
                .open(format!("{run}.{suffix}")),
        )
    };
    let witness = checked(FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope {
            scope_digest: d("cell-owner-journal"),
            objective_digest: d("journal-owner"),
        },
        checked(Generation::new(1)),
        64,
    ));
    checked(Owner::open_with_kernel(file("journal"), witness, specs, 96))
}

fn query(run: &str, slot: usize, t: u64, level: u8) -> CellStepInputV1 {
    version_input(
        if slot == MEMORY { 1 } else { 2 },
        &key(run, slot),
        t,
        level,
    )
}

struct Ports {
    enc: VersionEncoders,
    model: VersionControl,
}

impl Ports {
    fn new() -> Self {
        Self {
            enc: VersionEncoders {
                v1: TraceEncoder(Cell::new(0)),
                v2: TraceEncoderV2(Cell::new(0)),
            },
            model: VersionControl {
                trace: RecordedModel::default(),
                sparse: RecordedControl::new(),
            },
        }
    }

    fn apply(&mut self, run: &mut Owner, q: &CellStepInputV1) -> CellDecisionReceiptV1 {
        let r = checked(run.step(
            &CellRoleEncoderV1(&self.enc),
            &mut self.model,
            q.clone(),
            || q.monotonic_micros + 1,
        ));
        assert_eq!(r.authority, AuthorityPosture::DENY_ALL);
        r
    }

    fn counts(&self, traces: usize, sparse: usize) {
        assert_eq!(self.enc.v1.0.get(), 0);
        assert_eq!(self.enc.v2.0.get(), traces);
        assert_eq!(
            (self.model.trace.calls, self.model.sparse.executions),
            (traces, sparse)
        );
        assert_eq!((self.model.trace.reads, self.model.sparse.reads), (0, 0));
    }
}

fn upstream() -> [CellStepInputV1; 2] {
    [query("origin", MEMORY, 10, 1), query("origin", PEER, 40, 0)]
}

// The dataset is two exact, independently re-read current steps under one head.
// The Sparse operation supplies the peer clock, not a claimed reward or label.
fn observations(source: &Owner) -> Result<Vec<u8>, CellExecutionError> {
    let pair = upstream();
    let memory = source.witnessed_step(&pair[0])?;
    let peer = source.witnessed_step(&pair[1])?;
    assert_eq!(memory.shared_frame_anchor, peer.shared_frame_anchor);
    assert_eq!(memory.journal_header_digest, peer.journal_header_digest);
    assert_eq!(memory.receipt.source_frontier, peer.receipt.source_frontier);
    assert_eq!(memory.receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(peer.receipt.authority, AuthorityPosture::DENY_ALL);
    let Some(CellMixedCheckpointV1::TemporalV2(trace)) = &memory.partition_snapshot.checkpoint
    else {
        panic!("V2 checkpoint missing");
    };
    let Some(CellMixedCheckpointV1::Sparse(sparse)) = &peer.partition_snapshot.checkpoint else {
        panic!("Sparse checkpoint missing");
    };
    let mut data = b"fixture.temporal-v2.observations".to_vec();
    for digest in [
        memory.journal_header_digest,
        memory.shared_frame_anchor.checkpoint_digest,
        memory.receipt.source_frontier,
        memory.receipt.operation_digest,
        trace.digest(),
        peer.receipt.operation_digest,
        sparse.digest(),
    ] {
        data.extend_from_slice(digest.as_array());
    }
    for value in [
        memory.shared_frame_anchor.sequence,
        trace.monotonic_micros(),
        sparse.monotonic_micros(),
    ] {
        data.extend_from_slice(&value.to_be_bytes());
    }
    Ok(data)
}

fn parameters(delay: u64, generation: Generation) -> Trace {
    let mut recipe = definition_v2();
    recipe.cell_id = key("child", MEMORY).cell_id;
    recipe.native.generation = generation;
    recipe.native.time_constant_micros = delay;
    recipe.runtime.generation = generation;
    recipe.runtime.calibration.generation = generation;
    recipe.runtime.native_config_digest = checked(recipe.native.digest());
    recipe
}

// The original one-interval rule is local to this test. The complete mutable
// parameter workspace is a single pair of u64 fields. Read-only observations,
// the receipt, and the returned artifact are separate inputs and outputs.
fn artifact(dataset: &[u8], generation: Generation) -> Vec<u8> {
    let n = dataset.len();
    let get = |i: usize| u64::from_be_bytes(checked(dataset[i..i + 8].try_into()));
    let delay = checked(get(n - 8).checked_sub(get(n - 16)).ok_or("peer time"));
    let state = [generation.get(), delay];
    let mut bytes = b"fixture.temporal-v2.successor".to_vec();
    bytes.extend_from_slice(Digest32::of_bytes(dataset).as_array());
    for value in state {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes
}

fn proposal_request(data: &[u8]) -> CellUpdateRequestV1 {
    let baseline = definition_v2();
    let parameter = id("time-constant-micros");
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&checked(u32::try_from(parameter.as_str().len())).to_be_bytes());
    mask.extend_from_slice(parameter.as_str().as_bytes());
    let size = checked(u64::try_from(data.len()));
    CellUpdateRequestV1 {
        proposal_id: id("paired-interval"),
        scope: key("origin", MEMORY),
        base_bundle_digest: baseline.bundle_digest,
        source_frontier: d("frontier"),
        dataset_digest: Digest32::of_bytes(data),
        dataset_bytes: size,
        credit_profile_digest: d("fixture-no-credit"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: vec![parameter],
        from_generation: baseline.native.generation,
        candidate_generation: checked(Generation::new(2)),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: size,
            maximum_steps: 1,
            maximum_elapsed_micros: 60_000_000,
            maximum_working_bytes: 1024,
        },
    }
}

struct Interval<'a> {
    data: &'a [u8],
    produced: Option<Vec<u8>>,
}

impl CellUpdatePortV1 for Interval<'_> {
    fn propose(
        &mut self,
        r: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        assert_eq!(r, &proposal_request(self.data));
        assert!(self.produced.is_none());
        let start = Instant::now();
        let bytes = artifact(self.data, r.candidate_generation);
        let digest = Digest32::of_bytes(&bytes);
        let elapsed_micros = checked(u64::try_from(start.elapsed().as_micros()));
        self.produced = Some(bytes);
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(
            CellUpdateCandidateV1 {
                proposal_id: r.proposal_id.clone(),
                base_bundle_digest: r.base_bundle_digest,
                dataset_digest: r.dataset_digest,
                credit_profile_digest: r.credit_profile_digest,
                trainable_mask_digest: r.trainable_mask_digest,
                candidate_generation: r.candidate_generation,
                candidate_artifact_digest: digest,
                changed_parameters: r.trainable_parameters.clone(),
                executed_steps: 1,
                elapsed_micros,
                peak_working_bytes: checked(u64::try_from(std::mem::size_of::<[u64; 2]>())),
                authority: AuthorityPosture::DENY_ALL,
            },
        )))
    }
}

fn propose() {
    let mut source = open_run("origin", table("origin", definition_v2()), true);
    let mut ports = Ports::new();
    let pair = upstream();
    for q in &pair {
        ports.apply(&mut source, q);
    }
    let data = checked(observations(&source));
    let before = checked(source.snapshot(&pair[0].scope));
    let r = proposal_request(&data);
    let mut learner = Interval {
        data: &data,
        produced: None,
    };
    let CellUpdateOutcomeV1::Candidate(candidate) =
        checked(source.propose_update_for_current(&pair[0], &mut learner, &r))
    else {
        panic!("interval not proposed");
    };
    let bytes = checked(learner.produced.ok_or("missing proposal"));
    assert_eq!(
        Digest32::of_bytes(&bytes),
        candidate.candidate_artifact_digest
    );
    assert_eq!(candidate.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(checked(source.snapshot(&pair[0].scope)), before);
    assert_eq!(data, checked(observations(&source)));
    store("proposal", &bytes);
    ports.counts(1, 1);
}

fn recipe(packet: &[u8]) -> Trace {
    let n = packet.len();
    let delay = u64::from_be_bytes(checked(packet[n - 8..].try_into()));
    let generation = checked(Generation::new(u64::from_be_bytes(checked(
        packet[n - 16..n - 8].try_into(),
    ))));
    assert_eq!(delay, 30);
    assert_eq!(generation.get(), 2);
    let mut recipe = parameters(delay, generation);
    recipe.bundle_digest = Digest32::of_bytes(packet);
    recipe
}

fn selected(source: &Owner, packet: &[u8]) -> Result<bool, CellExecutionError> {
    let data = observations(source)?;
    let r = proposal_request(&data);
    Ok(artifact(&data, r.candidate_generation) == packet)
}

fn remember(owner: &Owner, query: &CellStepInputV1, name: &str) {
    // Capture the actual commit head immediately, before any peer can advance it.
    let view = checked(owner.witnessed_step(query));
    let mut record = view.shared_frame_anchor.sequence.to_be_bytes().to_vec();
    for digest in [
        view.shared_frame_anchor.checkpoint_digest,
        view.receipt.semantic_request_digest,
        view.receipt.checkpoint_after,
    ] {
        record.extend_from_slice(digest.as_array());
    }
    store(name, &record);
}

fn recalled(name: &str, query: &CellStepInputV1) -> (CellHistoricalCheckpointQueryV1, Digest32) {
    let bytes = checked(fs::read(name));
    assert_eq!(bytes.len(), 104);
    let digest = |i: usize| Digest32::from_array(checked(bytes[i..i + 32].try_into()));
    let commit_frame_anchor = JournalAnchor {
        sequence: u64::from_be_bytes(checked(bytes[..8].try_into())),
        checkpoint_digest: digest(8),
    };
    (
        CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor,
            scope: query.scope.clone(),
            operation_id: query.operation_id.clone(),
            semantic_request_digest: digest(40),
        },
        digest(72),
    )
}

fn active() {
    let source = open_run("origin", table("origin", definition_v2()), false);
    let packet = checked(fs::read("proposal"));
    assert!(checked(selected(&source, &packet)));
    let recipe = recipe(&packet);
    assert_eq!(
        recipe.runtime.weights_digest,
        definition_v2().runtime.weights_digest
    );
    let mut child = open_run("child", table("child", recipe), true);
    for (slot, (scope, role)) in child.bound_roles().enumerate() {
        assert_eq!(role.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(role.generation.get(), if slot == MEMORY { 2 } else { 1 });
        assert!(checked(child.snapshot(scope)).checkpoint.is_none());
    }
    let mut p = Ports::new();
    let initial = p.apply(&mut child, &query("child", MEMORY, 50, 1));
    assert_eq!(initial.bundle_digest, Digest32::of_bytes(&packet));
    let peer = query("child", PEER, 51, 0);
    p.apply(&mut child, &peer);
    remember(&child, &peer, "peer.commit");
    let second = query("child", MEMORY, 65, 0);
    let fractional = p.apply(&mut child, &second);
    assert_eq!(fractional.checkpoint_before, initial.checkpoint_after);
    remember(&child, &second, "fraction.commit");
    p.counts(2, 1);
}

fn pins(table: &Table) -> Vec<CellFrontierSlotV1> {
    table
        .iter()
        .map(|item| CellFrontierSlotV1 {
            scope: item.scope.clone(),
            definition_digest: checked(item.definition.semantic_digest()),
            generation: item.definition.runtime.generation,
            writer_epoch: 1,
            retired_epoch: 2,
        })
        .collect()
}

fn raw_state(value: &CellMixedCheckpointV1) -> i128 {
    let CellMixedCheckpointV1::TemporalV2(trace) = value else {
        panic!("missing V2 state")
    };
    let x = trace.trace_q61()[0];
    assert_eq!(
        trace.trace_q24().next(),
        Some(checked(i64::try_from(x / F)))
    );
    x
}

const FRACTION: i128 = 2 * (Q as i128) * F / 3;
const ADVANCED: i128 = 30 * FRACTION / 31;

fn use_guarded(advance: bool) {
    let left = table("origin", definition_v2());
    let packet = checked(fs::read("proposal"));
    let right = table("child", recipe(&packet));
    let (a, b) = (pins(&left), pins(&right));
    let source = open_run("origin", left, false);
    let mut child = open_run("child", right, false);
    let (previous, time, expected) = if advance {
        (65, 66, FRACTION)
    } else {
        (66, 76, ADVANCED)
    };
    let prior = checked(child.witnessed_step(&query("child", MEMORY, previous, 0)));
    let state = checked(
        prior
            .partition_snapshot
            .checkpoint
            .as_ref()
            .ok_or("missing state"),
    );
    assert_eq!(raw_state(state), expected);
    assert_ne!(FRACTION % F, 0);
    assert_eq!(ADVANCED / F, 30 * (FRACTION / F) / 31 + 1);
    let step = query("child", MEMORY, time, 0);
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut child,
        &a,
        &b,
        d("frontier"),
        Some(d("retired")),
    ));
    let mut ports = Ports::new();
    let run = checked(link.step_if_current(
        &CellRoleEncoderV1(&ports.enc),
        &mut ports.model,
        step.clone(),
        || time + 1,
        |source, child, input| {
            assert_eq!(input, &step);
            let bound = child.bound_roles().any(|(scope, desc)| {
                scope == &input.scope
                    && desc.generation.get() == 2
                    && desc.authority == AuthorityPosture::DENY_ALL
                    && desc.parameter_bundle_digest == Digest32::of_bytes(&packet)
            });
            Ok(bound && selected(source, &packet)?)
        },
    ));
    let used = checked(run.ok_or("dependent use not selected"));
    assert_eq!(used.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(used.checkpoint_before, prior.receipt.checkpoint_after);
    assert_eq!(
        used.representation.drive_q24,
        vec![0, checked(i64::try_from(expected / F))]
    );
    let current = checked(child.witnessed_step(&step));
    assert_eq!(used, current.receipt);
    if advance {
        assert_eq!(
            raw_state(checked(
                current.partition_snapshot.checkpoint.as_ref().ok_or("next")
            )),
            ADVANCED
        );
    } else {
        assert_eq!(used.representation.drive_q24[1], 10_824_010);
        remember(&child, &step, "use.commit");
    }
    ports.counts(1, 0);
}

fn verify_archive(child: &mut Owner) {
    let use_now = query("child", MEMORY, 76, 0);
    let data = [
        recalled("use.commit", &use_now),
        recalled("peer.commit", &query("child", PEER, 51, 0)),
        recalled("fraction.commit", &query("child", MEMORY, 65, 0)),
    ];
    let queries = data.clone().map(|(query, _)| query);
    let history = checked(child.witnessed_history(&queries));
    assert_eq!(history.checkpoints.len(), 3);
    for (entry, (request, digest)) in history.checkpoints.iter().zip(&data) {
        assert_eq!(entry.commit_frame_anchor, request.commit_frame_anchor);
        assert_eq!(entry.receipt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(entry.receipt.checkpoint_after, *digest);
        assert_eq!(&entry.receipt.operation_id, &request.operation_id);
        assert_eq!(entry.partition_snapshot.source_frontier, d("frontier"));
        assert_eq!(entry.partition_snapshot.writer_epoch, 1);
        assert_eq!(
            checked(
                entry
                    .partition_snapshot
                    .checkpoint
                    .as_ref()
                    .ok_or("checkpoint")
            )
            .digest(),
            *digest
        );
    }
    assert_eq!(
        history.checkpoints[0].receipt.representation.drive_q24[1],
        10_824_010
    );
    assert!(matches!(
        &history.checkpoints[1].partition_snapshot.checkpoint,
        Some(CellMixedCheckpointV1::Sparse(_))
    ));
    assert_eq!(
        raw_state(checked(
            history.checkpoints[2]
                .partition_snapshot
                .checkpoint
                .as_ref()
                .ok_or("fraction")
        )),
        FRACTION
    );
}

fn retired(phase: &str) {
    use CellFrontierProgressV1 as Progress;
    let left = table("origin", definition_v2());
    let right = table("child", recipe(&checked(fs::read("proposal"))));
    let (a, b) = (pins(&left), pins(&right));
    let source = open_run("origin", left, false);
    let mut child = open_run("child", right, false);
    assert_eq!(
        source.witnessed_step(&upstream()[0]),
        Err(CellExecutionError::CommitConflict)
    );
    verify_archive(&mut child);
    let last = child.witnessed_step(&query("child", MEMORY, 76, 0));
    if matches!(phase, "gap" | "reset-memory") {
        assert_eq!(
            checked(last).receipt.representation.drive_q24[1],
            10_824_010
        );
    } else {
        assert_eq!(last, Err(CellExecutionError::CommitConflict));
    }
    let mut link = checked(CellFrontierLinkV1::attach(
        &source,
        &mut child,
        &a,
        &b,
        d("frontier"),
        Some(d("retired")),
    ));
    let next = match phase {
        "gap" | "reset-memory" => Progress::ResetNext(b[MEMORY].scope.clone()),
        "reset-sparse" => Progress::ResetNext(b[PEER].scope.clone()),
        "cold-history" => Progress::Closed,
        _ => panic!("unknown phase"),
    };
    assert_eq!(checked(link.progress()), next);
    let mut ports = Ports::new();
    for slot in [MEMORY, PEER] {
        let held = checked(link.step_if_current(
            &CellRoleEncoderV1(&ports.enc),
            &mut ports.model,
            query("child", slot, 100, 0),
            || 101,
            |_, _, _| panic!("retired selection"),
        ));
        assert!(held.is_none());
    }
    ports.counts(0, 0);
    if phase != "gap" {
        let after = if phase == "reset-memory" {
            Progress::ResetNext(b[PEER].scope.clone())
        } else {
            Progress::Closed
        };
        assert_eq!(checked(link.reconcile_one()), after);
    }
}

fn stage(phase: &str) {
    match phase {
        "propose" => propose(),
        "accept" => active(),
        "advance" => use_guarded(true),
        "consume" => use_guarded(false),
        "retire-source" => {
            let mut source = open_run("origin", table("origin", definition_v2()), false);
            let data = checked(observations(&source));
            let request = proposal_request(&data);
            for q in &upstream() {
                checked(source.reset_at_frontier(&q.scope, d("retired"), 2));
            }
            let mut learner = Interval {
                data: &data,
                produced: None,
            };
            assert_eq!(
                source.propose_update_for_current(&upstream()[0], &mut learner, &request),
                Err(CellExecutionError::CommitConflict)
            );
            assert!(learner.produced.is_none());
        }
        _ => retired(phase),
    }
}

fn image(root: &Fixture) -> std::collections::BTreeMap<std::ffi::OsString, Vec<u8>> {
    checked(fs::read_dir(&root.0))
        .map(|item| {
            let f = checked(item);
            (f.file_name(), checked(fs::read(f.path())))
        })
        .collect()
}

#[test]
fn typed_successor_consumes_fraction_then_retires_with_sparse_and_preserves_history() {
    if let Some(phase) = std::env::var_os(ENV) {
        let cwd = checked(std::env::current_dir());
        assert!(
            cwd.file_name()
                .is_some_and(|name| name.to_string_lossy().starts_with("hepta-cell-journal-"))
        );
        stage(&checked(phase.into_string()));
        return;
    }
    let temp = Fixture::new();
    let exe = checked(std::env::current_exe());
    let mut observed = Vec::new();
    for phase in [
        "propose",
        "accept",
        "advance",
        "consume",
        "retire-source",
        "gap",
        "reset-memory",
        "reset-sparse",
        "cold-history",
    ] {
        let read_only = matches!(phase, "gap" | "cold-history");
        let before = read_only.then(|| image(&temp));
        let out = checked(
            Command::new(&exe)
                .current_dir(&temp.0)
                .env(ENV, phase)
                .args(["--exact", CASE, "--nocapture", "--test-threads=1"])
                .output(),
        );
        assert!(
            out.status.success(),
            "phase {phase}: {} {}",
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        );
        assert!(String::from_utf8_lossy(&out.stdout).contains("1 passed; 0 failed; 0 ignored;"));
        if let Some(files) = before {
            assert_eq!(files, image(&temp));
        }
        observed.push(phase);
        println!("LEARN236 phase={phase} read_only={read_only} exit=0 tests=1");
    }
    assert_eq!(observed.len(), 9);
}

#[path = "cell_temporal_v2_initialization_tests.rs"]
mod initialization;
