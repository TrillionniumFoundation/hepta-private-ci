//! Test-only process boundary. No policy, permission or other host is installed.
use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::process::Command;

const CHILD: &str = "HEPTA_MIXED_DELAY_TEST_STAGE";
const CASE: &str = "cell_journal::tests::temporal::mixed::successor::process::fresh_process_uses_the_accepted_trace_then_fences_and_replaces_the_source";

#[derive(Clone, Copy)]
struct Trial {
    run: &'static str,
    source: &'static str,
    first: u64,
    observed_delay: u64,
    retained: i64,
}

const INITIAL: Trial = Trial {
    run: "run2",
    source: "frontier",
    first: 10,
    observed_delay: 30,
    retained: 2,
};
const REPLACEMENT: Trial = Trial {
    run: "run3",
    source: "new-source",
    first: 200,
    observed_delay: 90,
    retained: 3,
};

fn save(name: &str, bytes: &[u8]) {
    let mut file = checked(OpenOptions::new().write(true).create_new(true).open(name));
    checked(file.write_all(bytes));
    checked(file.sync_all());
}

fn open(name: &str, specs: Table, create: bool) -> MixedRun {
    // Only the first process for a run may create either file.
    let file = |suffix: &str| {
        checked(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(create)
                .open(format!("{name}.{suffix}")),
        )
    };
    let witness = checked(FileAnchorWitnessStore::open(
        file("witness"),
        JournalScope {
            scope_digest: d("cell-owner-journal"),
            objective_digest: d("journal-owner"),
        },
        checked(Generation::new(/*value*/ 1)),
        /*max_records*/ 64,
    ));
    checked(MixedRun::open_with_kernel(
        file("mixed"),
        witness,
        specs,
        /*max_records*/ 96,
    ))
}

impl Trial {
    fn observations(self) -> [CellStepInputV1; 2] {
        let mut result = [
            step(
                MEMORY,
                &format!("observe-{}", self.run),
                self.first,
                /*first*/ true,
            ),
            step(
                PLASTICITY,
                &format!("peer-{}", self.run),
                self.first + self.observed_delay,
                /*first*/ true,
            ),
        ];
        for query in &mut result {
            query.source_frontier = d(self.source);
        }
        result
    }

    fn task(self, name: &str, dt: u64) -> CellStepInputV1 {
        let mut query = step(
            MEMORY,
            name,
            self.first + self.observed_delay + 10 + dt,
            dt == 0,
        );
        query.scope.run_id = id(self.run);
        query.source_frontier = d(self.source);
        query
    }

    fn packet(self) -> String {
        format!("{}.packet", self.run)
    }

    fn propose(self, source: &mut MixedRun, ports: &mut Ports) {
        let queries = self.observations();
        for q in &queries {
            assert_eq!(ports.apply(source, q).checkpoint_before, Digest32::ZERO);
        }
        let (packet, _) = checked(checked(observe(source, &queries)).ok_or("proposal"));
        save(&self.packet(), &packet);
        ports.counts(/*trace*/ 1, /*sparse*/ 1);
    }

    // This fixed recipe only identifies the two fixture archives. Creation
    // requires exact equality to the proposal accepted by the live source.
    // On reopen the journal header and witness must already exist and agree.
    fn archived_recipe(self) -> Trace {
        let mut recipe = temporal_definition();
        let generation = checked(Generation::new(/*value*/ 2));
        recipe.cell_id = scope_of(MEMORY).cell_id;
        recipe.runtime.encoder_digest = d("trace-input");
        recipe.native.generation = generation;
        recipe.native.time_constant_micros = self.observed_delay;
        recipe.runtime.generation = generation;
        recipe.runtime.calibration.generation = generation;
        recipe.runtime.native_config_digest = checked(recipe.native.digest());
        recipe.bundle_digest = Digest32::of_bytes(&checked(fs::read(self.packet())));
        recipe
    }

    fn specs(self, trace: &Trace) -> Table {
        let mut specs = table_for(false, self.run, Some(trace));
        for spec in &mut specs {
            spec.source_frontier = d(self.source);
        }
        specs
    }

    fn reopen(self) -> MixedRun {
        open(
            self.run,
            self.specs(&self.archived_recipe()),
            /*create*/ false,
        )
    }

    fn admit(self, ports: &mut Ports) {
        let source = open("run1", table(false), /*create*/ false);
        let proposal = checked(fs::read(self.packet()));
        let queries = self.observations();
        let accepted = checked(checked(receive(&source, &queries, &proposal)).ok_or("missing"));
        assert_eq!(accepted, self.archived_recipe());
        if self.run == REPLACEMENT.run {
            let old = checked(fs::read(INITIAL.packet()));
            assert!(checked(receive(&source, &queries, &old)).is_none());
            assert_ne!(old, proposal);
        }
        let mut owner = open(self.run, self.specs(&accepted), /*create*/ true);
        let first = self.task("start", /*dt*/ 0);
        let next = self.task("next", /*dt*/ 30);
        let start = ports.apply(&mut owner, &first);
        assert_eq!(start.checkpoint_before, Digest32::ZERO);
        assert_eq!(start.bundle_digest, accepted.bundle_digest);
        let mut peer = step(
            PLASTICITY,
            "partner",
            next.monotonic_micros,
            /*first*/ true,
        );
        peer.source_frontier = d(self.source);
        peer.scope.run_id = id(self.run);
        assert_eq!(
            ports.apply(&mut owner, &peer).checkpoint_before,
            Digest32::ZERO
        );
        let second = ports.apply(&mut owner, &next);
        assert_eq!(second.checkpoint_before, start.checkpoint_after);
        observe_trace(&owner, &next, self.retained);
        ports.counts(/*trace*/ 2, /*sparse*/ 1);
    }

    fn consume(self, ports: &mut Ports) {
        let mut owner = self.reopen();
        let next = self.task("next", /*dt*/ 30);
        let prior = ports.apply(&mut owner, &next);
        observe_trace(&owner, &next, self.retained);
        ports.counts(/*trace*/ 0, /*sparse*/ 0);
        let used = ports.apply(&mut owner, &self.task("consume", /*dt*/ 60));
        assert_eq!(used.checkpoint_before, prior.checkpoint_after);
        assert_eq!(used.representation.drive_q24, vec![0, self.retained * Q]);
        let view = checked(owner.witnessed_checkpoint(
            &used.scope,
            &used.operation_id,
            used.semantic_request_digest,
        ));
        assert_eq!(view.receipt, used);
        save(
            &format!("{}.checkpoint", self.run),
            used.checkpoint_after.as_array(),
        );
        ports.counts(/*trace*/ 1, /*sparse*/ 0);
    }

    fn history(self, owner: &mut MixedRun, ports: &mut Ports) -> CellDecisionReceiptV1 {
        let old = ports.apply(owner, &self.task("consume", /*dt*/ 60));
        assert_eq!(
            checked(fs::read(format!("{}.checkpoint", self.run))),
            old.checkpoint_after.as_array().to_vec()
        );
        assert_eq!(old.representation.drive_q24, vec![0, self.retained * Q]);
        ports.counts(/*trace*/ 0, /*sparse*/ 0);
        old
    }
}

fn reset(owner: &mut MixedRun, run: &str, frontier: &str, epoch: u64) {
    for slot in [MEMORY, PLASTICITY] {
        let mut key = scope_of(slot);
        key.run_id = id(run);
        let old = checked(owner.snapshot(&key));
        checked(owner.reset_at_frontier(&key, d(frontier), epoch));
        let after = checked(owner.snapshot(&key));
        assert_eq!(after.revision, old.revision + 1);
        assert_eq!(after.writer_epoch, epoch);
        assert_eq!(after.source_frontier, d(frontier));
        assert!(after.checkpoint.is_none());
    }
}

fn old_source_stays_fenced(ports: &mut Ports) {
    let mut owner = INITIAL.reopen();
    let past = INITIAL.history(&mut owner, ports);
    assert_eq!(
        owner.witnessed_checkpoint(
            &past.scope,
            &past.operation_id,
            past.semantic_request_digest
        ),
        Err(CellExecutionError::CommitConflict)
    );
    for slot in [MEMORY, PLASTICITY] {
        let mut query = step(slot, "after-reset", /*time*/ 400, /*first*/ false);
        query.scope.run_id = id(INITIAL.run);
        let snapshot = checked(owner.snapshot(&query.scope));
        assert_eq!(snapshot.writer_epoch, 2);
        assert_eq!(snapshot.source_frontier, d("retired"));
        assert!(snapshot.checkpoint.is_none());
        let result = owner.step(
            &CellRoleEncoderV1(&ports.encoders),
            &mut ports.control,
            query,
            || 401,
        );
        assert_eq!(result, Err(CellExecutionError::StaleSource));
    }
    ports.counts(/*trace*/ 0, /*sparse*/ 0);
}

fn run_child(stage: &str) {
    let mut ports = Ports::new();
    match stage {
        "source" => INITIAL.propose(&mut open("run1", table(false), /*create*/ true), &mut ports),
        "admit" => INITIAL.admit(&mut ports),
        "consume" => INITIAL.consume(&mut ports),
        "fence-source" => {
            let mut source = open("run1", table(false), /*create*/ false);
            reset(&mut source, "run1", "retired", /*epoch*/ 2);
        }
        "fence-consumer" => {
            let source = open("run1", table(false), /*create*/ false);
            let packet = checked(fs::read(INITIAL.packet()));
            assert_eq!(
                receive(&source, &INITIAL.observations(), &packet),
                Err(CellExecutionError::CommitConflict)
            );
            // Producer fencing alone does not reset an independently opened run.
            let mut owner = INITIAL.reopen();
            let used = INITIAL.history(&mut owner, &mut ports);
            let current = checked(owner.witnessed_checkpoint(
                &used.scope,
                &used.operation_id,
                used.semantic_request_digest,
            ));
            assert_eq!(current.receipt, used);
            reset(&mut owner, INITIAL.run, "retired", /*epoch*/ 2);
        }
        "denied" => old_source_stays_fenced(&mut ports),
        "rotate-source" => {
            let mut source = open("run1", table(false), /*create*/ false);
            reset(&mut source, "run1", REPLACEMENT.source, /*epoch*/ 3);
        }
        "new-source" => {
            let mut source = open("run1", table(false), /*create*/ false);
            for item in REPLACEMENT.observations() {
                let state = checked(source.snapshot(&item.scope));
                assert_eq!(state.writer_epoch, 3);
                assert_eq!(state.source_frontier, item.source_frontier);
                assert!(state.checkpoint.is_none());
            }
            REPLACEMENT.propose(&mut source, &mut ports);
        }
        "readmit" => REPLACEMENT.admit(&mut ports),
        "reconsume" => REPLACEMENT.consume(&mut ports),
        "replay" => {
            old_source_stays_fenced(&mut ports);
            let mut owner = REPLACEMENT.reopen();
            let used = REPLACEMENT.history(&mut owner, &mut ports);
            let latest = checked(owner.witnessed_checkpoint(
                &used.scope,
                &used.operation_id,
                used.semantic_request_digest,
            ));
            assert_eq!(latest.receipt, used);
            assert_ne!(used.bundle_digest, INITIAL.archived_recipe().bundle_digest);
        }
        _ => panic!("unknown test stage"),
    }
}

fn image(root: &Fixture) -> Vec<(std::ffi::OsString, Vec<u8>)> {
    let mut all = checked(fs::read_dir(&root.0))
        .map(|entry| {
            let item = checked(entry);
            (item.file_name(), checked(fs::read(item.path())))
        })
        .collect::<Vec<_>>();
    all.sort_by(|a, b| a.0.cmp(&b.0));
    all
}

#[test]
fn fresh_process_uses_the_accepted_trace_then_fences_and_replaces_the_source() {
    if let Some(stage) = std::env::var_os(CHILD) {
        let stage = checked(stage.into_string());
        let cwd = checked(std::env::current_dir());
        assert!(
            cwd.file_name()
                .is_some_and(|name| name.to_string_lossy().starts_with("hepta-cell-journal-"))
        );
        run_child(&stage);
        return;
    }

    let root = Fixture::new();
    let exe = checked(std::env::current_exe());
    for stage in [
        "source",
        "admit",
        "consume",
        "fence-source",
        "fence-consumer",
        "denied",
        "rotate-source",
        "new-source",
        "readmit",
        "reconsume",
        "replay",
    ] {
        let before = matches!(stage, "denied" | "replay").then(|| image(&root));
        let out = checked(
            Command::new(&exe)
                .current_dir(&root.0)
                .env(CHILD, stage)
                .args(["--exact", CASE, "--nocapture", "--test-threads=1"])
                .output(),
        );
        assert!(
            out.status.success(),
            "stage {stage}: {}",
            String::from_utf8_lossy(&out.stderr)
        );
        assert!(String::from_utf8_lossy(&out.stdout).contains("1 passed; 0 failed; 0 ignored;"));
        if let Some(files) = before {
            assert!(files == image(&root));
        }
        println!("LEARN220 phase={stage} exit=0 tests=1");
    }
}

#[path = "cell_mixed_coordination_tests.rs"]
mod coordination;
